"""Annotate Dev (58q) or Held-out (24q) evaluation JSON with BinaryRubricJudge and symmetric comparison."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from typing import Any

from riskagent_agenticrag.evaluation.binary_judge import BinaryRubricJudge
from riskagent_agenticrag.evaluation.report_generator import generate_markdown_report


def _infer_split(report: dict[str, Any], explicit_split: str = "auto") -> str:
    sp = str(explicit_split or "auto").strip().lower()
    if sp in {"dev", "heldout"}:
        return sp
    for candidate in (report.get("split"), (report.get("inputs") or {}).get("split")):
        c = str(candidate or "").strip().lower()
        if c in {"dev", "heldout"}:
            return c
    samples = report.get("samples") or []
    if any(str(s.get("id") or "").startswith("h") for s in samples):
        return "heldout"
    return "dev"


def compute_gate_vs_judge_agreement(samples: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute Gate-vs-BinaryRubricJudge confusion counts, raw agreement, and Cohen's kappa."""
    both_pass = 0
    gate_block_judge_pass = 0
    both_fail = 0
    gate_pass_judge_fail = 0

    for s in samples:
        gate_ok = bool(s.get("gate_passed"))
        judge_ok = bool((s.get("binary_rubric_judge") or {}).get("overall_pass"))
        if gate_ok and judge_ok:
            both_pass += 1
        elif not gate_ok and judge_ok:
            gate_block_judge_pass += 1
        elif not gate_ok and not judge_ok:
            both_fail += 1
        else:
            gate_pass_judge_fail += 1

    total = len(samples)
    if total == 0:
        return {
            "total": 0,
            "both_pass": 0,
            "gate_block_judge_pass": 0,
            "both_fail": 0,
            "gate_pass_judge_fail": 0,
            "raw_agreement": 0.0,
            "cohen_kappa": 0.0,
        }

    p_o = (both_pass + both_fail) / float(total)
    p_gate_yes = (both_pass + gate_pass_judge_fail) / float(total)
    p_judge_yes = (both_pass + gate_block_judge_pass) / float(total)
    p_gate_no = 1.0 - p_gate_yes
    p_judge_no = 1.0 - p_judge_yes
    p_e = (p_gate_yes * p_judge_yes) + (p_gate_no * p_judge_no)
    kappa = (p_o - p_e) / (1.0 - p_e) if (1.0 - p_e) > 1e-12 else 1.0

    return {
        "total": total,
        "both_pass": both_pass,
        "gate_block_judge_pass": gate_block_judge_pass,
        "both_fail": both_fail,
        "gate_pass_judge_fail": gate_pass_judge_fail,
        "raw_agreement": round(p_o, 4),
        "cohen_kappa": round(kappa, 4),
    }


def score_with_binary_judge(
    report: dict[str, Any],
    *,
    workers: int = 5,
    skip_judge: bool = False,
) -> dict[str, Any]:
    """Run BinaryRubricJudge over all samples (unless skip_judge=True) and summarize metrics."""
    samples = list(report.get("samples") or [])
    if not skip_judge:
        judge = BinaryRubricJudge()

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
    parse_ok_count = sum(1 for s in samples if (s.get("binary_rubric_judge") or {}).get("parse_ok", True))

    gate_vs_judge = compute_gate_vs_judge_agreement(samples)

    metrics = report.setdefault("metrics", {})
    metrics["binary_judge_pass_rate"] = round(pass_total / float(n_total), 4)
    metrics["gate_vs_binary_judge_agreement"] = gate_vs_judge["raw_agreement"]
    metrics["gate_vs_binary_judge_kappa"] = gate_vs_judge["cohen_kappa"]
    if in_scope and refusals:
        metrics["in_scope_binary_judge_pass_rate"] = round(in_scope_pass / float(len(in_scope)), 4)
        metrics["refusal_binary_judge_pass_rate"] = round(refusal_judge_pass / float(len(refusals)), 4)

    summary: dict[str, Any] = {
        "total": len(samples),
        "passed": pass_total,
        "pass_rate": metrics["binary_judge_pass_rate"],
        "parse_ok": parse_ok_count,
        "gate_vs_judge": gate_vs_judge,
    }
    if refusals:
        summary.update(
            {
                "in_scope_total": len(in_scope),
                "in_scope_passed": in_scope_pass,
                "in_scope_pass_rate": metrics.get("in_scope_binary_judge_pass_rate"),
                "refusal_total": len(refusals),
                "refusal_passed": refusal_judge_pass,
                "refusal_pass_rate": metrics.get("refusal_binary_judge_pass_rate"),
            }
        )
    report["binary_rubric_judge_summary"] = summary
    return report


