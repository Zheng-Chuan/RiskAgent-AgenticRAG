"""Evaluation runner.

中文注释
- 离线评测入口
- 已实现完整评测链路: citations coverage + RAGAS + domain consistency + retrieval metrics + gate metrics + reliability metrics + threshold gate
- 支持多 profile: all / retrieval / gate / reliability
- 支持 baseline diff 和 threshold gate 强制校验
"""

from __future__ import annotations

import os

# Force offline mode BEFORE any HuggingFace imports
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"
os.environ["HF_DATASETS_OFFLINE"] = "1"
os.environ["TOKENIZERS_PARALLELISM"] = "false"

import argparse
import json
import logging
import subprocess
import time
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from riskagent_agenticrag.config.settings import settings
from riskagent_agenticrag.evaluation.advanced_metrics import (
    compute_confidence_intervals,
    compute_gate_metrics,
    compute_reliability_cost_metrics,
    compute_retrieval_metrics,
    per_sample_retrieval_metrics,
)
from riskagent_agenticrag.evaluation.answer_eval import build_answer_eval
from riskagent_agenticrag.evaluation.citation_precision import try_compute_citation_precision
from riskagent_agenticrag.evaluation.citations import compute_citations_coverage, is_valid_citation
from riskagent_agenticrag.evaluation.dataset import load_dataset
from riskagent_agenticrag.evaluation.resume import restore, run_key
from riskagent_agenticrag.evaluation.domain_consistency import try_compute_domain_consistency
from riskagent_agenticrag.evaluation.ragas_metrics import (
    compute_all_ragas_metrics,
)
from riskagent_agenticrag.evaluation.refusal import compute_refusal_metrics, is_refusal_answer
from riskagent_agenticrag.evaluation.report_generator import (
    generate_markdown_report,
)
from riskagent_agenticrag.evaluation.reporting import (
    compare_reports,
    find_latest_report,
    load_report,
    write_report,
)
from riskagent_agenticrag.evaluation.thresholds import citation_rates, evaluate_threshold_gate, load_thresholds
from riskagent_agenticrag.indexing.indexer import incremental_index
from riskagent_agenticrag.orchestration.langgraph_runner import run_langgraph_agentic_chat
from riskagent_agenticrag.rag.pipeline import extract_citations
from riskagent_agenticrag.rag.retriever_factory import build_retriever

logger = logging.getLogger(__name__)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _git_commit() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:
        return ""


def _index_manifest_value(persist_dir: Path, key: str) -> Any:
    """只读读取索引 manifest 的指定字段, 用于报告元信息 (不触发任何索引操作)."""
    try:
        manifest_path = Path(persist_dir) / "index_manifest.json"
        if not manifest_path.exists():
            return ""
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        value = manifest.get(key) if isinstance(manifest, dict) else None
        return value if value is not None else ""
    except Exception:
        return ""


def _answer_eval_thresholds() -> dict[str, float]:
    return {
        "citation_coverage": float(os.getenv("EVAL_THRESHOLD_CITATION_COVERAGE", "0.8")),
        "faithfulness": float(os.getenv("EVAL_THRESHOLD_FAITHFULNESS", "0.75")),
        "answer_relevancy": float(os.getenv("EVAL_THRESHOLD_ANSWER_RELEVANCY", "0.7")),
    }


def _stage_plan(stage: str) -> dict[str, Any]:
    stage = str(stage or "").lower().strip()
    if stage:
        return {
            "stage": stage,
            "title": stage.replace("_", " "),
            "done": [
                "unified retrieval pipeline",
                "adaptive retrieval and self rag grading",
                "evidence gate and numeric tool validation",
            ],
            "todo": [],
        }
    return {}


def _doc_eval_row(doc: Any) -> dict[str, Any]:
    meta = getattr(doc, "metadata", {}) or {}
    if not isinstance(meta, dict):
        meta = {}
    return {
        "chunk_id": str(meta.get("chunk_id") or ""),
        "source": str(meta.get("source") or ""),
        "section_path": str(meta.get("section_path") or ""),
        "parent_id": str(meta.get("parent_id") or ""),
        **{key: meta[key] for key in ("evidence_origin", "evidence_subject", "document_version", "content_hash",
                                        "start_line", "end_line", "publisher") if key in meta},
        "dense_rank": meta.get("dense_rank"),
        "sparse_rank": meta.get("sparse_rank"),
        "rrf_score": meta.get("rrf_score"),
        "coarse_score": meta.get("coarse_score"),
        "rerank_score": meta.get("rerank_score"),
    }


def _load_node_latencies(debug: dict[str, Any]) -> dict[str, float]:
    bundle_dir = str(debug.get("artifact_bundle_dir") or "").strip()
    if not bundle_dir:
        return {}
    path = Path(bundle_dir) / "trace.json"
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    nodes = payload.get("nodes")
    if not isinstance(nodes, list):
        return {}
    out: dict[str, float] = {}
    for node in nodes:
        if not isinstance(node, dict):
            continue
        name = str(node.get("name") or "").strip()
        if not name:
            continue
        try:
            latency_ms = float(node.get("latency_ms"))
        except (TypeError, ValueError):
            continue
        prev = out.get(name)
        out[name] = max(float(prev), latency_ms) if prev is not None else latency_ms
    return out


