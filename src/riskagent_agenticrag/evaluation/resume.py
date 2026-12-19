"""Validate single-writer JSONL checkpoints before resuming a benchmark."""
import hashlib
import json
import logging
import os
from pathlib import Path
from typing import Any
from uuid import uuid4

logger = logging.getLogger(__name__)


def run_key(items, split: str, final_k: int, *, persist_dir: Path | None = None) -> str:
    config = {k: os.getenv(k, "") for k in (
        "AGENTIC_MODE", "LLM_MODEL", "RISKAGENT_LLM_MODEL",
        "EMBEDDINGS_PROVIDER", "EMBEDDING_MODEL", "RISKAGENT_RERANKER_MODEL",
        "RISKAGENT_RERANKER_CANDIDATES", "EVAL_NUMERIC_TOLERANCE",
    )}
    config.update({k: v for k, v in os.environ.items() if k.startswith(
        ("RISKAGENT_", "MILVUS_", "LLM_", "EMBEDDING_", "EVAL_NUMERIC_")
    ) and not any(x in k for x in ("SECRET", "PASSWORD", "KEY", "TOKEN", "URI"))})
    root = Path(__file__).resolve().parents[1]
    code = {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*.py"))}
    index = {}
    if persist_dir is not None:
        for p in [persist_dir / "index_manifest.json", *persist_dir.glob("*_corpus.jsonl")]:
            if p.is_file():
                digest = hashlib.sha256()
                with p.open("rb") as f:
                    for block in iter(lambda: f.read(1048576), b""):
                        digest.update(block)
                index[p.name] = digest.hexdigest()
    payload = ["eval-v2", split, final_k, sorted(map(repr, items)), config, code, index]
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def restore(path: Path, items, key: str, *, strict: bool = False) -> list[dict[str, Any]]:
    expected = {str(item.item_id): str(item.question) for item in items}
    if len(expected) != len(items) or not all(expected):
        raise ValueError("Duplicate or empty dataset ID")
    if not path.exists():
        return []
    raw = path.read_bytes()
    rows = {}
    legacy = False
    lines = raw.split(b"\n")
    torn = False
    for n, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            if n != len(lines) or not line.lstrip().startswith(b"{"):
                raise ValueError(f"Corrupt checkpoint line {n}") from exc
            torn = True
            break
        if not isinstance(row, dict):
            raise ValueError(f"Invalid checkpoint line {n}")
        qid = str(row.get("id") or "")
        if qid not in expected or row.get("question") != expected[qid]:
            raise ValueError(f"Wrong dataset at line {n}. Use a separate checkpoint")
        if "checkpoint_key" not in row:
            legacy = True
        elif row["checkpoint_key"] != key:
            raise ValueError(f"Run configuration changed at line {n}")
        if not isinstance(row.get("gate_passed"), bool) or not isinstance(row.get("answer"), str):
            raise ValueError(f"Incomplete checkpoint line {n}")
        if qid in rows and row != rows[qid]:
            raise ValueError(f"Conflicting checkpoint rows for {qid}")
        rows[qid] = row
    if legacy and strict:
        raise ValueError("Unversioned checkpoint. Use a separate checkpoint")
    if legacy:
        logger.warning("Legacy checkpoint: verified IDs and questions only, model settings unknown")
    if torn:
        backup = path.with_name(f"{path.name}.{uuid4().hex}.bak")
        with backup.open("xb") as out:
            os.chmod(backup, 0o600)
            out.write(raw)
            out.flush()
            os.fsync(out.fileno())
        logger.warning("Saved truncated checkpoint as %s, retrying unfinished sample", backup)
        with path.open("r+b") as out:
            out.truncate(raw.rfind(b"\n") + 1)
    elif raw and not raw.endswith(b"\n"):
        with path.open("ab") as out:
            out.write(b"\n")
    return [rows[q] for q in expected if q in rows]