def build_dev_vs_heldout_comparison(
    dev_report: dict[str, Any],
    heldout_report: dict[str, Any],
) -> list[dict[str, Any]]:
    """Build symmetric Dev 58q vs Held-out 24q comparison rows."""
    dm = dev_report.get("metrics") or {}
    hm = heldout_report.get("metrics") or {}
    dev_samples = dev_report.get("samples") or []
    heldout_samples = heldout_report.get("samples") or []

    dev_gvj = compute_gate_vs_judge_agreement(dev_samples) if any(s.get("binary_rubric_judge") for s in dev_samples) else None
    heldout_gvj = (
        compute_gate_vs_judge_agreement(heldout_samples)
        if any(s.get("binary_rubric_judge") for s in heldout_samples)
        else None
    )

    rows: list[tuple[str, Any, Any]] = [
        ("Samples", len(dev_samples), len(heldout_samples)),
        ("Gate Pass Rate", dm.get("gate_pass_rate"), hm.get("gate_pass_rate")),
        ("BinaryRubricJudge Pass Rate", dm.get("binary_judge_pass_rate"), hm.get("binary_judge_pass_rate")),
        (
            "Gate-vs-Judge Raw Agreement",
            dev_gvj["raw_agreement"] if dev_gvj else dm.get("gate_vs_binary_judge_agreement"),
            heldout_gvj["raw_agreement"] if heldout_gvj else hm.get("gate_vs_binary_judge_agreement"),
        ),
        ("Answer Present + Valid Citation", dm.get("answer_present_with_valid_citation_rate"), hm.get("answer_present_with_valid_citation_rate")),
        ("Citations Coverage", dm.get("citations_coverage"), hm.get("citations_coverage")),
        ("Faithfulness (Sentence Support)", dm.get("faithfulness"), hm.get("faithfulness")),
        ("Answer Relevancy", dm.get("answer_relevancy"), hm.get("answer_relevancy")),
        ("Numeric Consistency", dm.get("numeric_consistency_score"), hm.get("numeric_consistency_score")),
        ("Glossary Consistency", dm.get("glossary_consistency_score"), hm.get("glossary_consistency_score")),
        ("Retrieval Recall@1 (All / In-Scope)", dm.get("retrieval_recall_at_1"), hm.get("in_scope_retrieval_recall_at_1", hm.get("retrieval_recall_at_1"))),
        ("Retrieval Recall@3 (All / In-Scope)", dm.get("retrieval_recall_at_3"), hm.get("in_scope_retrieval_recall_at_3", hm.get("retrieval_recall_at_3"))),
        ("Retrieval Recall@5 (All / In-Scope)", dm.get("retrieval_recall_at_5"), hm.get("in_scope_retrieval_recall_at_5", hm.get("retrieval_recall_at_5"))),
        ("Retrieval MRR (All / In-Scope)", dm.get("retrieval_mrr"), hm.get("in_scope_retrieval_mrr", hm.get("retrieval_mrr"))),
        ("Latency p50 (ms)", dm.get("latency_p50_ms"), hm.get("latency_p50_ms")),
        ("Latency p95 (ms)", dm.get("latency_p95_ms"), hm.get("latency_p95_ms")),
        ("Avg Total Tokens / Query", dm.get("cost_total_tokens"), hm.get("cost_total_tokens")),
        ("True Refusal Rate (Held-out 4q)", None, hm.get("true_refusal_rate")),
    ]
    return [{"metric": name, "dev_58q": dv, "heldout_24q": hv} for name, dv, hv in rows]


def annotate_report(
    *,
    target_report: dict[str, Any] | None = None,
    heldout_report: dict[str, Any] | None = None,
    peer_report: dict[str, Any] | None = None,
    dev_report: dict[str, Any] | None = None,
    target_split: str = "auto",
    workers: int = 5,
    skip_judge: bool = False,
) -> dict[str, Any]:
    """Annotate either Dev or Held-out report with BinaryRubricJudge and symmetric comparison."""
    target = target_report if target_report is not None else heldout_report
    if target is None:
        raise ValueError("target_report (or heldout_report) is required")

    resolved_split = _infer_split(target, target_split)
    score_with_binary_judge(target, workers=workers, skip_judge=skip_judge)

    peer = peer_report if peer_report is not None else dev_report
    if peer is not None:
        if resolved_split == "dev":
            target["dev_vs_heldout_comparison"] = build_dev_vs_heldout_comparison(target, peer)
        else:
            target["dev_vs_heldout_comparison"] = build_dev_vs_heldout_comparison(peer, target)
    return target