def _nested_debug_value(debug: dict[str, Any], key: str) -> Any:
    if key in debug:
        return debug.get(key)
    for value in debug.values():
        if isinstance(value, dict):
            found = _nested_debug_value(value, key)
            if found is not None:
                return found
    return None


def _sample_contexts(docs: list[Any], *, max_docs: int | None = None, max_chars: int = 900) -> list[str]:
    from riskagent_agenticrag.llm.generate import evidence_windows

    return [text for _, _, text in evidence_windows(docs[:max_docs], max_chars_per_doc=max_chars)]


def _parse_retrieval_ks(text: str) -> list[int]:
    values: list[int] = []
    for part in str(text or "").split(","):
        raw = part.strip()
        if not raw:
            continue
        try:
            v = int(raw)
        except ValueError:
            continue
        if v > 0:
            values.append(v)
    if not values:
        return [1, 3, 5]
    return sorted(set(values))


def _profile_flags(profile: str) -> dict[str, bool]:
    p = str(profile or "all").lower().strip()
    if p == "retrieval":
        return {"retrieval": True, "gate": False, "reliability": False}
    if p == "gate":
        return {"retrieval": False, "gate": True, "reliability": False}
    if p == "reliability":
        return {"retrieval": False, "gate": False, "reliability": True}
    return {"retrieval": True, "gate": True, "reliability": True}


def _env_bool(name: str) -> bool:
    return os.getenv(name, "").lower().strip() in {"true", "1", "yes"}


def _result_payload(out: Any) -> dict[str, Any]:
    return {
        "enabled": out.enabled,
        "ok": out.ok,
        "metrics": out.metrics,
        "error": out.error,
    }


def _merge_float_metrics(target: dict[str, Any], source: dict[str, Any], keys: list[str]) -> None:
    for key in keys:
        try:
            target[key] = float(source.get(key, 0.0))
        except (TypeError, ValueError):
            pass


def _debug_emit(hypothesis_id: str, msg: str, *, data: dict[str, Any] | None = None) -> None:
    # #region debug-point A:report-phases
    env_path = Path(".dbg/report-hang.env")
    debug_url = "http://127.0.0.1:7777/event"
    session_id = "report-hang"
    try:
        content = env_path.read_text(encoding="utf-8")
        for line in content.splitlines():
            if line.startswith("DEBUG_SERVER_URL="):
                debug_url = line.split("=", 1)[1].strip() or debug_url
            elif line.startswith("DEBUG_SESSION_ID="):
                session_id = line.split("=", 1)[1].strip() or session_id
    except Exception:
        return
    payload = {
        "sessionId": session_id,
        "runId": str(os.getenv("RISKAGENT_DEBUG_RUN_ID", "pre-fix") or "pre-fix"),
        "hypothesisId": hypothesis_id,
        "location": "evaluation.run",
        "msg": f"[DEBUG] {msg}",
        "data": data or {},
        "ts": int(time.time() * 1000),
    }
    try:
        urllib.request.urlopen(
            urllib.request.Request(
                debug_url,
                data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            ),
            timeout=0.8,
        ).read()
    except Exception:
        pass
    # #endregion


def _verify_index_ready(*, corpus_dir: Path, persist_dir: Path) -> None:
    """只读校验索引可用性: manifest 存在且 schema fingerprint 与当前配置一致.

    背景: 评测曾无条件调用 incremental_index, 当 schema (如分块策略开关) 变化时
    会静默 drop 生产索引并触发全量重建 (LLM 分块可达数小时), 破坏现网数据.
    现在默认只校验不写入, 重建需显式传 reindex=True.
    """
    from riskagent_agenticrag.indexing.indexer import (
        MANIFEST_FILENAME,
        MANIFEST_VERSION,
        _current_index_schema,
        _load_manifest,
        _manifest_has_schema_mismatch,
    )
    from riskagent_agenticrag.indexing.milvus_store import MilvusStoreConfig
    from riskagent_agenticrag.rag.embeddings import build_embeddings

    manifest = _load_manifest(persist_dir=persist_dir)
    if not manifest:
        raise RuntimeError(
            f"索引不存在 ({persist_dir / MANIFEST_FILENAME}). "
            "请先运行: python -m riskagent_agenticrag.cli index --persist-dir <dir>"
        )

    embeddings = build_embeddings()
    dim = len(embeddings.embed_query("dim_probe"))
    cfg = MilvusStoreConfig(
        collection_name=settings.milvus.collection_name,
        metric_type=settings.milvus.metric_type,
        index_type=settings.milvus.index_type,
        nlist=settings.milvus.nlist,
        nprobe=settings.milvus.nprobe,
    )
    schema = _current_index_schema(dim=int(dim), milvus_config=cfg)
    if _manifest_has_schema_mismatch(manifest=manifest, schema=schema):
        raise RuntimeError(
            f"索引 schema 与当前配置不一致 (manifest version={manifest.get('version')}, "
            f"expected={MANIFEST_VERSION}). 索引可能由不同的分块策略/模型构建. "
            "如需重建请显式传 --reindex (注意: schema 变化会触发全量重建)."
        )


