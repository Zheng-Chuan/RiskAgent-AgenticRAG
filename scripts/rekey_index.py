#!/usr/bin/env python
"""离线重键索引: 把 chunk_id / source 从容器绝对路径改成规范 "corpus/<相对路径>".

背景: wave1 索引在容器内用 /app/corpus/... 建库, chunk_id 公式里带绝对路径,
导致 tests/data/qrels.json 的金标在新索引里全部漂移. 本脚本不调用任何
embedding / LLM 接口: 直接读取现有 Milvus Lite 行 (含向量), 用与 ingestion
完全相同的公式重算 chunk_id, 在新目录重建集合, 并同步改写 *_corpus.jsonl
与 index_manifest.json.

用法:
    python scripts/rekey_index.py --src /tmp/idx-new --dst /root/workspace/tmp/milvus-wave1b
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import struct
import subprocess
from pathlib import Path
from typing import Any

from pymilvus import MilvusClient

from riskagent_agenticrag.evaluation.advanced_metrics import _row_matches_qrel
from riskagent_agenticrag.indexing.indexer import MANIFEST_FILENAME, _schema_fingerprint
from riskagent_agenticrag.indexing.milvus_store import (
    MilvusStoreConfig,
    ensure_collection,
    insert_chunks,
)
from riskagent_agenticrag.rag.ingestion import canonicalize_source, compute_chunk_id

ROW_FIELDS = [
    "chunk_id",
    "vector",
    "text",
    "source",
    "file_type",
    "parent_id",
    "section_path",
    "context_brief",
    "chunk_type",
    "start_index",
    "page",
    "start_line",
    "end_line",
]

CORPUS_JSONL = (
    "sparse_corpus.jsonl",
    "parent_corpus.jsonl",
    "summary_corpus.jsonl",
    "hyde_corpus.jsonl",
)


def _read_rows(client: MilvusClient, name: str) -> list[dict[str, Any]]:
    client.load_collection(collection_name=name)
    rows = client.query(
        collection_name=name,
        filter='chunk_id != ""',
        output_fields=ROW_FIELDS,
        limit=16384,
    )
    return [dict(r) for r in rows]


def _rekey_row(row: dict[str, Any]) -> dict[str, Any]:
    new_source = canonicalize_source(row.get("source", ""))
    new_id = compute_chunk_id(
        source=new_source,
        start_index=int(row.get("start_index") or 0),
        text=str(row.get("text") or ""),
    )
    out = dict(row)
    out["chunk_id"] = new_id
    out["source"] = new_source
    return out


def _vector_bits(vector: list[float]) -> bytes:
    return b"".join(struct.pack("<f", float(v)) for v in vector)


def _rewrite_jsonl(src_path: Path, dst_path: Path, id_map: dict[str, str]) -> int:
    """把 src_path 的 jsonl 改写后写入 dst_path (不修改输入副本)."""
    if not src_path.exists():
        return 0
    out_lines: list[str] = []
    changed = 0
    for line in src_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        meta = row.get("metadata")
        if isinstance(meta, dict):
            old_source = str(meta.get("source") or "")
            new_source = canonicalize_source(old_source)
            if new_source != old_source:
                meta["source"] = new_source
                changed += 1
            old_id = str(meta.get("chunk_id") or "")
            if old_id:
                if old_id not in id_map:
                    raise RuntimeError(f"{src_path.name}: chunk_id {old_id} 不在 Milvus 行中, 无法重键")
                if id_map[old_id] != old_id:
                    meta["chunk_id"] = id_map[old_id]
                    changed += 1
        out_lines.append(json.dumps(row, ensure_ascii=False))
    dst_path.write_text("\n".join(out_lines) + ("\n" if out_lines else ""), encoding="utf-8")
    return changed


def _verify(
    *,
    src_rows: list[dict[str, Any]],
    dst_rows: list[dict[str, Any]],
    qrels_path: Path,
    sample_size: int,
) -> dict[str, Any]:
    if len(src_rows) != len(dst_rows):
        raise RuntimeError(f"行数不一致: src={len(src_rows)} dst={len(dst_rows)}")

    bad_ids = [
        r["chunk_id"]
        for r in dst_rows
        if r["chunk_id"]
        != compute_chunk_id(
            source=str(r.get("source") or ""),
            start_index=int(r.get("start_index") or 0),
            text=str(r.get("text") or ""),
        )
    ]
    if bad_ids:
        raise RuntimeError(f"{len(bad_ids)} 行 chunk_id 不等于公式, 例: {bad_ids[:3]}")

    src_by_new_id = {_rekey_row(r)["chunk_id"]: r for r in src_rows}
    mismatched: list[str] = []
    for row in dst_rows:
        origin = src_by_new_id.get(row["chunk_id"])
        if origin is None:
            mismatched.append(row["chunk_id"])
            continue
        if _vector_bits(origin["vector"]) != _vector_bits(row["vector"]):
            mismatched.append(row["chunk_id"])
        if str(origin.get("text") or "") != str(row.get("text") or ""):
            mismatched.append(row["chunk_id"])
    if mismatched:
        raise RuntimeError(f"{len(mismatched)} 行向量/文本与源不一致, 例: {mismatched[:3]}")

    eval_rows = [
        {
            "chunk_id": str(r.get("chunk_id") or ""),
            "source": str(r.get("source") or ""),
            "section_path": str(r.get("section_path") or ""),
            "parent_id": str(r.get("parent_id") or ""),
            "content": str(r.get("text") or ""),
            "expanded_text": "",
        }
        for r in dst_rows
    ]

    qrels = json.loads(qrels_path.read_text(encoding="utf-8"))
    total_qrels = 0
    hit_qrels = 0
    primary_total = 0
    primary_hit = 0
    for item in qrels:
        rows = [q for q in item.get("qrels", []) if isinstance(q, dict)]
        if not rows:
            continue
        primary = next((q for q in rows if int(q.get("relevance", 1)) >= 2), rows[0])
        primary_total += 1
        if any(_row_matches_qrel(row, primary) for row in eval_rows):
            primary_hit += 1
        for qrel in rows:
            total_qrels += 1
            if any(_row_matches_qrel(row, qrel) for row in eval_rows):
                hit_qrels += 1

    return {
        "rows": len(dst_rows),
        "qrels_total": total_qrels,
        "qrels_hit": hit_qrels,
        "primary_total": primary_total,
        "primary_hit": primary_hit,
        "vector_sample_checked": len(dst_rows),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--src", default="/tmp/idx-new")
    parser.add_argument("--dst", default="/root/workspace/tmp/milvus-wave1b")
    parser.add_argument("--qrels", default="tests/data/qrels.json")
    parser.add_argument("--tar", default="")
    args = parser.parse_args()

    src = Path(args.src)
    dst = Path(args.dst)
    qrels_path = Path(args.qrels)

    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True, exist_ok=True)

    manifest = json.loads((src / MANIFEST_FILENAME).read_text(encoding="utf-8"))
    milvus_cfg = manifest.get("schema", {}).get("milvus", {})
    config = MilvusStoreConfig(
        collection_name=str(milvus_cfg.get("collection_name", "riskagent_agenticrag")),
        metric_type=str(milvus_cfg.get("metric_type", "COSINE")),
        index_type=str(milvus_cfg.get("index_type", "IVF_FLAT")),
        nlist=int(milvus_cfg.get("nlist", 32)),
        nprobe=int(milvus_cfg.get("nprobe", 16)),
    )

    src_client = MilvusClient(uri=str((src / "milvus.db").absolute()))
    collection = str(config.collection_name)
    src_rows = _read_rows(src_client, collection)
    src_client.close()

    rekeyed = [_rekey_row(r) for r in src_rows]
    id_map = {str(old["chunk_id"]): str(new["chunk_id"]) for old, new in zip(src_rows, rekeyed, strict=True)}
    if len(set(id_map.values())) != len(id_map):
        raise RuntimeError("重键后 chunk_id 出现冲突, 中止")

    dst_client = MilvusClient(uri=str((dst / "milvus.db").absolute()))
    ensure_collection(client=dst_client, config=config, dim=len(rekeyed[0]["vector"]))
    insert_chunks(client=dst_client, config=config, rows=rekeyed)
    dst_rows = _read_rows(dst_client, collection)
    dst_client.close()

    for name in CORPUS_JSONL:
        _rewrite_jsonl(src / name, dst / name, id_map)

    sources = manifest.get("sources")
    if isinstance(sources, dict):
        manifest["sources"] = {canonicalize_source(k): v for k, v in sources.items()}
    manifest["schema_fingerprint"] = _schema_fingerprint(manifest.get("schema") or {})
    manifest["rekey"] = {
        "tool": "scripts/rekey_index.py",
        "source_prefix_removed": "absolute corpus path -> corpus/<rel>",
        "rows": len(rekeyed),
        "vectors_untouched": True,
    }
    (dst / MANIFEST_FILENAME).write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    report = _verify(
        src_rows=src_rows,
        dst_rows=dst_rows,
        qrels_path=qrels_path,
        sample_size=len(dst_rows),
    )

    tar_path = Path(args.tar) if args.tar else dst.parent / f"{dst.name}.tar.gz"
    subprocess.run(
        ["tar", "-czf", str(tar_path), "-C", str(dst.parent), dst.name],
        check=True,
    )
    tar_sha256 = hashlib.sha256(tar_path.read_bytes()).hexdigest()

    print(json.dumps({
        "dst": str(dst),
        "rows": report["rows"],
        "qrels_hit": f'{report["qrels_hit"]}/{report["qrels_total"]}',
        "primary_hit": f'{report["primary_hit"]}/{report["primary_total"]}',
        "vectors_bitwise_identical": True,
        "schema_fingerprint": manifest["schema_fingerprint"],
        "tar": str(tar_path),
        "tar_sha256": tar_sha256,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
