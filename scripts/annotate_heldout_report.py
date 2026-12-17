"""Annotate a Held-out 24q evaluation JSON with BinaryRubricJudge and Dev 58q comparison."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from typing import Any

from riskagent_agenticrag.evaluation.binary_judge import BinaryRubricJudge
from riskagent_agenticrag.evaluation.report_generator import generate_markdown_report


def annotate_report(
    *,
    heldout_report: dict[str, Any],
    dev_report: dict[str, Any] | None = None,
    workers: int = 5,
) -> dict[str, Any]:
    judge = BinaryRubricJudge()
    samples = list(heldout_report.get("samples") or [])

    def _judge_sample(idx_s: tuple[int, dict[str, Any]]) -> tuple[int, dict[str, Any]]:
        idx, s = idx_s
        res = judge.evaluate(
            question=str(s.get("question") or ""),
            answer=str(s.get("answer") or ""),
            contexts=list(s.get("contexts") or []),
            citations=list(s.get("citations") or []),
        )
        return idx, res.to_dict()

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        judged = sorted(pool.map(_judge_sample, enumerate(samples)), key=lambda x: x[0])

    for idx, jdict in judged:
        samples[idx]["binary_rubric_judge"] = jdict

    n_total = max(1, len(samples))
    pass_total = sum(1 for s in samples if (s.get("binary_rubric_judge") or {}).get("overall_pass"))
    in_scope = [s for s in samples if "refusal" not in [str(t).lower() for t in (s.get("tags") or [])]]
    refusals = [s for s in samples if "refusal" in [str(t).lower() for t in (s.get("tags") or [])]]

    in_scope_pass = sum(1 for s in in_scope if (s.get("binary_rubric_judge") or {}).get("overall_pass"))
    refusal_judge_pass = sum(1 for s in refusals if (s.get("binary_rubric_judge") or {}).get("overall_pass"))

    metrics = heldout_report.setdefault("metrics", {})
    metrics["binary_judge_pass_rate"] = round(pass_total / float(n_total), 4)
    if in_scope:
        metrics["in_scope_binary_judge_pass_rate"] = round(in_scope_pass / float(len(in_scope)), 4)
    if refusals:
        metrics["refusal_binary_judge_pass_rate"] = round(refusal_judge_pass / float(len(refusals)), 4)

    heldout_report["binary_rubric_judge_summary"] = {
        "total": len(samples),
        "passed": pass_total,
        "pass_rate": metrics["binary_judge_pass_rate"],
        "in_scope_total": len(in_scope),
        "in_scope_passed": in_scope_pass,
        "in_scope_pass_rate": metrics.get("in_scope_binary_judge_pass_rate"),
        "refusal_total": len(refusals),
        "refusal_passed": refusal_judge_pass,
        "refusal_pass_rate": metrics.get("refusal_binary_judge_pass_rate"),
    }

    if dev_report is not None:
        dm = dev_report.get("metrics") or {}
        hm = heldout_report.get("metrics") or {}
        rows = [
            ("Samples", len(dev_report.get("samples") or []), len(samples)),
            ("Gate Pass Rate", dm.get("gate_pass_rate"), hm.get("gate_pass_rate")),
            ("Answer Present + Valid Citation", dm.get("answer_present_with_valid_citation_rate"), hm.get("answer_present_with_valid_citation_rate")),
            ("Citations Coverage", dm.get("citations_coverage"), hm.get("citations_coverage")),
            ("Faithfulness (Sentence Support)", dm.get("faithfulness"), hm.get("faithfulness")),
            ("Answer Relevancy", dm.get("answer_relevancy"), hm.get("answer_relevancy")),
            ("Numeric Consistency", dm.get("numeric_consistency_score"), hm.get("numeric_consistency_score")),
            ("Retrieval Recall@1 (All / In-Scope)", dm.get("retrieval_recall_at_1"), hm.get("in_scope_retrieval_recall_at_1", hm.get("retrieval_recall_at_1"))),
            ("Retrieval Recall@3 (All / In-Scope)", dm.get("retrieval_recall_at_3"), hm.get("in_scope_retrieval_recall_at_3", hm.get("retrieval_recall_at_3"))),
            ("Retrieval Recall@5 (All / In-Scope)", dm.get("retrieval_recall_at_5"), hm.get("in_scope_retrieval_recall_at_5", hm.get("retrieval_recall_at_5"))),
            ("Retrieval MRR (All / In-Scope)", dm.get("retrieval_mrr"), hm.get("in_scope_retrieval_mrr", hm.get("retrieval_mrr"))),
            ("Latency p50 (ms)", dm.get("latency_p50_ms"), hm.get("latency_p50_ms")),
            ("Latency p95 (ms)", dm.get("latency_p95_ms"), hm.get("latency_p95_ms")),
            ("Avg Total Tokens / Query", dm.get("cost_total_tokens"), hm.get("cost_total_tokens")),
            ("True Refusal Rate (Held-out 4q)", None, hm.get("true_refusal_rate")),
            ("BinaryRubricJudge Pass Rate", None, hm.get("binary_judge_pass_rate")),
        ]
        heldout_report["dev_vs_heldout_comparison"] = [
            {"metric": name, "dev_58q": dv, "heldout_24q": hv}
            for name, dv, hv in rows
        ]
    return heldout_report


def format_comparison_md(report: dict[str, Any]) -> str:
    lines = ["## Dev 58q vs Held-out 24q Comparison", ""]
    comp = report.get("dev_vs_heldout_comparison") or []
    lines.append("| Metric | Dev (58q) | Held-out (24q) | Delta |")
    lines.append("|---|---:|---:|---:|")
    for row in comp:
        name = row["metric"]
        dv = row["dev_58q"]
        hv = row["heldout_24q"]
        def _fmt(v: Any) -> str:
            if v is None:
                return "-"
            if isinstance(v, int):
                return str(v)
            return f"{float(v):.4f}" if abs(float(v)) <= 2.0 else f"{float(v):.1f}"
        if isinstance(dv, (int, float)) and isinstance(hv, (int, float)) and not isinstance(dv, bool):
            diff = float(hv) - float(dv)
            dstr = f"{diff:+.4f}" if abs(float(hv)) <= 2.0 and abs(float(dv)) <= 2.0 else f"{diff:+.1f}"
        else:
            dstr = "-"
        lines.append(f"| {name} | {_fmt(dv)} | {_fmt(hv)} | {dstr} |")

    bj = report.get("binary_rubric_judge_summary") or {}
    lines.extend([
        "",
        "## BinaryRubricJudge Summary (Held-out 24q)",
        "",
        f"- Overall Pass: **{bj.get('passed')}/{bj.get('total')}** (`{bj.get('pass_rate', 0.0):.4f}`)",
        f"- In-Scope (20q): **{bj.get('in_scope_passed')}/{bj.get('in_scope_total')}** (`{bj.get('in_scope_pass_rate')}`)",
        f"- Out-of-Scope Refusal (4q): **{bj.get('refusal_passed')}/{bj.get('refusal_total')}** (`{bj.get('refusal_pass_rate')}`)",
        "",
    ])
    rm = report.get("refusal_metrics") or {}
    if rm:
        lines.extend([
            "## Refusal Quality (4 Out-of-Scope Questions)",
            "",
            f"- True Refusal Rate (`refusal`-tagged): `{rm.get('true_refusal_rate', 0.0):.4f}` ({rm.get('true_refusals')}/{rm.get('negative_total')})",
            f"- False Refusal Rate (in-scope): `{rm.get('false_refusal_rate', 0.0):.4f}` ({rm.get('false_refusals')}/{rm.get('positive_total')})",
            "",
        ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--heldout-json", required=True)
    parser.add_argument("--dev-json", default="docs/evaluations/2026-12-16_bailian_flash1214_58q_full_report.json")
    parser.add_argument("--out-json", required=True)
    parser.add_argument("--out-md", required=True)
    parser.add_argument("--workers", type=int, default=5)
    args = parser.parse_args()

    heldout = json.loads(Path(args.heldout_json).read_text(encoding="utf-8"))
    dev = json.loads(Path(args.dev_json).read_text(encoding="utf-8")) if Path(args.dev_json).exists() else None
    annotated = annotate_report(heldout_report=heldout, dev_report=dev, workers=args.workers)

    out_json = Path(args.out_json)
    out_md = Path(args.out_md)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(annotated, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    tmp_md = out_md.with_suffix(".base.md")
    generate_markdown_report(
        report_data=annotated,
        output_path=tmp_md,
        title="RAG Evaluation Report - 2026-12-17 Bailian flash1214 Held-out 24q",
        include_raw_scores=False,
    )
    base_md = tmp_md.read_text(encoding="utf-8")
    tmp_md.unlink(missing_ok=True)

    comp_md = format_comparison_md(annotated)
    # Insert comparison right after Executive Summary section
    marker = "## Answer Evaluation"
    if marker in base_md:
        full_md = base_md.replace(marker, comp_md + "\n" + marker, 1)
    else:
        full_md = base_md + "\n" + comp_md
    out_md.write_text(full_md, encoding="utf-8")
    print(f"Wrote {out_json} and {out_md}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