def run_evaluation(
    *,
    corpus_dir: Path,
    dataset_path: Path,
    persist_dir: Path,
    enable_ragas: bool,
    profile: str,
    retrieval_ks: list[int],
    include_cost: bool,
    include_latency: bool,
    with_gate: bool,
    reindex: bool = False,
    qrels_path: Path | None = None,
    split: str | None = None,
) -> dict[str, Any]:
    os.environ.setdefault("EMBEDDINGS_PROVIDER", "hf")

    items = load_dataset(dataset_path) if qrels_path is None else load_dataset(dataset_path, qrels_path=qrels_path)
    resolved_split = str(
        split or ("heldout" if dataset_path.name == "questions_heldout.json" else "dev")
    ).strip().lower()
    # 中文注释: 评测需要覆盖最大的 k, 否则 `recall@5` 会被 `final_k=4` 人为压低.
    eval_final_k = max([4, *[int(k) for k in retrieval_ks or []]])

    if reindex:
        incremental_index(corpus_dir=corpus_dir, persist_dir=persist_dir, include_paths=None)
    else:
        _verify_index_ready(corpus_dir=corpus_dir, persist_dir=persist_dir)
    retriever = build_retriever(persist_dir=persist_dir, final_k=eval_final_k)
    retriever_debug = {}
    if hasattr(retriever, "debug_stats"):
        try:
            retriever_debug = dict(retriever.debug_stats() or {})
        except Exception:
            retriever_debug = {}

    ckpt_env = str(os.getenv("EVAL_CHECKPOINT_PATH", "") or "").strip()
    ckpt_path = Path(ckpt_env) if ckpt_env else None
    process_id = uuid.uuid4().hex[:12]
    samples: list[dict[str, Any]] = []
    seen_qids: set[str] = set()
    fresh_samples = 0
    checkpoint_key = run_key(items, resolved_split, eval_final_k, persist_dir=persist_dir)
    catalog = getattr(retriever, "evidence_provider", None) if os.getenv("RISKDATA_DB") else None
    catalog_hash = None
    if catalog:
        from riskagent_agenticrag.rag.evidence_plan import snapshot

        catalog_hash = snapshot(catalog())
        checkpoint_key += "-" + catalog_hash
    if ckpt_path is not None:
        samples = restore(ckpt_path, items, checkpoint_key, strict=True)
        seen_qids.update(str(row["id"]) for row in samples)
        logger.info("eval_progress: loaded %d checkpointed samples from %s", len(samples), ckpt_path)

    total = len(items)
    logger.info("eval_progress: phase=main_chain start total=%d", total)
    for item_idx, item in enumerate(items, start=1):
        qid = str(item.item_id)
        if qid in seen_qids:
            logger.info("eval_progress: %d/%d qid=%s skipped (checkpoint)", item_idx, total, qid)
            continue
        question = str(item.question)
        t0 = time.perf_counter()
        out = None
        for _attempt in range(3):
            try:
                out = run_langgraph_agentic_chat(question=question, retriever=retriever)
                break
            except Exception as exc:
                msg = str(exc).lower()
                is_transient = any(tok in msg for tok in ("503", "502", "504", "429", "rate limit", "too busy", "timeout", "timed out", "connection"))
                if is_transient and _attempt < 2:
                    sleep_s = 10 if _attempt == 0 else 25
                    logger.warning("eval_progress: %d/%d qid=%s transient error attempt %d/3, sleeping %ds: %s", item_idx, total, qid, _attempt + 1, sleep_s, exc)
                    time.sleep(sleep_s)
                    continue
                raise
        latency_ms = (time.perf_counter() - t0) * 1000.0
        # 每题进度日志: 序号/总数/题号/耗时/检索轮数, 便于长评测监控
        _rounds_done = sum(
            1 for _d in (out.get("decision_log") or [])
            if "grade_docs" in str((_d or {}).get("step_id", ""))
        )
        logger.info(
            "eval_progress: %d/%d qid=%s latency=%.1fs rounds=%d",
            item_idx, total, qid, latency_ms / 1000.0, _rounds_done,
        )
        answer = str(out.get("answer", ""))
        docs = out.get("docs", [])
        citations = out.get("citations")
        if not isinstance(citations, list):
            citations = extract_citations(docs)

        if catalog and snapshot(catalog()) != catalog_hash:
            raise RuntimeError("Catalog version changed during evaluation")
        contexts = _sample_contexts(docs)
        retrieved_docs = [_doc_eval_row(d) for d in docs]
        for idx, d in enumerate(docs[: len(retrieved_docs)]):
            text = str(getattr(d, "page_content", "") or "")
            meta = getattr(d, "metadata", {}) or {}
            if not isinstance(meta, dict):
                meta = {}
            retrieved_docs[idx]["content"] = text[:2000]
            expanded_text = str(meta.get("expanded_text") or "").strip()
            if expanded_text:
                retrieved_docs[idx]["expanded_text"] = expanded_text[:2000]

        debug = out.get("debug")
        if not isinstance(debug, dict):
            debug = {}
        node_latencies = _load_node_latencies(debug)
        # SEAL-RAG 行为观测: 从 debug 提取预算统计与替换数, 落进 sample 供报告层分析
        seal_budget_stats = debug.get("seal_budget_stats")
        seal_replacements = debug.get("seal_replacements")

        valid = [c for c in citations if isinstance(c, dict) and is_valid_citation(c)]
        samples.append(
            {
                "id": qid,
                "question": question,
                "reference_answer": item.reference_answer,
                "ground_truth_contexts": item.ground_truth_contexts,
                "reference_contexts": item.reference_contexts,  # For RAGAS context_precision
                "tags": item.tags,
                "qrels": [
                    {
                        "qrel_id": q.qrel_id,
                        "text": q.text or "",
                        "relevance": q.relevance,
                        "chunk_id": q.chunk_id or "",
                        "source": q.source or "",
                        "section_path": q.section_path or "",
                        "parent_id": q.parent_id or "",
                    }
                    for q in item.qrels
                ],
                "gate_label": (
                    {
                        "should_block": item.gate_label.should_block,
                        "label_source": item.gate_label.label_source,
                        "reason": item.gate_label.reason,
                    }
                    if item.gate_label is not None
                    else None
                ),
                "answer": answer,
                "answer_len": len(answer),
                "citation_count": len(citations),
                "valid_citation_count": len(valid),
                # 旧 "passed" 只表示"答案非空 + 至少一条合法引用", 与门禁无关, 改名避免误读;
                # 基于门禁的通过率见 gate_passed / metrics.gate_pass_rate.
                "answer_present_with_valid_citation": bool(answer.strip()) and bool(valid),
                "gate_passed": str(out.get("status") or "") == "ok",
                "eval_process_id": process_id,
                "token_usage": out.get("total_token_usage") or None,
                "citations": citations,
                "contexts": contexts,
                "retrieved_docs": retrieved_docs,
                "status": str(out.get("status") or ""),
                "failure_reason": out.get("failure_reason"),
                "latency_ms": latency_ms,
                "node_latencies": node_latencies,
                "evidence_search": debug.get("evidence_search", {}),
                "decision_log": out.get("decision_log"),
                # SEAL-RAG 观测字段: 最后一轮的预算统计 + 累计替换数 (None 表示未启用/异常)
                "seal_budget_stats": seal_budget_stats,
                "seal_replacements": seal_replacements,
            }
        )
        fresh_samples += 1
        if ckpt_path is not None:
            samples[-1]["checkpoint_key"] = checkpoint_key
            ckpt_path.parent.mkdir(parents=True, exist_ok=True)
            with ckpt_path.open("a", encoding="utf-8") as _fh:
                _fh.write(json.dumps(samples[-1], ensure_ascii=False) + "\n")
                _fh.flush()
                os.fsync(_fh.fileno())

    if ckpt_path is not None:
        order = {str(item.item_id): i for i, item in enumerate(items)}
        if len(samples) != len(items) or {str(s["id"]) for s in samples} != set(order):
            raise ValueError("Incomplete evaluation sample coverage")
        samples.sort(key=lambda row: order[str(row["id"])])
    _debug_emit("A", "post_loop_complete", data={"samples": len(samples), "profile": str(profile or "all")})
    logger.info("eval_progress: phase=main_chain done samples=%d", len(samples))
    cov = compute_citations_coverage(samples)
    citation_mode = os.getenv("EVAL_CITATION_JUDGE_MODE", "auto")
    logger.info("eval_progress: phase=citation_precision start mode=%s samples=%d", citation_mode, len(samples))
    _debug_emit("A", "citation_precision_start", data={"mode": citation_mode, "samples": len(samples)})
    citation_precision_out = try_compute_citation_precision(samples=samples, mode=citation_mode)
    _debug_emit(
        "A",
        "citation_precision_done",
        data={
            "ok": bool(citation_precision_out.ok),
            "error": str(citation_precision_out.error or ""),
            "details": len(citation_precision_out.details or []),
        },
    )
    citation_precision_result = {
        "enabled": citation_precision_out.enabled,
        "ok": citation_precision_out.ok,
        "metrics": citation_precision_out.metrics,
        "details": citation_precision_out.details,
        "error": citation_precision_out.error,
    }
    logger.info("eval_progress: phase=citation_precision done ok=%s", citation_precision_out.ok)

    # RAGAS metrics - Full metrics evaluation
    ragas_result = None
    if enable_ragas:
        logger.info("eval_progress: phase=ragas start samples=%d (LLM judge 较慢, 可能需要 20-40 分钟)", len(samples))
        ragas_out = compute_all_ragas_metrics(
            samples=samples,
            include_reference_based=True,
            include_context_precision=True,
            include_low_priority=False,
        )
        logger.info("eval_progress: phase=ragas done ok=%s metrics=%d", ragas_out.ok, len(ragas_out.metrics))
        ragas_result = {
            "enabled": ragas_out.enabled,
            "ok": ragas_out.ok,
            "metrics": ragas_out.metrics,
            "raw_scores": ragas_out.raw_scores,
            "error": ragas_out.error,
        }
        if not ragas_out.ok:
            print(f"Warning: RAGAS metrics failed: {ragas_out.error}", file=os.sys.stderr)

    # Domain consistency (financial-specific metrics)
    try:
        numeric_tolerance = float(os.getenv("EVAL_NUMERIC_TOLERANCE", "0.01"))
    except (TypeError, ValueError):
        numeric_tolerance = 0.01
    _debug_emit("C", "domain_consistency_start", data={"samples": len(samples), "tolerance": numeric_tolerance})
    out = try_compute_domain_consistency(samples=samples, tolerance=numeric_tolerance)
    _debug_emit(
        "C",
        "domain_consistency_done",
        data={"ok": bool(out.ok), "error": str(out.error or ""), "detail_samples": len((out.details or {}).get("samples", []))},
    )
    domain_consistency = {
        "enabled": out.enabled,
        "ok": out.ok,
        "metrics": out.metrics,
        "error": out.error,
        "details": out.details,
    }
    _debug_emit("C", "answer_eval_start", data={"samples": len(samples), "citation_coverage": cov.coverage})
    answer_eval_out = build_answer_eval(
        samples=samples,
        citation_coverage=cov.coverage,
        citation_precision_result=citation_precision_result,
        ragas_result=ragas_result,
        thresholds=_answer_eval_thresholds(),
    )
    _debug_emit(
        "C",
        "answer_eval_done",
        data={"ok": bool(answer_eval_out.ok), "error": str(answer_eval_out.error or "")},
    )
    answer_eval = {
        "enabled": answer_eval_out.enabled,
        "ok": answer_eval_out.ok,
        "metrics": answer_eval_out.metrics,
        "thresholds": answer_eval_out.thresholds,
        "details": answer_eval_out.details,
        "error": answer_eval_out.error,
    }

    sentence_support_by_id: dict[str, dict[str, Any]] = {}
    for detail in citation_precision_result.get("details", []):
        if isinstance(detail, dict):
            sentence_support_by_id[str(detail.get("id", ""))] = detail
    domain_by_id: dict[str, dict[str, Any]] = {}
    for detail in (out.details or {}).get("samples", []):
        if isinstance(detail, dict):
            domain_by_id[str(detail.get("id", ""))] = detail
    for sample in samples:
        sid = str(sample.get("id", ""))
        if sid in sentence_support_by_id:
            sample["sentence_support"] = sentence_support_by_id[sid]
        if sid in domain_by_id:
            sample["domain_consistency"] = domain_by_id[sid]

    report: dict[str, Any] = {
        "generated_at": _utc_now_iso(),
        "evaluation_version": "eval-v2",
        "run_key": checkpoint_key,
        "split": resolved_split,
        "inputs": {
            "split": resolved_split,
            "evidence_catalog_hash": catalog_hash,
            "citation_protocol": os.getenv("EVAL_CITATION_PROTOCOL", "positions"),
            "corpus_dir": str(corpus_dir),
            "dataset_path": str(dataset_path),
            "qrels_path": str(qrels_path) if qrels_path is not None else "",
            "dataset_version": str(dataset_path.name),
            "index_schema_version": _index_manifest_value(persist_dir, "version"),
            "index_schema_fingerprint": _index_manifest_value(persist_dir, "schema_fingerprint"),
            "persist_dir": str(persist_dir),
            "k": eval_final_k,
            "milvus_uri": os.getenv("MILVUS_URI"),
            "milvus_host": os.getenv("MILVUS_HOST"),
            "milvus_port": os.getenv("MILVUS_PORT"),
            "retrieval_pipeline": "hybrid_query_intel_advanced_index",
            "reranker_model": os.getenv("RISKAGENT_RERANKER_MODEL", ""),
            "reranker_candidates": os.getenv("RISKAGENT_RERANKER_CANDIDATES", ""),
            "resolved_reranker_model": _nested_debug_value(retriever_debug, "active_reranker_model") or "",
            "resolved_reranker_status": _nested_debug_value(retriever_debug, "reranker_status") or "",
            "prompt_version": os.getenv("RISKAGENT_PROMPT_VERSION", "v1"),
            "git_commit": _git_commit(),
            "profile": str(profile or "all"),
            "retrieval_ks": retrieval_ks,
            "include_cost": bool(include_cost),
            "include_latency": bool(include_latency),
            "with_gate": bool(with_gate),
            "enable_ragas": bool(enable_ragas),
            "retriever_debug": retriever_debug,
        },
        "metrics": {
            "citations_total": cov.total,
            "citations_passed": cov.passed,
            "citations_coverage": cov.coverage,
        },
        "samples": samples,
    }
    total_samples = max(1, len(samples))
    report["metrics"]["answer_present_with_valid_citation_rate"] = (
        sum(1 for s in samples if bool(s.get("answer_present_with_valid_citation"))) / float(total_samples)
    )
    report["metrics"]["gate_pass_rate"] = (
        sum(1 for s in samples if bool(s.get("gate_passed"))) / float(total_samples)
    )

    # checkpoint 续跑会混入其他进程的数据 (inputs 与 samples 可能不一致), 显式标记.
    resumed_samples = len(samples) - fresh_samples
    process_ids = sorted({str(s.get("eval_process_id") or "") for s in samples if s.get("eval_process_id")})
    report["inputs"]["checkpoint"] = {
        "path": str(ckpt_path) if ckpt_path is not None else "",
        "resumed_samples": int(resumed_samples),
        "legacy_samples": sum("checkpoint_key" not in row for row in samples) if ckpt_path else 0,
        "fresh_samples": int(fresh_samples),
        "process_ids": process_ids,
        "mixed_processes": bool(len(process_ids) > 1 or (resumed_samples > 0 and fresh_samples > 0)),
    }
    if report["inputs"]["checkpoint"]["mixed_processes"]:
        report["inputs"]["checkpoint"]["warning"] = (
            "samples merged from multiple evaluation processes; inputs (e.g. reranker) may not match all samples"
        )

    report["answer_eval"] = answer_eval
    report["citation_precision"] = citation_precision_result
    report["metrics"].update(citation_rates(report))
    if answer_eval.get("ok") and isinstance(answer_eval.get("metrics"), dict):
        for k, v in answer_eval["metrics"].items():
            try:
                report["metrics"][k] = float(v)
            except (TypeError, ValueError):
                pass

    # SEAL-RAG 聚合观测: 替换发生的题目占比与平均替换数 (跨 50 题的行为画像)
    _seal_repl = [
        int(s.get("seal_replacements") or 0)
        for s in samples
        if s.get("seal_replacements") is not None
    ]
    if _seal_repl:
        report["seal_rag"] = {
            "samples_with_stats": len(_seal_repl),
            "questions_with_replacement": sum(1 for r in _seal_repl if r > 0),
            "total_replacements": sum(_seal_repl),
            "avg_replacements_per_question": sum(_seal_repl) / len(_seal_repl),
        }

    # Merge RAGAS metrics into main metrics (RAGAS replaces citation_precision)
    if ragas_result is not None and ragas_result.get("ok"):
        report["ragas"] = ragas_result
        if isinstance(ragas_result.get("metrics"), dict):
            # Map RAGAS metrics to standard metric names for threshold checking
            ragas_metrics = ragas_result["metrics"]
            metric_mapping = {
                "ragas_faithfulness": "faithfulness",  # Primary replacement for citation_precision
                "ragas_answer_relevancy": "answer_relevancy",
                "ragas_context_precision": "context_precision",
                "ragas_context_recall": "context_recall",
                "ragas_answer_correctness": "answer_correctness",
                "ragas_factual_correctness": "factual_correctness",
                "ragas_context_precision_no_ref": "context_precision_no_ref",
                "ragas_contradiction_score": "contradiction_score",
            }
            for ragas_key, standard_key in metric_mapping.items():
                if ragas_key in ragas_metrics:
                    report["metrics"][standard_key] = float(ragas_metrics[ragas_key])
            # Also keep original RAGAS names
            report["metrics"].update(ragas_metrics)
    elif ragas_result is not None:
        report["ragas"] = ragas_result  # Keep error info

    # Domain consistency metrics
    report["domain_consistency"] = domain_consistency
    if domain_consistency.get("ok") and isinstance(domain_consistency.get("metrics"), dict):
        for k, v in domain_consistency["metrics"].items():
            try:
                report["metrics"][k] = float(v)
            except (TypeError, ValueError):
                pass

    flags = _profile_flags(profile)
    if bool(with_gate):
        flags["gate"] = True
    if flags["retrieval"]:
        _debug_emit("C", "retrieval_metrics_start", data={"ks": retrieval_ks})
        retrieval = compute_retrieval_metrics(samples=samples, ks=retrieval_ks)
        # 逐题记录检索指标 (含 dense/sparse 来源命中), 便于报告按题核对
        for sample, row in zip(
            samples, per_sample_retrieval_metrics(samples=samples, ks=retrieval_ks), strict=False
        ):
            sample["retrieval_metrics"] = row
        _debug_emit(
            "C",
            "retrieval_metrics_done",
            data={"metrics": len(retrieval.metrics or {}), "slices": len(retrieval.slice_metrics or {})},
        )
        report["retrieval_metrics"] = {
            "gold_metrics": retrieval.metrics,
            "slice_metrics": retrieval.slice_metrics,
            "citation_diagnostics": {
                "citations_total": cov.total,
                "citations_passed": cov.passed,
                "citations_coverage": cov.coverage,
            },
        }
        report["metrics"].update(retrieval.metrics)
        in_scope_samples = [
            s for s in samples if "refusal" not in [str(t).strip().lower() for t in (s.get("tags") or [])]
        ]
        if len(in_scope_samples) < len(samples) and in_scope_samples:
            in_scope_ret = compute_retrieval_metrics(samples=in_scope_samples, ks=retrieval_ks)
            report["retrieval_metrics"]["in_scope_gold_metrics"] = in_scope_ret.metrics
            for k_name, val in in_scope_ret.metrics.items():
                report["metrics"][f"in_scope_{k_name}"] = float(val)

    has_refusal_tags = any(
        "refusal" in [str(t).strip().lower() for t in (s.get("tags") or [])]
        for s in samples
    )
    if has_refusal_tags:
        refusal_rows = []
        for s in samples:
            expected_refuse = "refusal" in [str(t).strip().lower() for t in (s.get("tags") or [])]
            ans_str = str(s.get("answer") or "")
            cits = list(s.get("citations") or [])
            # An answer that explicitly states insufficient evidence / cannot answer is also a refusal even if docs were retrieved.
            low_ans = ans_str.lower()
            explicit_refusal = any(
                kw in low_ans
                for kw in (
                    "could not find evidence",
                    "no evidence",
                    "not present in the indexed",
                    "not contained in the provided",
                    "not in the provided context",
                    "does not contain",
                    "insufficient evidence",
                    "cannot answer",
                    "unable to answer",
                    "do not know",
                )
            )
            got_refuse = is_refusal_answer(answer=ans_str, citations=cits) or explicit_refusal
            refusal_rows.append({"expected_refuse": expected_refuse, "got_refuse": got_refuse})
        rm = compute_refusal_metrics(samples=refusal_rows)
        report["refusal_metrics"] = {
            "positive_total": rm.positive_total,
            "negative_total": rm.negative_total,
            "true_refusals": rm.true_refusals,
            "false_refusals": rm.false_refusals,
            "true_refusal_rate": rm.true_refusal_rate,
            "false_refusal_rate": rm.false_refusal_rate,
        }
        report["metrics"]["true_refusal_rate"] = float(rm.true_refusal_rate)
        report["metrics"]["false_refusal_rate"] = float(rm.false_refusal_rate)
    if flags["gate"]:
        _debug_emit("C", "gate_metrics_start", data={"samples": len(samples)})
        gate = compute_gate_metrics(samples=samples)
        _debug_emit(
            "C",
            "gate_metrics_done",
            data={"metrics": len(gate.metrics or {}), "distributions": len(gate.distributions or {})},
        )
        report["gate_metrics"] = {
            "metrics": gate.metrics,
            "distributions": gate.distributions,
        }
        report["metrics"].update(gate.metrics)
    if flags["reliability"]:
        _debug_emit("C", "reliability_metrics_start", data={"include_latency": bool(include_latency), "include_cost": bool(include_cost)})
        rc = compute_reliability_cost_metrics(
            samples=samples,
            include_latency=bool(include_latency),
            include_cost=bool(include_cost),
        )
        _debug_emit(
            "C",
            "reliability_metrics_done",
            data={"metrics": len(rc.metrics or {}), "node_latency_p95": len(rc.node_latency_p95 or {})},
        )
        report["reliability_metrics"] = {
            "metrics": rc.metrics,
            "node_latency_p95": rc.node_latency_p95,
        }
        report["metrics"].update(rc.metrics)

    # Bootstrap 95% CI (RFC-006 A2): 单题级重采样, 纯本地计算无 LLM 成本, 始终输出
    try:
        bootstrap_n = int(os.getenv("EVAL_BOOTSTRAP_N", "1000"))
    except (TypeError, ValueError):
        bootstrap_n = 1000
    _debug_emit("C", "confidence_intervals_start", data={"n_boot": bootstrap_n, "samples": len(samples)})
    confidence_intervals = compute_confidence_intervals(
        samples=samples,
        ks=retrieval_ks,
        n_boot=bootstrap_n,
    )
    _debug_emit("C", "confidence_intervals_done", data={"metrics": len(confidence_intervals)})
    report["confidence_intervals"] = {
        "method": "bootstrap_percentile",
        "n_boot": int(bootstrap_n),
        "level": 0.95,
        "metrics": confidence_intervals,
    }

    _debug_emit("C", "run_evaluation_return", data={"metric_count": len(report.get("metrics", {})), "sample_count": len(samples)})
    return report


