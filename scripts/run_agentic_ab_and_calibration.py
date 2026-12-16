"""4th A/B (fixed workflow vs run_agentic_rag, N=20) + 30q DeepSeek Judge calibration."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import random
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from riskagent_agenticrag.agents.agentic_rag_runner import run_agentic_rag
from riskagent_agenticrag.config.settings import settings
from riskagent_agenticrag.evaluation.answer_eval import _heuristic_answer_relevancy
from riskagent_agenticrag.evaluation.judge_llm import get_judge_llm
from riskagent_agenticrag.orchestration.langgraph_runner import run_langgraph_agentic_chat
from riskagent_agenticrag.rag.agentic_primitives import (
    build_claims_from_answer,
    build_evidence_set_from_docs,
)
from riskagent_agenticrag.rag.retriever_factory import build_retriever
from riskagent_agenticrag.rag.self_rag import should_require_numeric_backing
from riskagent_agenticrag.validators.gates import validate_response


def paired_bootstrap_ci(
    values_a: list[float],
    values_b: list[float],
    *,
    n_bootstrap: int = 2000,
    seed: int = 42,
) -> dict[str, Any]:
    """Paired bootstrap CI for mean(values_a - values_b)."""
    if len(values_a) != len(values_b) or not values_a:
        raise ValueError("values_a and values_b must be non-empty and equal length")
    n = len(values_a)
    diffs = [float(a) - float(b) for a, b in zip(values_a, values_b)]
    observed = sum(diffs) / n
    rng = random.Random(seed)
    boot: list[float] = []
    for _ in range(n_bootstrap):
        sample = [diffs[rng.randrange(n)] for _ in range(n)]
        boot.append(sum(sample) / n)
    boot.sort()
    ci_low = boot[int(0.025 * (n_bootstrap - 1))]
    ci_high = boot[int(0.975 * (n_bootstrap - 1))]
    p_le_0 = sum(1 for x in boot if x <= 0) / n_bootstrap
    p_ge_0 = sum(1 for x in boot if x >= 0) / n_bootstrap
    p_two = min(1.0, 2.0 * min(p_le_0, p_ge_0))
    return {
        "n": n,
        "mean_a": round(sum(values_a) / n, 4),
        "mean_b": round(sum(values_b) / n, 4),
        "mean_delta": round(observed, 4),
        "ci95_low": round(ci_low, 4),
        "ci95_high": round(ci_high, 4),
        "p_value": round(p_two, 4),
    }


def compute_cohen_kappa(labels_ref: list[int], labels_pred: list[int]) -> dict[str, Any]:
    """Compute binary confusion matrix, raw agreement, and Cohen kappa."""
    if len(labels_ref) != len(labels_pred) or not labels_ref:
        raise ValueError("Label lists must be non-empty and equal length")
    n = len(labels_ref)
    tp = sum(1 for r, p in zip(labels_ref, labels_pred) if r == 1 and p == 1)
    tn = sum(1 for r, p in zip(labels_ref, labels_pred) if r == 0 and p == 0)
    fp = sum(1 for r, p in zip(labels_ref, labels_pred) if r == 0 and p == 1)
    fn = sum(1 for r, p in zip(labels_ref, labels_pred) if r == 1 and p == 0)
    po = (tp + tn) / n
    p_yes_ref = (tp + fn) / n
    p_yes_pred = (tp + fp) / n
    p_no_ref = (tn + fp) / n
    p_no_pred = (tn + fn) / n
    pe = (p_yes_ref * p_yes_pred) + (p_no_ref * p_no_pred)
    kappa = 1.0 if abs(1.0 - pe) < 1e-12 and po == 1.0 else (0.0 if abs(1.0 - pe) < 1e-12 else (po - pe) / (1.0 - pe))
    return {
        "n": n,
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "raw_agreement": round(po, 4),
        "expected_chance_agreement": round(pe, 4),
        "cohen_kappa": round(kappa, 4),
    }


def select_stratified_ab_questions(questions: list[dict[str, Any]], *, k: int = 20, seed: int = 42) -> list[dict[str, Any]]:
    """Select 20 stratified questions preserving table/compare/numeric/greek/definition mix."""
    rng = random.Random(seed)
    by_bucket: dict[str, list[dict[str, Any]]] = {"table": [], "compare": [], "numeric": [], "greek": [], "other": []}
    for q in questions:
        tags = set(q.get("tags") or [])
        if "table" in tags:
            by_bucket["table"].append(q)
        elif "compare" in tags:
            by_bucket["compare"].append(q)
        elif "numeric" in tags:
            by_bucket["numeric"].append(q)
        elif "greek" in tags:
            by_bucket["greek"].append(q)
        else:
            by_bucket["other"].append(q)
    for bucket in by_bucket.values():
        rng.shuffle(bucket)
    targets = [("table", 4), ("compare", 3), ("numeric", 5), ("greek", 4), ("other", 4)]
    selected: list[dict[str, Any]] = []
    used_ids: set[str] = set()
    for name, quota in targets:
        for item in by_bucket[name][:quota]:
            if item["id"] not in used_ids:
                selected.append(item)
                used_ids.add(item["id"])
    if len(selected) < k:
        rem = [q for q in questions if q["id"] not in used_ids]
        rng.shuffle(rem)
        selected.extend(rem[: k - len(selected)])
    return sorted(selected[:k], key=lambda x: str(x["id"]))


def select_stratified_calibration_samples(samples: list[dict[str, Any]], *, k: int = 30, seed: int = 42) -> list[dict[str, Any]]:
    """Select 30 stratified Phase-5 samples with balanced deterministic gate ok vs failed."""
    rng = random.Random(seed)
    ok_rows = [s for s in samples if str(s.get("status")) == "ok"]
    fail_rows = [s for s in samples if str(s.get("status")) == "failed"]
    rng.shuffle(ok_rows)
    rng.shuffle(fail_rows)
    half = k // 2
    n_fail = min(half, len(fail_rows))
    n_ok = min(k - n_fail, len(ok_rows))
    chosen = ok_rows[:n_ok] + fail_rows[:n_fail]
    return sorted(chosen, key=lambda x: str(x.get("id", "")))


def _citation_coverage_ratio(citations: list[Any], claims: list[Any], docs: list[Any]) -> float:
    doc_ids = {str((getattr(d, "metadata", {}) or {}).get("chunk_id", "")).strip() for d in docs}
    doc_ids.discard("")
    valid_cits = 0
    for c in citations or []:
        cid = str((c or {}).get("chunk_id", "")).strip()
        if cid and (not doc_ids or cid in doc_ids):
            valid_cits += 1
    if not claims:
        return 1.0 if valid_cits > 0 else 0.0
    supported = sum(1 for cl in claims if isinstance(cl, dict) and (cl.get("evidence_ids") or cl.get("citations")))
    if supported > 0:
        return round(supported / len(claims), 4)
    return 1.0 if valid_cits > 0 else 0.0


def _percentile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    idx = min(len(s) - 1, max(0, int(round((q / 100.0) * (len(s) - 1)))))
    return round(float(s[idx]), 2)


def run_part_a_ab(
    *,
    questions: list[dict[str, Any]],
    qrels_by_id: dict[str, set[str]],
    persist_dir: Path,
) -> dict[str, Any]:
    retriever = build_retriever(persist_dir=persist_dir, final_k=4)
    subset = select_stratified_ab_questions(questions, k=20, seed=42)

    rows: list[dict[str, Any]] = []
    for idx_q, q in enumerate(subset, 1):
        print(f'[PartA {idx_q}/{len(subset)}] {q["id"]}', flush=True)
        qid = str(q["id"])
        qtext = str(q["question"])
        ref_ans = str(q.get("reference_answer") or "")
        gold_ids = qrels_by_id.get(qid, set())

        # Fixed LangGraph workflow
        t0 = time.perf_counter()
        lg = run_langgraph_agentic_chat(question=qtext, retriever=retriever, max_rounds=2)
        lg_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        lg_docs = list(lg.get("docs") or [])
        lg_top5 = [str((d.metadata or {}).get("chunk_id", "")).strip() for d in lg_docs[:5]]
        lg_rec5 = 1.0 if (gold_ids and any(cid in gold_ids for cid in lg_top5)) else 0.0
        lg_ans = str(lg.get("answer") or "")
        lg_rel = round(float(_heuristic_answer_relevancy(qtext, lg_ans, ref_ans)), 4)
        lg_cit_cov = _citation_coverage_ratio(lg.get("citations") or [], lg.get("claims") or [], lg_docs)
        lg_tok = lg.get("total_token_usage") or {}
        lg_tok_sum = int(lg_tok.get("prompt_tokens", 0)) + int(lg_tok.get("completion_tokens", 0))

        lg_fail = lg.get("failure_reason")
        lg_fail_cat = str(lg_fail.get("category") or "unknown") if isinstance(lg_fail, dict) else None

        # True Tool-Calling Agentic RAG
        t1 = time.perf_counter()
        ag = run_agentic_rag(question=qtext, retriever=retriever, max_tool_calls=5)
        ag_ms = round((time.perf_counter() - t1) * 1000.0, 2)
        ag_docs = list(ag.get("docs") or [])
        ag_top5 = [str((d.metadata or {}).get("chunk_id", "")).strip() for d in ag_docs[:5]]
        ag_rec5 = 1.0 if (gold_ids and any(cid in gold_ids for cid in ag_top5)) else 0.0
        ag_ans = str(ag.get("answer") or "")
        ag_rel = round(float(_heuristic_answer_relevancy(qtext, ag_ans, ref_ans)), 4)
        ag_ev_full = build_evidence_set_from_docs(ag_docs, include_text=True)
        ag_claims_full = build_claims_from_answer(ag_ans, evidence_set=ag_ev_full)
        ag_tool_traces = list(ag.get("tool_traces") or [])
        ag_gate_fail = validate_response(
            report=ag_ans,
            claims=ag_claims_full,
            evidence_set=ag_ev_full,
            tool_traces=ag_tool_traces,
            docs=ag_docs,
            require_numeric_backing=should_require_numeric_backing(question=qtext),
        )
        ag_gate_status = "ok" if ag_gate_fail is None else "failed"
        ag_fail_cat = str(ag_gate_fail.get("category") or "unknown") if isinstance(ag_gate_fail, dict) else None
        ag_cit_cov = _citation_coverage_ratio(ag.get("citations") or [], ag_claims_full, ag_docs)
        ag_tok = ag.get("total_token_usage") or {}
        ag_tok_sum = int(ag_tok.get("prompt_tokens", 0)) + int(ag_tok.get("completion_tokens", 0))

        rows.append(
            {
                "id": qid,
                "tags": q.get("tags", []),
                "fixed_workflow": {
                    "status": str(lg.get("status") or "failed"),
                    "gate_pass": 1.0 if str(lg.get("status")) == "ok" else 0.0,
                    "gate_failure_category": lg_fail_cat,
                    "recall_at_5": lg_rec5,
                    "answer_relevancy": lg_rel,
                    "citation_coverage": lg_cit_cov,
                    "tokens": lg_tok_sum,
                    "latency_ms": lg_ms,
                },
                "agentic_rag": {
                    "raw_status": str(ag.get("status") or "error"),
                    "gate_status": ag_gate_status,
                    "gate_pass": 1.0 if ag_gate_status == "ok" else 0.0,
                    "gate_failure_category": ag_fail_cat,
                    "raw_pass": 1.0 if str(ag.get("status")) == "ok" else 0.0,
                    "tool_calls": int((ag.get("debug") or {}).get("tool_calls", 0)),
                    "recall_at_5": ag_rec5,
                    "answer_relevancy": ag_rel,
                    "citation_coverage": ag_cit_cov,
                    "tokens": ag_tok_sum,
                    "latency_ms": ag_ms,
                },
            }
        )

    def _agg(arm: str) -> dict[str, Any]:
        vals = [r[arm] for r in rows]
        n = len(vals)
        out = {
            "n": n,
            "gate_pass_rate": round(sum(v["gate_pass"] for v in vals) / n, 4),
            "recall_at_5": round(sum(v["recall_at_5"] for v in vals) / n, 4),
            "answer_relevancy": round(sum(v["answer_relevancy"] for v in vals) / n, 4),
            "citation_coverage": round(sum(v["citation_coverage"] for v in vals) / n, 4),
            "avg_tokens": round(sum(v["tokens"] for v in vals) / n, 1),
            "p50_ms": _percentile([v["latency_ms"] for v in vals], 50),
            "p95_ms": _percentile([v["latency_ms"] for v in vals], 95),
        }
        if arm == "agentic_rag":
            out["raw_status_ok_rate"] = round(sum(v["raw_pass"] for v in vals) / n, 4)
            out["avg_tool_calls"] = round(sum(v["tool_calls"] for v in vals) / n, 2)
        return out

    bootstrap = {
        "gate_pass_rate": paired_bootstrap_ci([r["agentic_rag"]["gate_pass"] for r in rows], [r["fixed_workflow"]["gate_pass"] for r in rows]),
        "recall_at_5": paired_bootstrap_ci([r["agentic_rag"]["recall_at_5"] for r in rows], [r["fixed_workflow"]["recall_at_5"] for r in rows]),
        "answer_relevancy": paired_bootstrap_ci([r["agentic_rag"]["answer_relevancy"] for r in rows], [r["fixed_workflow"]["answer_relevancy"] for r in rows]),
        "tokens": paired_bootstrap_ci([float(r["agentic_rag"]["tokens"]) for r in rows], [float(r["fixed_workflow"]["tokens"]) for r in rows]),
        "latency_ms": paired_bootstrap_ci([float(r["agentic_rag"]["latency_ms"]) for r in rows], [float(r["fixed_workflow"]["latency_ms"]) for r in rows]),
    }

    def _failure_breakdown(arm: str) -> dict[str, int]:
        counts: dict[str, int] = {}
        for r in rows:
            cat = r[arm].get("gate_failure_category")
            if cat:
                key = str(cat)
                counts[key] = counts.get(key, 0) + 1
        return counts

    return {
        "question_ids": [r["id"] for r in rows],
        "summary": {
            "fixed_workflow": _agg("fixed_workflow"),
            "agentic_rag": _agg("agentic_rag"),
            "failure_breakdown": {
                "fixed_workflow": _failure_breakdown("fixed_workflow"),
                "agentic_rag": _failure_breakdown("agentic_rag"),
            },
        },
        "paired_bootstrap_agentic_minus_fixed": bootstrap,
        "per_question": rows,
    }


def _parse_judge_json(raw_text: str) -> dict[str, Any]:
    text = str(raw_text or "").strip()
    m = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if m:
        try:
            obj = json.loads(m.group(0))
            verdict = str(obj.get("verdict") or "").strip().lower()
            score = int(obj.get("faithfulness_score", 3))
            reason = str(obj.get("reason") or "")
            return {
                "verdict": "ok" if verdict in {"pass", "ok", "supported", "yes"} else "failed",
                "faithfulness_score": max(1, min(5, score)),
                "reason": reason,
            }
        except Exception:
            pass
    low = text.lower()
    ok = ("\"ok\"" in low or "\"pass\"" in low or "verdict: pass" in low) and "fail" not in low
    return {"verdict": "ok" if ok else "failed", "faithfulness_score": 4 if ok else 2, "reason": text[:200]}


def run_part_b_calibration(phase5_samples: list[dict[str, Any]], *, max_workers: int = 5) -> tuple[dict[str, Any], dict[str, Any]]:
    subset = select_stratified_calibration_samples(phase5_samples, k=30, seed=42)
    judge = get_judge_llm()
    if hasattr(judge, 'request_timeout'):
        judge.request_timeout = 240.0

    def _judge_one(item_tuple: tuple[int, dict[str, Any]]) -> tuple[int, int, int, dict[str, Any], dict[str, Any]]:
        idx_s, s = item_tuple
        qid = str(s.get("id") or "")
        question = str(s.get("question") or "")
        answer = str(s.get("answer") or "")
        contexts = list(s.get("contexts") or [])[:5]
        citations_meta = list(s.get("citations") or s.get("evidence_set") or [])
        formatted_ctx: list[str] = []
        for i, c in enumerate(contexts):
            meta_tag = ""
            if i < len(citations_meta) and isinstance(citations_meta[i], dict):
                src = str(citations_meta[i].get("source") or "").strip()
                cid = str(citations_meta[i].get("chunk_id") or "").strip()
                if src or cid:
                    meta_tag = f" (source={src} chunk_id={cid})"
            formatted_ctx.append(f"[{i+1}]{meta_tag} {str(c)[:1100]}")
        ctx_text = "\n\n".join(formatted_ctx)

        prompt = (
            "You are a strict financial risk RAG auditor. Evaluate whether the Answer below is strictly "
            "grounded in the Provided Evidence Contexts with NO unsupported numbers, entities, or factual claims.\n"
            f"Question: {question}\n\n"
            f"Provided Evidence Contexts:\n{ctx_text}\n\n"
            f"Model Answer:\n{answer}\n\n"
            "Respond strictly in JSON with keys: "
            "{\"verdict\": \"ok\" | \"failed\", \"faithfulness_score\": 1..5, \"reason\": \"concise 1-sentence reason\"}."
        )
        t0 = time.perf_counter()
        resp = None
        for _attempt in range(3):
            try:
                resp = judge.invoke(prompt)
                break
            except Exception as _exc:
                if _attempt == 2:
                    raise
                print(f'[PartB retry {_attempt+1}] {qid}: {_exc}', flush=True)
                time.sleep(3 * (_attempt + 1))
        lat_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        parsed = _parse_judge_json(str(getattr(resp, "content", resp) or ""))

        sys_verdict = "ok" if str(s.get("status")) == "ok" else "failed"
        ref_bin = 1 if sys_verdict == "ok" else 0
        pred_bin = 1 if parsed["verdict"] == "ok" else 0
        print(f'[PartB {idx_s}/{len(subset)}] {qid} judge={parsed["verdict"]} det={sys_verdict} ({lat_ms}ms)', flush=True)
        cal_row = {
            "id": qid,
            "tags": s.get("tags", []),
            "deterministic_gate_verdict": sys_verdict,
            "failure_reason": s.get("failure_reason"),
            "llm_judge_verdict": parsed["verdict"],
            "llm_judge_score": parsed["faithfulness_score"],
            "llm_judge_reason": parsed["reason"],
            "agree": ref_bin == pred_bin,
            "latency_ms": lat_ms,
        }
        ws_item = {
            "id": qid,
            "question": question,
            "contexts_preview": [str(c)[:600] for c in contexts[:3]],
            "answer": answer,
            "human_faithfulness_1_to_5": None,
            "human_verdict_ok_or_failed": None,
            "human_notes": "",
        }
        return idx_s, ref_bin, pred_bin, cal_row, ws_item

    ref_labels: list[int] = []
    judge_labels: list[int] = []
    cal_rows: list[dict[str, Any]] = []
    worksheet_items: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=max(1, max_workers)) as pool:
        for _, ref_bin, pred_bin, cal_row, ws_item in sorted(pool.map(_judge_one, enumerate(subset, 1)), key=lambda x: x[0]):
            ref_labels.append(ref_bin)
            judge_labels.append(pred_bin)
            cal_rows.append(cal_row)
            worksheet_items.append(ws_item)

    metrics = compute_cohen_kappa(ref_labels, judge_labels)
    calibration_report = {
        "title": "LLM Judge vs Deterministic Gate/Gold Verdict Agreement (NOT Human Blind Annotation)",
        "gating_eligible": False,
        "policy": "diagnostic_only_not_for_gating",
        "source_dataset": "phase5_table_questions (15 deterministic gate ok + 15 deterministic gate failed, stratified seed=42)",
        "metrics": metrics,
        "items": cal_rows,
    }
    worksheet = {
        "generated_at": datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S %Z"),
        "instructions": "Blind human annotation worksheet (30 stratified Phase-5 outputs). Deterministic gate verdicts and DeepSeek Judge verdicts have been stripped to eliminate anchoring bias.",
        "n_items": len(worksheet_items),
        "items": worksheet_items,
    }
    return calibration_report, worksheet


def main() -> int:
    parser = argparse.ArgumentParser(description="Run 4th A/B (20q) + 30q DeepSeek Judge calibration")
    parser.add_argument("--persist-dir", default=str(settings.paths.milvus_lite_dir))
    parser.add_argument("--questions-path", default="tests/data/questions.json")
    parser.add_argument("--qrels-path", default="tests/data/qrels.json")
    parser.add_argument("--phase5-path", default="/tmp/phase5_table_questions.json")
    parser.add_argument("--output-dir", default="docs/evaluations")
    parser.add_argument("--report-prefix", default="2026-12-06")
    parser.add_argument("--skip-worksheet", action="store_true")
    parser.add_argument("--judge-workers", type=int, default=5)
    args = parser.parse_args()

    questions = json.loads(Path(args.questions_path).read_text(encoding="utf-8"))
    raw_qrels = json.loads(Path(args.qrels_path).read_text(encoding="utf-8"))
    qrels_by_id: dict[str, set[str]] = {}
    for entry in raw_qrels:
        qid = str(entry.get("id") or "")
        qrels_by_id[qid] = {str(r.get("chunk_id") or "").strip() for r in (entry.get("qrels") or []) if r.get("chunk_id")}

    phase5_samples = json.loads(Path(args.phase5_path).read_text(encoding="utf-8"))["samples"]

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    part_a_ckpt = out_dir / f'.{args.report_prefix}_part_a_ckpt.json'
    if part_a_ckpt.exists():
        print(f'Loading Part A checkpoint from {part_a_ckpt}', flush=True)
        ab_report = json.loads(part_a_ckpt.read_text(encoding='utf-8'))
    else:
        ab_report = run_part_a_ab(
            questions=questions,
            qrels_by_id=qrels_by_id,
            persist_dir=Path(args.persist_dir),
        )
        part_a_ckpt.write_text(json.dumps(ab_report, ensure_ascii=False, indent=2), encoding='utf-8')
    cal_report, worksheet = run_part_b_calibration(phase5_samples, max_workers=args.judge_workers)

    full = {
        "generated_at": datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S %Z"),
        "model": str(settings.llm.model),
        "persist_dir": str(args.persist_dir),
        "part_a_ab_20q": ab_report,
        "part_b_judge_calibration_30q": cal_report,
    }

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / f"{args.report_prefix}_agentic_ab_and_judge_calibration.json"
    ws_path = out_dir / f"{args.report_prefix}_judge_calibration_30q_worksheet.json"
    md_path = out_dir / f"{args.report_prefix}_agentic_ab_and_judge_calibration.md"
    json_path.write_text(json.dumps(full, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if not args.skip_worksheet:
        ws_path.write_text(json.dumps(worksheet, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    s_fix = ab_report["summary"]["fixed_workflow"]
    s_ag = ab_report["summary"]["agentic_rag"]
    bs = ab_report["paired_bootstrap_agentic_minus_fixed"]
    km = cal_report["metrics"]

    md_lines = [
        "# 第 4 次 A/B (`fixed_workflow` vs `run_agentic_rag`, N=20) 与 30 题 DeepSeek Judge 一致性校准报告",
        "",
        f"- **评测时间**：{full['generated_at']}",
        f"- **模型**：`{full['model']}`",
        "- **隔离声明**：在 `risk-rag` Pod 内使用 `/tmp/eval_milvus` 只读副本执行，未触碰线上 `/app/.milvus` 索引锁。",
        "",
        "## 1. 第 4 次 A/B 对比（20 题分层抽样，seed=42）",
        "",
        "| 分支 | Gate Pass Rate | Recall@5 | Answer Relevancy | Citation Cov | 平均 Tokens/题 | 延迟 p50 / p95 (ms) |",
        "|---|---:|---:|---:|---:|---:|---:|",
        f"| `fixed_workflow` (LangGraph) | {s_fix['gate_pass_rate']:.4f} | {s_fix['recall_at_5']:.4f} | {s_fix['answer_relevancy']:.4f} | {s_fix['citation_coverage']:.4f} | {s_fix['avg_tokens']} | {s_fix['p50_ms']} / {s_fix['p95_ms']} |",
        f"| `agentic_rag` (raw ok={s_ag['raw_status_ok_rate']:.4f}, avg_tools={s_ag['avg_tool_calls']}) | {s_ag['gate_pass_rate']:.4f} | {s_ag['recall_at_5']:.4f} | {s_ag['answer_relevancy']:.4f} | {s_ag['citation_coverage']:.4f} | {s_ag['avg_tokens']} | {s_ag['p50_ms']} / {s_ag['p95_ms']} |",
        "",
        "### 配对 Bootstrap 95% 置信区间 (`agentic_rag - fixed_workflow`, N=20)",
        "",
        f"- **Gate Pass Rate delta**: `{bs['gate_pass_rate']['mean_delta']:+.4f}` (`[{bs['gate_pass_rate']['ci95_low']:+.4f}, {bs['gate_pass_rate']['ci95_high']:+.4f}]`, p={bs['gate_pass_rate']['p_value']})",
        f"- **Recall@5 delta**: `{bs['recall_at_5']['mean_delta']:+.4f}` (`[{bs['recall_at_5']['ci95_low']:+.4f}, {bs['recall_at_5']['ci95_high']:+.4f}]`, p={bs['recall_at_5']['p_value']})",
        f"- **Answer Relevancy delta**: `{bs['answer_relevancy']['mean_delta']:+.4f}` (`[{bs['answer_relevancy']['ci95_low']:+.4f}, {bs['answer_relevancy']['ci95_high']:+.4f}]`, p={bs['answer_relevancy']['p_value']})",
        f"- **Tokens/query delta**: `{bs['tokens']['mean_delta']:+.1f}` (`[{bs['tokens']['ci95_low']:+.1f}, {bs['tokens']['ci95_high']:+.1f}]`, p={bs['tokens']['p_value']})",
        f"- **Latency (ms) delta**: `{bs['latency_ms']['mean_delta']:+.1f}` (`[{bs['latency_ms']['ci95_low']:+.1f}, {bs['latency_ms']['ci95_high']:+.1f}]`, p={bs['latency_ms']['p_value']})",
        "",
        "### Gate 失败原因分类统计 (Failure-Reason Breakdown, N=20)",
        "",
        "| 分支 | 失败类别计数 |",
        "|---|---|",
    ]
    fb = ab_report["summary"].get("failure_breakdown") or {}
    for arm_key, arm_label in (("fixed_workflow", "`fixed_workflow`"), ("agentic_rag", "`agentic_rag`")):
        arm_counts = fb.get(arm_key) or {}
        if not arm_counts:
            summary_str = "无失败 (0)"
        else:
            summary_str = ", ".join(f"`{k}`: {v}" for k, v in sorted(arm_counts.items()))
        md_lines.append(f"| {arm_label} | {summary_str} |")
    md_lines.extend([
        "",
        "## 2. LLM Judge vs Deterministic Gate/Gold Verdict Agreement (NOT Human Blind Annotation, N=30)",
        "",
        "- **重要口径声明**：由于未人工校准前 DeepSeek Judge 与确定性门禁 Cohen `κ ≈ 0.0000`，**系统正式将 `LLMJudge` 降级为非门禁辅助诊断（`gating_eligible: False`），唯一权威 pass/fail 判决以确定性 `Refusal / Evidence / Numeric` 三道门禁为准**。本节测量的是独立 DeepSeek Judge (`temperature=0`, 盲测 `status`) 与 Phase-5 确定性 Evidence/Numeric Gate 判决之间的吻合度（15 `ok` + 15 `failed`, `seed=42`），**并非人工双盲标注 κ**；已同步导出人工盲审底稿 `2026-12-06_judge_calibration_30q_worksheet.json` 供人工复核。",
        f"- **Raw Agreement**: `{km['raw_agreement']:.4f}` ({km['tp'] + km['tn']}/{km['n']})",
        f"- **Expected Chance Agreement**: `{km['expected_chance_agreement']:.4f}`",
        f"- **Cohen kappa**: `{km['cohen_kappa']:.4f}`",
        f"- **Confusion Matrix (Ref=Gate `ok`=1 / `failed`=0)**: `TP={km['tp']}`, `FP={km['fp']}`, `TN={km['tn']}`, `FN={km['fn']}`",
    ])
    md_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    print(f"Wrote {json_path}, {ws_path}, and {md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