def format_comparison_md(report: dict[str, Any], *, target_split: str = "auto") -> str:
    resolved_split = _infer_split(report, target_split)
    split_label = "Held-out 24q" if resolved_split == "heldout" else "Dev 58q"

    lines: list[str] = []
    bj = report.get("binary_rubric_judge_summary") or {}
    if bj:
        lines.extend([
            f"## BinaryRubricJudge Summary ({split_label})",
            "",
            f"- Overall Semantic Pass: **{bj.get('passed')}/{bj.get('total')}** (`{bj.get('pass_rate', 0.0):.4f}`)",
        ])
        if bj.get("refusal_total"):
            lines.extend([
                f"- In-Scope ({bj.get('in_scope_total')}q): **{bj.get('in_scope_passed')}/{bj.get('in_scope_total')}** (`{bj.get('in_scope_pass_rate')}`)",
                f"- Out-of-Scope Refusal ({bj.get('refusal_total')}q): **{bj.get('refusal_passed')}/{bj.get('refusal_total')}** (`{bj.get('refusal_pass_rate')}`)",
            ])
        gvj = bj.get("gate_vs_judge") or {}
        if gvj:
            lines.extend([
                (
                    f"- Gate-vs-Judge Agreement: **{gvj.get('raw_agreement', 0.0):.4f}** "
                    f"(`{gvj.get('both_pass', 0) + gvj.get('both_fail', 0)}/{gvj.get('total', 0)}`, "
                    f"`Cohen kappa = {gvj.get('cohen_kappa', 0.0):.4f}`)"
                ),
                (
                    f"  - Confusion (Gate vs Judge): `both_pass={gvj.get('both_pass', 0)}`, "
                    f"`gate_block_judge_pass={gvj.get('gate_block_judge_pass', 0)}`, "
                    f"`gate_pass_judge_fail={gvj.get('gate_pass_judge_fail', 0)}`, "
                    f"`both_fail={gvj.get('both_fail', 0)}`"
                ),
            ])
        lines.append("")

    comp = report.get("dev_vs_heldout_comparison") or []
    if comp:
        lines.extend([
            "## Dev 58q vs Held-out 24q Comparison",
            "",
            "| Metric | Dev (58q) | Held-out (24q) | Delta (Held-out - Dev) |",
            "|---|---:|---:|---:|",
        ])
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
        lines.append("")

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
    parser = argparse.ArgumentParser(description="Score an evaluation report with BinaryRubricJudge and symmetric Dev/Held-out comparison.")
    parser.add_argument("--target-json", "--heldout-json", dest="target_json", required=True, help="Target evaluation JSON to annotate.")
    parser.add_argument("--peer-json", "--dev-json", dest="peer_json", default="", help="Optional peer report JSON for Dev 58q vs Held-out 24q comparison.")
    parser.add_argument("--split", default="auto", choices=["auto", "dev", "heldout"], help="Target split (auto-detected if omitted).")
    parser.add_argument("--title", default="", help="Optional Markdown report title.")
    parser.add_argument("--out-json", required=True)
    parser.add_argument("--out-md", required=True)
    parser.add_argument("--workers", type=int, default=5)
    parser.add_argument("--skip-judge", action="store_true", help="Reuse existing binary_rubric_judge sample annotations without calling LLM.")
    args = parser.parse_args()

    target = json.loads(Path(args.target_json).read_text(encoding="utf-8"))
    peer = json.loads(Path(args.peer_json).read_text(encoding="utf-8")) if args.peer_json and Path(args.peer_json).exists() else None
    resolved_split = _infer_split(target, args.split)
    annotated = annotate_report(
        target_report=target,
        peer_report=peer,
        target_split=resolved_split,
        workers=args.workers,
        skip_judge=bool(args.skip_judge),
    )

    out_json = Path(args.out_json)
    out_md = Path(args.out_md)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(annotated, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    title = args.title.strip() or (
        "RAG Evaluation Report - 2026-12-17 Bailian flash1214 Held-out 24q"
        if resolved_split == "heldout"
        else "RAG Evaluation Report - 2026-12-18 Bailian flash1214 Dev 58q"
    )
    tmp_md = out_md.with_suffix(".base.md")
    generate_markdown_report(
        report_data=annotated,
        output_path=tmp_md,
        title=title,
        include_raw_scores=False,
    )
    base_md = tmp_md.read_text(encoding="utf-8")
    tmp_md.unlink(missing_ok=True)

    comp_md = format_comparison_md(annotated, target_split=resolved_split)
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