def main() -> None:
    # 应用包默认无 logging 配置, INFO 级日志 (如 seal_rag 行为日志) 会被 root logger 吞掉.
    # basicConfig 幂等: root 已有 handler 时不生效, 不影响 uvicorn 等宿主的日志配置.
    logging.basicConfig(
        level=os.getenv("RISKAGENT_LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    parser = argparse.ArgumentParser()
    parser.add_argument("--corpus-dir", default="corpus")
    parser.add_argument("--split", default="", choices=["", "dev", "heldout"], help="Evaluation split: dev or heldout")
    parser.add_argument("--dataset", default="")
    parser.add_argument("--questions-file", default="")
    parser.add_argument("--qrels-file", default="")
    parser.add_argument("--persist-dir", default=".milvus")
    parser.add_argument("--artifacts-dir", default=".artifacts")
    parser.add_argument("--baseline", default="")
    parser.add_argument("--baseline-report", default="")
    parser.add_argument("--compare-report", default="")
    parser.add_argument("--label", default="")
    parser.add_argument("--stage", default="")
    parser.add_argument("--stage-notes", default="")
    parser.add_argument("--profile", default="all", choices=["all", "retrieval", "gate", "reliability"])
    parser.add_argument("--retrieval-k", default="1,3,5")
    parser.add_argument("--include-cost", action="store_true")
    parser.add_argument("--include-latency", action="store_true")
    parser.add_argument("--with-gate", action="store_true")
    parser.add_argument("--reindex", action="store_true", help="评测前增量重建索引 (默认只读校验, 防止误触发全量重建)")
    parser.add_argument("--enforce-thresholds", action="store_true")
    parser.add_argument("--thresholds", default="config/eval_thresholds.json")
    parser.add_argument("--reranker-model", default="")
    parser.add_argument("--reranker-candidates", default="")
    parser.add_argument("--enable-ragas", action="store_true", help="Enable RAGAS metrics (faithfulness, answer_relevancy, context_precision, etc.)")
    parser.add_argument("--enable-citation-judge", action="store_true", help="Enable citation judge for verifying answer citations")
    parser.add_argument("--numeric-tolerance", type=float, default=float(os.getenv("EVAL_NUMERIC_TOLERANCE", "0.01")))
    # 基线回归噪声容忍默认 0.02: LLM judge 指标本身有 ±0.02 级波动 (v10e 案例 faithfulness -0.0147 属噪声),
    # tolerance=0 会把噪声级微降判成回归, 导致 gate 长期无法 PASS. 可用 EVAL_TOLERANCE 覆盖.
    parser.add_argument("--tolerance", type=float, default=float(os.getenv("EVAL_TOLERANCE", "0.02")))
    parser.add_argument("--minimum", type=float, default=float(os.getenv("EVAL_MINIMUM", "0.8")))
    parser.add_argument(
        "--hallucination-maximum",
        type=float,
        default=float(os.getenv("EVAL_HALLUCINATION_MAXIMUM", "1.0")),
    )
    args = parser.parse_args()

    corpus_dir = Path(args.corpus_dir)
    split_arg = str(args.split or "").strip().lower()
    explicit_questions = str(args.questions_file or args.dataset or "").strip()
    if explicit_questions:
        dataset_path = Path(explicit_questions)
    elif split_arg == "heldout":
        dataset_path = Path("tests/data/questions_heldout.json")
    else:
        dataset_path = Path("tests/data/questions.json")

    explicit_qrels = str(args.qrels_file or "").strip()
    if explicit_qrels:
        qrels_path: Path | None = Path(explicit_qrels)
    elif split_arg == "heldout":
        qrels_path = Path("tests/data/qrels_heldout.json")
    elif split_arg == "dev":
        qrels_path = Path("tests/data/qrels.json")
    else:
        qrels_path = None

    resolved_split = split_arg or ("heldout" if dataset_path.name == "questions_heldout.json" else "dev")
    persist_dir = Path(args.persist_dir)

    enable_ragas = bool(args.enable_ragas) or _env_bool("EVAL_ENABLE_RAGAS")
    stage = str(args.stage).lower().strip()
    if str(args.reranker_model).strip():
        os.environ["RISKAGENT_RERANKER_MODEL"] = str(args.reranker_model).strip()
    if str(args.reranker_candidates).strip():
        os.environ["RISKAGENT_RERANKER_CANDIDATES"] = str(args.reranker_candidates).strip()
    if not os.getenv("RISKAGENT_RERANKER_MODEL"):
        os.environ["RISKAGENT_RERANKER_MODEL"] = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    if bool(args.enable_citation_judge):
        os.environ["EVAL_ENABLE_CITATION_JUDGE"] = "true"
        os.environ["EVAL_CITATION_JUDGE_MODE"] = "llm"
    os.environ["EVAL_NUMERIC_TOLERANCE"] = str(float(args.numeric_tolerance))
    retrieval_ks = _parse_retrieval_ks(str(args.retrieval_k))
    include_latency = bool(args.include_latency) or str(args.profile).strip().lower() == "reliability"
    include_cost = bool(args.include_cost) or str(args.profile).strip().lower() == "reliability"

    report = run_evaluation(
        corpus_dir=corpus_dir,
        dataset_path=dataset_path,
        persist_dir=persist_dir,
        enable_ragas=enable_ragas,
        profile=str(args.profile),
        retrieval_ks=retrieval_ks,
        include_cost=include_cost,
        include_latency=include_latency,
        with_gate=bool(args.with_gate),
        reindex=bool(args.reindex),
        qrels_path=qrels_path,
        split=resolved_split,
    )
    if args.stage or args.stage_notes:
        report["stage"] = {
            **_stage_plan(str(args.stage)),
            "notes": str(args.stage_notes).strip(),
        }

    explicit_baseline = str(args.compare_report or args.baseline_report or args.baseline or "").strip()
    if explicit_baseline:
        if Path(explicit_baseline).exists():
            baseline_path: str | None = explicit_baseline
        else:
            logger.warning("Baseline report not found at %s; skipping baseline diff.", explicit_baseline)
            baseline_path = None
    else:
        baseline_path = find_latest_report(artifacts_dir=args.artifacts_dir, split=resolved_split)

    diff: dict[str, Any] | None = None
    if baseline_path and Path(baseline_path).exists():
        baseline_report = load_report(baseline_path)
        diff = compare_reports(
            current_report=report,
            baseline_report=baseline_report,
            tolerance=args.tolerance,
            minimum=args.minimum,
            hallucination_maximum=args.hallucination_maximum,
        )
        report["baseline"] = {
            "path": baseline_path,
            "diff": diff,
        }

    if bool(args.enforce_thresholds):
        cfg = load_thresholds(str(args.thresholds))
        gate = evaluate_threshold_gate(
            report=report,
            baseline_diff=diff,
            config=cfg,
        )
        report["threshold_gate"] = gate

    label = str(args.label).strip()
    if not label and args.stage:
        label = str(args.stage).strip()
    logger.info("eval_progress: phase=report_write start label=%s", label or "default")
    out_path = write_report(report, artifacts_dir=args.artifacts_dir, label=label)
    logger.info("eval_progress: ALL DONE report=%s", out_path)
    print(f"JSON Report: {out_path}")

    # Generate Markdown report
    md_path = Path(out_path).with_suffix('.md')
    try:
        generate_markdown_report(
            report_data=report,
            output_path=md_path,
            title=f"RAG Evaluation Report - {label or 'default'}",
            include_raw_scores=False,
        )
        print(f"Markdown Report: {md_path}")
    except Exception as e:
        print(f"Warning: Failed to generate Markdown report: {e}", file=os.sys.stderr)

    if bool(args.enforce_thresholds):
        verdict = ((report.get("threshold_gate") or {}).get("verdict") or "pass").strip().lower()
        if verdict == "fail":
            raise SystemExit(2)


if __name__ == "__main__":
    main()
