"""15x3 pass^k stability evaluation comparing fixed_workflow vs agentic_rag."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import random
import statistics
import time
from typing import Any

from riskagent_agenticrag.agents.agentic_rag_runner import run_agentic_rag
from riskagent_agenticrag.config.settings import settings
from riskagent_agenticrag.evaluation.binary_judge import BinaryRubricJudge
from riskagent_agenticrag.llm.llm_cache import get_llm_cache
from riskagent_agenticrag.orchestration.langgraph_runner import run_langgraph_agentic_chat
from riskagent_agenticrag.rag.agentic_primitives import (
    build_claims_from_answer,
    build_evidence_set_from_docs,
)
from riskagent_agenticrag.rag.retriever_factory import build_retriever
from riskagent_agenticrag.rag.self_rag import should_require_numeric_backing
from riskagent_agenticrag.validators.gates import validate_response


def _load_qrels_map(path: Path) -> dict[str, set[str]]:
    if not path.exists():
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    out: dict[str, set[str]] = {}
    for entry in raw:
        qid = str(entry.get("id") or "").strip()
        if not qid:
            continue
        out[qid] = {
            str(r.get("chunk_id") or "").strip()
            for r in (entry.get("qrels") or [])
            if isinstance(r, dict) and r.get("chunk_id")
        }
    return out


def select_stratified_passk_questions(
    dev_questions: list[dict[str, Any]],
    heldout_questions: list[dict[str, Any]],
    *,
    dev_count: int = 9,
    heldout_count: int = 6,
    seed: int = 42,
) -> list[dict[str, Any]]:
    """Select stratified 15-question panel (9 dev + 6 held-out including 2 refusal)."""
    rng = random.Random(seed)

    # Dev stratification: table(2), numeric(2), compare(2), greek(2), definition/other(1)
    dev_buckets: dict[str, list[dict[str, Any]]] = {
        "table": [],
        "numeric": [],
        "compare": [],
        "greek": [],
        "other": [],
    }
    for q in dev_questions:
        tags = set(q.get("tags") or [])
        item = {**q, "split": "dev"}
        if "table" in tags:
            dev_buckets["table"].append(item)
        elif "compare" in tags:
            dev_buckets["compare"].append(item)
        elif "numeric" in tags:
            dev_buckets["numeric"].append(item)
        elif "greek" in tags:
            dev_buckets["greek"].append(item)
        else:
            dev_buckets["other"].append(item)
    for b in dev_buckets.values():
        rng.shuffle(b)

    dev_targets = [("table", 2), ("numeric", 2), ("compare", 2), ("greek", 2), ("other", 1)]
    selected_dev: list[dict[str, Any]] = []
    used_dev: set[str] = set()
    for name, quota in dev_targets:
        for item in dev_buckets[name]:
            if len([x for x in selected_dev if x.get("_bucket") == name]) >= quota:
                break
            if len(selected_dev) >= dev_count:
                break
            if item["id"] not in used_dev:
                selected_dev.append({**item, "_bucket": name})
                used_dev.add(item["id"])
    if len(selected_dev) < dev_count:
        rem = [{**q, "split": "dev"} for q in dev_questions if q["id"] not in used_dev]
        rng.shuffle(rem)
        selected_dev.extend(rem[: dev_count - len(selected_dev)])

    # Held-out stratification: refusal(2), table/numeric(2), definition/compare/multi_aspect(2)
    ho_buckets: dict[str, list[dict[str, Any]]] = {
        "refusal": [],
        "table_numeric": [],
        "conceptual": [],
    }
    for q in heldout_questions:
        tags = set(q.get("tags") or [])
        item = {**q, "split": "heldout"}
        if "refusal" in tags:
            ho_buckets["refusal"].append(item)
        elif "table" in tags or "numeric" in tags:
            ho_buckets["table_numeric"].append(item)
        else:
            ho_buckets["conceptual"].append(item)
    for b in ho_buckets.values():
        rng.shuffle(b)

    ho_targets = [("refusal", 2), ("table_numeric", 2), ("conceptual", 2)]
    selected_ho: list[dict[str, Any]] = []
    used_ho: set[str] = set()
    for name, quota in ho_targets:
        taken = 0
        for item in ho_buckets[name]:
            if taken >= quota or len(selected_ho) >= heldout_count:
                break
            if item["id"] not in used_ho:
                selected_ho.append({**item, "_bucket": name})
                used_ho.add(item["id"])
                taken += 1
    if len(selected_ho) < heldout_count:
        rem = [{**q, "split": "heldout"} for q in heldout_questions if q["id"] not in used_ho]
        rng.shuffle(rem)
        selected_ho.extend(rem[: heldout_count - len(selected_ho)])

    combined = sorted(selected_dev[:dev_count], key=lambda x: str(x["id"])) + sorted(
        selected_ho[:heldout_count], key=lambda x: str(x["id"])
    )
    for row in combined:
        row.pop("_bucket", None)
    return combined


def compute_passk_metrics(trials_by_question: list[list[int]], k: int = 3) -> dict[str, Any]:
    """Compute pass@1, pass@k, pass^2 (first_2 & unbiased), and pass^k."""
    if not trials_by_question:
        raise ValueError("trials_by_question must be non-empty")
    n = len(trials_by_question)
    for ts in trials_by_question:
        if len(ts) != k:
            raise ValueError(f"Expected {k} trials per question, got {len(ts)}")

    counts = [sum(1 for v in ts if int(v) == 1) for ts in trials_by_question]
    pass_at_1 = sum(c / k for c in counts) / n
    pass_at_k = sum(1 for c in counts if c >= 1) / n
    pass_pow_k = sum(1 for c in counts if c == k) / n

    out: dict[str, Any] = {
        "n_questions": n,
        "k": k,
        "total_trials": n * k,
        "total_trials_passed": sum(counts),
        "pass_at_1": round(pass_at_1, 4),
        f"pass_at_{k}": round(pass_at_k, 4),
        f"pass_pow_{k}": round(pass_pow_k, 4),
        "always_pass_count": sum(1 for c in counts if c == k),
        "flaky_count": sum(1 for c in counts if 0 < c < k),
        "always_fail_count": sum(1 for c in counts if c == 0),
    }
    if k >= 2:
        pass_pow_2_first2 = sum(1 for ts in trials_by_question if int(ts[0]) == 1 and int(ts[1]) == 1) / n
        denom = math.comb(k, 2)
        pass_pow_2_unbiased = sum(math.comb(c, 2) / denom for c in counts) / n
        out["pass_pow_2_first2"] = round(pass_pow_2_first2, 4)
        out["pass_pow_2_unbiased"] = round(pass_pow_2_unbiased, 4)
    return out


def _percentile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    idx = min(len(s) - 1, max(0, int(round((q / 100.0) * (len(s) - 1)))))
    return round(float(s[idx]), 2)


def _stability_stats(values: list[float], per_q_lists: list[list[float]]) -> dict[str, Any]:
    if not values:
        return {"mean": 0.0, "std": 0.0, "cv": 0.0, "min": 0.0, "p50": 0.0, "p95": 0.0, "max": 0.0, "within_q_cv_mean": 0.0}
    mean_v = statistics.mean(values)
    std_v = statistics.stdev(values) if len(values) > 1 else 0.0
    cv_v = (std_v / mean_v) if mean_v > 1e-9 else 0.0
    within_cvs: list[float] = []
    for sub in per_q_lists:
        if len(sub) > 1:
            m = statistics.mean(sub)
            s = statistics.stdev(sub)
            within_cvs.append((s / m) if m > 1e-9 else 0.0)
    return {
        "mean": round(mean_v, 2),
        "std": round(std_v, 2),
        "cv": round(cv_v, 4),
        "min": round(min(values), 2),
        "p50": _percentile(values, 50),
        "p95": _percentile(values, 95),
        "max": round(max(values), 2),
        "within_q_cv_mean": round(statistics.mean(within_cvs), 4) if within_cvs else 0.0,
    }


def _agreement(ref: list[int], pred: list[int]) -> dict[str, Any]:
    n = len(ref)
    if n == 0:
        return {"n": 0, "raw_agreement": 0.0, "cohen_kappa": 0.0}
    tp = sum(1 for r, p in zip(ref, pred) if r == 1 and p == 1)
    tn = sum(1 for r, p in zip(ref, pred) if r == 0 and p == 0)
    fp = sum(1 for r, p in zip(ref, pred) if r == 0 and p == 1)
    fn = sum(1 for r, p in zip(ref, pred) if r == 1 and p == 0)
    po = (tp + tn) / n
    pe = ((tp + fn) / n) * ((tp + fp) / n) + ((tn + fp) / n) * ((tn + fn) / n)
    kappa = 1.0 if abs(1.0 - pe) < 1e-12 and po == 1.0 else (0.0 if abs(1.0 - pe) < 1e-12 else (po - pe) / (1.0 - pe))
    return {"n": n, "tp": tp, "fp": fp, "tn": tn, "fn": fn, "raw_agreement": round(po, 4), "cohen_kappa": round(kappa, 4)}


def _run_with_retry(fn: Any, *, max_attempts: int = 3) -> Any:
    last_exc: Exception | None = None
    for attempt in range(max_attempts):
        try:
            return fn()
        except Exception as exc:
            last_exc = exc
            msg = str(exc).lower()
            transient = any(tok in msg for tok in ("429", "503", "502", "timeout", "rate limit", "temporarily"))
            if not transient or attempt + 1 >= max_attempts:
                raise
            time.sleep(3.0 * (attempt + 1))
    assert last_exc is not None
    raise last_exc


def _evaluate_one_trial(
    *,
    question_item: dict[str, Any],
    trial_idx: int,
    retriever: Any,
    judge: BinaryRubricJudge,
    gold_ids: set[str],
) -> dict[str, Any]:
    qid = str(question_item["id"])
    qtext = str(question_item["question"])

    # 1. Fixed LangGraph workflow
    t0 = time.perf_counter()
    lg = _run_with_retry(lambda: run_langgraph_agentic_chat(question=qtext, retriever=retriever, max_rounds=2))
    lg_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    lg_docs = list(lg.get("docs") or [])
    lg_top5 = [str((getattr(d, "metadata", {}) or {}).get("chunk_id", "")).strip() for d in lg_docs[:5]]
    lg_rec5 = 1.0 if (gold_ids and any(cid in gold_ids for cid in lg_top5)) else 0.0
    lg_ans = str(lg.get("answer") or "")
    lg_gate_pass = 1 if str(lg.get("status") or "failed") == "ok" else 0
    lg_fail_cat = (lg.get("failure_reason") or {}).get("category") if isinstance(lg.get("failure_reason"), dict) else None
    lg_tok = lg.get("total_token_usage") or {}
    lg_tokens = int(lg_tok.get("prompt_tokens", 0)) + int(lg_tok.get("completion_tokens", 0))
    lg_contexts = [
        str((getattr(d, "metadata", {}) or {}).get("expanded_text") or getattr(d, "page_content", "") or "")
        for d in lg_docs
    ]
    lg_citations = list(lg.get("citations") or [])
    lg_bj = judge.evaluate(question=qtext, answer=lg_ans, contexts=lg_contexts, citations=lg_citations)

    # 2. Agentic RAG loop (+ validate_response gate)
    t1 = time.perf_counter()
    ag = _run_with_retry(lambda: run_agentic_rag(question=qtext, retriever=retriever, max_tool_calls=5))
    ag_ms = round((time.perf_counter() - t1) * 1000.0, 2)
    ag_docs = list(ag.get("docs") or [])
    ag_top5 = [str((getattr(d, "metadata", {}) or {}).get("chunk_id", "")).strip() for d in ag_docs[:5]]
    ag_rec5 = 1.0 if (gold_ids and any(cid in gold_ids for cid in ag_top5)) else 0.0
    ag_ans = str(ag.get("answer") or "")
    ag_ev = build_evidence_set_from_docs(ag_docs, include_text=True)
    ag_claims = build_claims_from_answer(ag_ans, evidence_set=ag_ev)
    ag_gate_fail = validate_response(
        report=ag_ans,
        claims=ag_claims,
        evidence_set=ag_ev,
        tool_traces=list(ag.get("tool_traces") or []),
        docs=ag_docs,
        require_numeric_backing=should_require_numeric_backing(question=qtext),
    )
    ag_gate_pass = 1 if ag_gate_fail is None else 0
    ag_fail_cat = str(ag_gate_fail.get("category")) if isinstance(ag_gate_fail, dict) else None
    ag_tok = ag.get("total_token_usage") or {}
    ag_tokens = int(ag_tok.get("prompt_tokens", 0)) + int(ag_tok.get("completion_tokens", 0))
    ag_contexts = [
        str((getattr(d, "metadata", {}) or {}).get("expanded_text") or getattr(d, "page_content", "") or "")
        for d in ag_docs
    ]
    ag_citations = list(ag.get("citations") or [])
    ag_bj = judge.evaluate(question=qtext, answer=ag_ans, contexts=ag_contexts, citations=ag_citations)

    print(
        f"[trial={trial_idx}] {qid} ({question_item.get('split')}) "
        f"lg(gate={lg_gate_pass}, bj={int(lg_bj.overall_pass)}, {lg_ms}ms) | "
        f"ag(gate={ag_gate_pass}, bj={int(ag_bj.overall_pass)}, {ag_ms}ms)",
        flush=True,
    )

    return {
        "trial": trial_idx,
        "fixed_workflow": {
            "gate_pass": lg_gate_pass,
            "gate_failure_category": lg_fail_cat,
            "binary_judge_pass": 1 if lg_bj.overall_pass else 0,
            "binary_judge": lg_bj.to_dict(),
            "recall_at_5": lg_rec5,
            "tokens": lg_tokens,
            "latency_ms": lg_ms,
        },
        "agentic_rag": {
            "raw_status": str(ag.get("status") or "error"),
            "gate_pass": ag_gate_pass,
            "gate_failure_category": ag_fail_cat,
            "binary_judge_pass": 1 if ag_bj.overall_pass else 0,
            "binary_judge": ag_bj.to_dict(),
            "tool_calls": int((ag.get("debug") or {}).get("tool_calls", 0)),
            "recall_at_5": ag_rec5,
            "tokens": ag_tokens,
            "latency_ms": ag_ms,
        },
    }


def summarize_passk_results(per_question: list[dict[str, Any]], *, k: int) -> dict[str, Any]:
    """Aggregate pass@1, pass@k, pass^2, pass^k, stability, and judge agreement."""
    out: dict[str, Any] = {}
    for arm in ("fixed_workflow", "agentic_rag"):
        gate_trials = [[int(t[arm]["gate_pass"]) for t in q["trials"]] for q in per_question]
        bj_trials = [[int(t[arm]["binary_judge_pass"]) for t in q["trials"]] for q in per_question]

        lat_lists = [[float(t[arm]["latency_ms"]) for t in q["trials"]] for q in per_question]
        tok_lists = [[float(t[arm]["tokens"]) for t in q["trials"]] for q in per_question]
        all_lats = [x for sub in lat_lists for x in sub]
        all_toks = [x for sub in tok_lists for x in sub]

        flat_gate = [x for sub in gate_trials for x in sub]
        flat_bj = [x for sub in bj_trials for x in sub]

        fail_cats: dict[str, int] = {}
        for q in per_question:
            for t in q["trials"]:
                cat = t[arm].get("gate_failure_category")
                if cat:
                    fail_cats[str(cat)] = fail_cats.get(str(cat), 0) + 1

        out[arm] = {
            "deterministic_gate": compute_passk_metrics(gate_trials, k=k),
            "binary_rubric_judge": compute_passk_metrics(bj_trials, k=k),
            "latency_stability_ms": _stability_stats(all_lats, lat_lists),
            "token_stability": _stability_stats(all_toks, tok_lists),
            "gate_vs_binary_judge_agreement": _agreement(flat_gate, flat_bj),
            "gate_failure_breakdown": fail_cats,
        }
    return out


def format_markdown_report(report: dict[str, Any]) -> str:
    s = report["summary"]
    k = int(report["k"])
    n = int(report["n_questions"])
    lines = [
        f"# {n}×{k} `pass^k` 稳定性评测报告 ({report['generated_at'].split()[0]})",
        "",
        f"- **评测时间**：{report['generated_at']}",
        f"- **模型**：`{report['model']}` (`temperature={report['temperature']}`, `enable_thinking={report['enable_thinking']}`)",
        f"- **样本组成**：Dev `{report['split_counts']['dev']}` 题 + Held-out `{report['split_counts']['heldout']}` 题 = `{n}` 题 × `{k}` 独立试次 × `2` 链路（共 `{n * k * 2}` 次查询；每轮试次前清空 `LLMCache` 以保证独立采样）",
        "",
        "## 1. 稳定性指标对比（Deterministic Gate vs BinaryRubricJudge）",
        "",
        f"| 链路 | 评判口径 | `pass@1` | `pass@{k}` | `pass^2` (first 2) | `pass^2` (unbiased) | `pass^{k}` | 稳定全过 / 波动 / 全败 |",
        "|---|---|---:|---:|---:|---:|---:|:---:|",
    ]
    for arm, arm_label in (("fixed_workflow", "`fixed_workflow`"), ("agentic_rag", "`agentic_rag`")):
        for metric_key, metric_label in (
            ("deterministic_gate", "Deterministic Gate"),
            ("binary_rubric_judge", "BinaryRubricJudge"),
        ):
            m = s[arm][metric_key]
            lines.append(
                f"| {arm_label} | {metric_label} "
                f"| {m['pass_at_1']:.4f} "
                f"| {m[f'pass_at_{k}']:.4f} "
                f"| {m.get('pass_pow_2_first2', 0.0):.4f} "
                f"| {m.get('pass_pow_2_unbiased', 0.0):.4f} "
                f"| {m[f'pass_pow_{k}']:.4f} "
                f"| {m['always_pass_count']} / {m['flaky_count']} / {m['always_fail_count']} |"
            )

    lines.extend([
        "",
        "## 2. 延迟与 Token 稳定性（N×k 次运行）",
        "",
        "| 链路 | Mean Tokens | Token CV (Within-Q CV) | Latency p50 / p95 (ms) | Latency CV (Within-Q CV) | Gate vs Judge 一致率 (κ) |",
        "|---|---:|---:|---:|---:|---:|",
    ])
    for arm, arm_label in (("fixed_workflow", "`fixed_workflow`"), ("agentic_rag", "`agentic_rag`")):
        ts = s[arm]["token_stability"]
        ls = s[arm]["latency_stability_ms"]
        ag = s[arm]["gate_vs_binary_judge_agreement"]
        lines.append(
            f"| {arm_label} | {ts['mean']:.1f} | {ts['cv']:.4f} ({ts['within_q_cv_mean']:.4f}) "
            f"| {ls['p50']:.1f} / {ls['p95']:.1f} | {ls['cv']:.4f} ({ls['within_q_cv_mean']:.4f}) "
            f"| {ag['raw_agreement']:.4f} (κ={ag['cohen_kappa']:.4f}) |"
        )

    lines.extend([
        "",
        "## 3. 逐题 `k` 次试次明细",
        "",
        "| ID | Split | Tags | Fixed Gate (t1/t2/t3) | Fixed Judge (t1/t2/t3) | Agentic Gate (t1/t2/t3) | Agentic Judge (t1/t2/t3) |",
        "|---|---|---|---|---|---|---|",
    ])
    for q in report["per_question"]:
        fg = "/".join(str(t["fixed_workflow"]["gate_pass"]) for t in q["trials"])
        fb = "/".join(str(t["fixed_workflow"]["binary_judge_pass"]) for t in q["trials"])
        ag = "/".join(str(t["agentic_rag"]["gate_pass"]) for t in q["trials"])
        ab = "/".join(str(t["agentic_rag"]["binary_judge_pass"]) for t in q["trials"])
        tags_s = ",".join(q.get("tags") or [])
        lines.append(f"| `{q['id']}` | `{q['split']}` | `{tags_s}` | `{fg}` | `{fb}` | `{ag}` | `{ab}` |")

    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Run 15x3 pass^k stability evaluation")
    parser.add_argument("--persist-dir", default=str(settings.paths.milvus_lite_dir))
    parser.add_argument("--dev-questions", default="tests/data/questions.json")
    parser.add_argument("--dev-qrels", default="tests/data/qrels.json")
    parser.add_argument("--heldout-questions", default="tests/data/questions_heldout.json")
    parser.add_argument("--heldout-qrels", default="tests/data/qrels_heldout.json")
    parser.add_argument("--k", type=int, default=3)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--max-workers", type=int, default=2)
    parser.add_argument("--output-dir", default="docs/evaluations")
    parser.add_argument("--report-name", default="2026-12-18_bailian_flash1214_passk_15x3")
    args = parser.parse_args()

    dev_qs = json.loads(Path(args.dev_questions).read_text(encoding="utf-8"))
    ho_qs = json.loads(Path(args.heldout_questions).read_text(encoding="utf-8"))
    qrels_map = _load_qrels_map(Path(args.dev_qrels))
    qrels_map.update(_load_qrels_map(Path(args.heldout_qrels)))

    panel = select_stratified_passk_questions(dev_qs, ho_qs, dev_count=9, heldout_count=6, seed=args.seed)
    retriever = build_retriever(persist_dir=Path(args.persist_dir), final_k=4)
    judge = BinaryRubricJudge()

    trials_map: dict[str, list[dict[str, Any]]] = {str(q["id"]): [] for q in panel}
    k = max(1, int(args.k))
    workers = max(1, int(args.max_workers))

    for trial_idx in range(1, k + 1):
        # Clear deterministic LLM cache before each trial round so all k trials make independent API calls.
        get_llm_cache().clear()

        def _run_q(item: dict[str, Any]) -> tuple[str, dict[str, Any]]:
            qid = str(item["id"])
            res = _evaluate_one_trial(
                question_item=item,
                trial_idx=trial_idx,
                retriever=retriever,
                judge=judge,
                gold_ids=qrels_map.get(qid, set()),
            )
            return qid, res

        if workers == 1:
            for item in panel:
                qid, res = _run_q(item)
                trials_map[qid].append(res)
        else:
            with ThreadPoolExecutor(max_workers=workers) as pool:
                for qid, res in pool.map(_run_q, panel):
                    trials_map[qid].append(res)

    per_question = [
        {
            "id": str(q["id"]),
            "split": str(q["split"]),
            "tags": list(q.get("tags") or []),
            "question": str(q["question"]),
            "trials": sorted(trials_map[str(q["id"])], key=lambda x: int(x["trial"])),
        }
        for q in panel
    ]
    summary = summarize_passk_results(per_question, k=k)
    report = {
        "generated_at": datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M:%S %Z"),
        "model": str(settings.llm.model),
        "temperature": 0.0,
        "enable_thinking": False,
        "llm_cache_cleared_per_trial": True,
        "persist_dir": str(args.persist_dir),
        "n_questions": len(panel),
        "k": k,
        "seed": args.seed,
        "split_counts": {
            "dev": sum(1 for q in panel if q["split"] == "dev"),
            "heldout": sum(1 for q in panel if q["split"] == "heldout"),
        },
        "summary": summary,
        "per_question": per_question,
    }

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / f"{args.report_name}.json"
    md_path = out_dir / f"{args.report_name}.md"
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    md_path.write_text(format_markdown_report(report), encoding="utf-8")
    print(f"Wrote {json_path} and {md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
