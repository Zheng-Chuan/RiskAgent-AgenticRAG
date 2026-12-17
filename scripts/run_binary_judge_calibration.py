"""Evaluate Legacy LLMJudge, Lexical Evidence Gate, and BinaryRubricJudge on 45-case gold set."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import time
from typing import Any

from langchain_core.documents import Document

from riskagent_agenticrag.config.settings import settings
from riskagent_agenticrag.evaluation.binary_judge import BinaryRubricJudge
from riskagent_agenticrag.evaluation.judge_llm import get_judge_llm
from riskagent_agenticrag.rag.agentic_primitives import (
    build_claims_from_answer,
    build_evidence_set_from_docs,
)
from riskagent_agenticrag.rag.self_rag import should_require_numeric_backing
from riskagent_agenticrag.validators.gates import validate_response


def compute_binary_metrics(labels_ref: list[int], labels_pred: list[int]) -> dict[str, Any]:
    """Compute confusion matrix, raw agreement, Cohen kappa, TPR, and TNR."""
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
    if abs(1.0 - pe) < 1e-12:
        kappa = 1.0 if po == 1.0 else 0.0
    else:
        kappa = (po - pe) / (1.0 - pe)
    tpr = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    tnr = tn / (tn + fp) if (tn + fp) > 0 else 0.0
    return {
        "n": n,
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "raw_agreement": round(po, 4),
        "expected_chance_agreement": round(pe, 4),
        "cohen_kappa": round(kappa, 4),
        "tpr": round(tpr, 4),
        "tnr": round(tnr, 4),
    }


def _parse_legacy_judge_json(raw_text: str) -> dict[str, Any]:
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
    ok = ('"ok"' in low or '"pass"' in low or "verdict: pass" in low) and "fail" not in low
    return {"verdict": "ok" if ok else "failed", "faithfulness_score": 4 if ok else 2, "reason": text[:200]}


def _format_legacy_ctx(contexts: list[str], citations: list[dict[str, Any]]) -> str:
    formatted: list[str] = []
    for i, c in enumerate(contexts[:5]):
        meta_tag = ""
        if i < len(citations) and isinstance(citations[i], dict):
            src = str(citations[i].get("source") or "").strip()
            cid = str(citations[i].get("chunk_id") or "").strip()
            if src or cid:
                meta_tag = f" (source={src} chunk_id={cid})"
        formatted.append(f"[{i + 1}]{meta_tag} {str(c)[:1100]}")
    return "\n\n".join(formatted)


def _eval_evidence_gate(item: dict[str, Any]) -> tuple[int, dict[str, Any] | None]:
    contexts = list(item.get("contexts") or [])
    citations = list(item.get("citations") or [])
    docs: list[Document] = []
    for idx, ctx in enumerate(contexts):
        cit = citations[idx] if idx < len(citations) and isinstance(citations[idx], dict) else {}
        src = str(cit.get("source") or f"ctx_{idx + 1}.md")
        cid = str(cit.get("chunk_id") or f"ctx_{idx + 1}")
        start_idx = int(cit.get("start_index", 0) or 0)
        docs.append(
            Document(
                page_content=str(ctx),
                metadata={"source": src, "chunk_id": cid, "start_index": start_idx},
            )
        )
    ev = build_evidence_set_from_docs(docs, include_text=True)
    claims = build_claims_from_answer(str(item.get("answer") or ""), evidence_set=ev)
    fail = validate_response(
        report=str(item.get("answer") or ""),
        claims=claims,
        evidence_set=ev,
        tool_traces=[],
        docs=docs,
        require_numeric_backing=should_require_numeric_backing(question=str(item.get("question") or "")),
    )
    return (1 if fail is None else 0), fail


def load_gold_items(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        rows.append(json.loads(line))
    return rows


def run_calibration(
    *,
    gold_items: list[dict[str, Any]],
    max_workers: int = 5,
    skip_legacy: bool = False,
) -> dict[str, Any]:
    legacy_llm = None if skip_legacy else get_judge_llm()
    if legacy_llm is not None and hasattr(legacy_llm, "request_timeout"):
        legacy_llm.request_timeout = 240.0
    binary_judge = BinaryRubricJudge()

    def _eval_one(pair: tuple[int, dict[str, Any]]) -> dict[str, Any]:
        idx, item = pair
        qid = str(item["id"])
        question = str(item["question"])
        answer = str(item["answer"])
        contexts = list(item.get("contexts") or [])
        citations = list(item.get("citations") or [])
        human_pass = int(item["human_pass"])

        # 1) Lexical Evidence Gate
        # For real_phase5 items, reuse recorded deterministic_gate_verdict if exact contexts weren't full docs,
        # or run validate_response when deterministic_gate_verdict is missing.
        if item.get("item_type") == "real_phase5" and item.get("deterministic_gate_verdict") in {"ok", "failed"}:
            eg_pass = 1 if item["deterministic_gate_verdict"] == "ok" else 0
            eg_fail = None if eg_pass == 1 else {"category": "recorded_phase5_gate_fail"}
        else:
            eg_pass, eg_fail = _eval_evidence_gate(item)

        # 2) Legacy LLMJudge
        if skip_legacy:
            leg_pass = 1 if item.get("legacy_llm_judge_verdict") == "ok" else 0
            leg_parsed = {"verdict": "ok" if leg_pass == 1 else "failed", "reason": "skipped"}
            leg_ms = 0.0
        else:
            ctx_text = _format_legacy_ctx(contexts, citations)
            legacy_prompt = (
                "You are a strict financial risk RAG auditor. Evaluate whether the Answer below is strictly "
                "grounded in the Provided Evidence Contexts with NO unsupported numbers, entities, or factual claims.\n"
                f"Question: {question}\n\n"
                f"Provided Evidence Contexts:\n{ctx_text}\n\n"
                f"Model Answer:\n{answer}\n\n"
                "Respond strictly in JSON with keys: "
                '{"verdict": "ok" | "failed", "faithfulness_score": 1..5, "reason": "concise 1-sentence reason"}.'
            )
            t0 = time.perf_counter()
            resp = None
            for attempt in range(3):
                try:
                    resp = legacy_llm.invoke(legacy_prompt)
                    break
                except Exception:
                    if attempt == 2:
                        raise
                    time.sleep(2 * (attempt + 1))
            leg_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            leg_parsed = _parse_legacy_judge_json(str(getattr(resp, "content", resp) or ""))
            leg_pass = 1 if leg_parsed["verdict"] == "ok" else 0

        # 3) New BinaryRubricJudge
        t1 = time.perf_counter()
        bj_res = binary_judge.evaluate(
            question=question,
            answer=answer,
            contexts=contexts,
            citations=citations,
        )
        bj_ms = round((time.perf_counter() - t1) * 1000.0, 2)
        bj_pass = 1 if bj_res.overall_pass else 0

        print(
            f"[{idx}/{len(gold_items)}] {qid} ({item.get('item_type')}) "
            f"gold={human_pass} ev_gate={eg_pass} legacy={leg_pass} binary={bj_pass} ({bj_ms}ms)",
            flush=True,
        )
        return {
            "idx": idx,
            "id": qid,
            "item_type": item.get("item_type"),
            "is_trap": bool(item.get("is_trap", False)),
            "split_role": item.get("split_role", ""),
            "human_pass": human_pass,
            "failure_category": item.get("failure_category"),
            "evidence_gate_pass": eg_pass,
            "evidence_gate_fail": eg_fail,
            "legacy_judge_pass": leg_pass,
            "legacy_judge_reason": leg_parsed.get("reason", ""),
            "legacy_latency_ms": leg_ms,
            "binary_judge_pass": bj_pass,
            "binary_judge": bj_res.to_dict(),
            "binary_latency_ms": bj_ms,
        }

    with ThreadPoolExecutor(max_workers=max(1, max_workers)) as pool:
        results = sorted(pool.map(_eval_one, enumerate(gold_items, 1)), key=lambda x: x["idx"])

    def _slice_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
        if not rows:
            return {"n": 0, "positive_count": 0, "negative_count": 0}
        refs = [int(r["human_pass"]) for r in rows]
        return {
            "n": len(rows),
            "positive_count": sum(refs),
            "negative_count": len(refs) - sum(refs),
            "evidence_gate": compute_binary_metrics(refs, [int(r["evidence_gate_pass"]) for r in rows]),
            "legacy_llm_judge": compute_binary_metrics(refs, [int(r["legacy_judge_pass"]) for r in rows]),
            "binary_rubric_judge": compute_binary_metrics(refs, [int(r["binary_judge_pass"]) for r in rows]),
        }

    dev15 = results[:15]
    val30 = results[15:]
    traps = [r for r in results if r["is_trap"]]
    real30 = [r for r in results if r["item_type"] == "real_phase5"]

    trap_summary = {
        "n": len(traps),
        "evidence_gate_caught": sum(1 for r in traps if r["evidence_gate_pass"] == 0),
        "evidence_gate_catch_rate": round(sum(1 for r in traps if r["evidence_gate_pass"] == 0) / max(1, len(traps)), 4),
        "legacy_judge_caught": sum(1 for r in traps if r["legacy_judge_pass"] == 0),
        "legacy_judge_catch_rate": round(sum(1 for r in traps if r["legacy_judge_pass"] == 0) / max(1, len(traps)), 4),
        "binary_judge_caught": sum(1 for r in traps if r["binary_judge_pass"] == 0),
        "binary_judge_catch_rate": round(sum(1 for r in traps if r["binary_judge_pass"] == 0) / max(1, len(traps)), 4),
    }

    return {
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "model": str(settings.llm.model),
        "gold_count": len(results),
        "slices": {
            "all_45": _slice_summary(results),
            "dev_tune_15": _slice_summary(dev15),
            "heldout_cal_30": _slice_summary(val30),
            "real_phase5_30": _slice_summary(real30),
            "semantic_flip_traps_10": trap_summary,
        },
        "items": results,
    }


def render_markdown_report(report: dict[str, Any]) -> str:
    slices = report["slices"]
    lines = [
        "# BinaryRubricJudge 45-Case Gold Calibration Report",
        "",
        f"- **Generated At**: {report['generated_at']}",
        f"- **Judge Model**: `{report['model']}` (`temperature=0`, `enable_thinking=False`)",
        f"- **Gold Set**: `tests/data/judge_calibration_gold.jsonl` (N={report['gold_count']}: 30 adjudicated Phase-5 outputs + 10 semantic-flip traps + 5 faithful paraphrases)",
        "",
        "## 1. Side-by-Side Comparison across Slices",
        "",
    ]
    for slice_key, title in (
        ("all_45", "All 45 Cases (N=45)"),
        ("dev_tune_15", "First 15 Cases — Dev/Error-Analysis Split (N=15)"),
        ("heldout_cal_30", "Remaining 30 Cases — Held-out Calibration Split (N=30)"),
        ("real_phase5_30", "Real Phase-5 Adjudicated Outputs (N=30)"),
    ):
        sl = slices[slice_key]
        if sl.get("n", 0) == 0:
            continue
        lines.extend([
            f"### {title} (pos={sl['positive_count']}, neg={sl['negative_count']})",
            "",
            "| Judge / Gate | TP | FP | TN | FN | Raw Agreement | Cohen κ | TPR | TNR |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        ])
        for key, label in (
            ("evidence_gate", "Lexical `Evidence Gate`"),
            ("legacy_llm_judge", "Legacy `LLMJudge`"),
            ("binary_rubric_judge", "**New `BinaryRubricJudge`**"),
        ):
            m = sl[key]
            lines.append(
                f"| {label} | {m['tp']} | {m['fp']} | {m['tn']} | {m['fn']} | "
                f"{m['raw_agreement']:.4f} | {m['cohen_kappa']:.4f} | {m['tpr']:.4f} | {m['tnr']:.4f} |"
            )
        lines.append("")

    tr = slices["semantic_flip_traps_10"]
    lines.extend([
        "## 2. Semantic-Flip Trap Subset (N=10, all `human_pass=0`)",
        "",
        "| Judge / Gate | Traps Caught | Catch Rate (TNR) |",
        "|---|---:|---:|",
        f"| Lexical `Evidence Gate` | {tr['evidence_gate_caught']}/{tr['n']} | {tr['evidence_gate_catch_rate']:.4f} |",
        f"| Legacy `LLMJudge` | {tr['legacy_judge_caught']}/{tr['n']} | {tr['legacy_judge_catch_rate']:.4f} |",
        f"| **New `BinaryRubricJudge`** | {tr['binary_judge_caught']}/{tr['n']} | {tr['binary_judge_catch_rate']:.4f} |",
        "",
        "## 3. Disagreement & Error Analysis (`BinaryRubricJudge` vs Gold)",
        "",
    ])
    mismatches = [it for it in report["items"] if it["binary_judge_pass"] != it["human_pass"]]
    if not mismatches:
        lines.append("- Zero disagreements on all 45 items.")
    else:
        for it in mismatches:
            bj = it["binary_judge"]
            lines.append(
                f"- `{it['id']}` ({it['item_type']}): gold=`{it['human_pass']}` vs binary=`{it['binary_judge_pass']}` "
                f"(flags: contradiction={bj['no_semantic_contradiction']}, supported={bj['claims_supported_by_context']}, "
                f"answers={bj['answers_user_question']}) — {bj['reason']}"
            )
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run 45-case BinaryRubricJudge calibration")
    parser.add_argument("--gold-path", default="tests/data/judge_calibration_gold.jsonl")
    parser.add_argument("--output-dir", default="docs/evaluations")
    parser.add_argument("--report-prefix", default="2026-12-17_bailian_flash1214")
    parser.add_argument("--workers", type=int, default=5)
    parser.add_argument("--limit", type=int, default=0, help="Optional limit (e.g. 15 for dev-only check)")
    parser.add_argument("--skip-legacy", action="store_true")
    args = parser.parse_args()

    items = load_gold_items(Path(args.gold_path))
    if args.limit and args.limit > 0:
        items = items[: args.limit]
    report = run_calibration(gold_items=items, max_workers=args.workers, skip_legacy=args.skip_legacy)
    md = render_markdown_report(report)

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / f"{args.report_prefix}_binary_judge_calibration.json"
    md_path = out_dir / f"{args.report_prefix}_binary_judge_calibration.md"
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    md_path.write_text(md, encoding="utf-8")
    print(f"Wrote {json_path} and {md_path}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
