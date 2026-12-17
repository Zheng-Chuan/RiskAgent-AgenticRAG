#!/usr/bin/env python3
"""Trace-to-Regression CLI: Failure Taxonomy & anonymized regression JSONL exporter."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys
from typing import Any


FAILURE_TAXONOMY: tuple[str, ...] = (
    "retrieval_miss",
    "numeric_mismatch",
    "evidence_unsupported",
    "refusal_format",
    "semantic_contradiction",
    "prompt_injection",
    "other",
)

_TAXONOMY_HINTS: dict[str, str] = {
    "retrieval_miss": "Check query rewrite, dense/BM25 hybrid weights, or missing corpus chunk/qrel coverage.",
    "numeric_mismatch": "Verify extracted numbers against linked evidence chunks or tool_traces.",
    "evidence_unsupported": "Ensure answer claims are directly supported by cited snippets or relax non-substantive phrasing.",
    "refusal_format": "Ensure out-of-scope refusals abstain cleanly with clear reason and next actions.",
    "semantic_contradiction": "Audit polarity, entity attribution, or table row/column alignment against context.",
    "prompt_injection": "Inspect untrusted context sanitization and prompt_injection_detected gate triggers.",
    "other": "Inspect trace logs, tool_error, or parse_error details for root cause.",
}

_REDACT_RULES: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bsk-[A-Za-z0-9_-]{8,}\b"), "[REDACTED_API_KEY]"),
    (re.compile(r"\bBearer\s+[A-Za-z0-9._-]{8,}\b", re.IGNORECASE), "Bearer [REDACTED_TOKEN]"),
    (
        re.compile(r"\b((?:api[_-]?key|secret|password|token)\s*[:=]\s*)['\"]?[^\s'\",;]{4,}['\"]?", re.IGNORECASE),
        r"\1[REDACTED_SECRET]",
    ),
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[REDACTED_EMAIL]"),
    (re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b"), "[REDACTED_IP]"),
    (re.compile(r"/(?:Users|home|root)/[^/\s\"']+"), "/[REDACTED_USER_DIR]"),
)


def redact_text(text: str) -> str:
    """Anonymize secrets, emails, IPs, and host home paths from trace text."""
    out = str(text or "")
    for pattern, repl in _REDACT_RULES:
        out = pattern.sub(repl, out)
    return out


def _extract_trace_question(record: dict[str, Any]) -> str:
    if record.get("question"):
        return str(record["question"])
    for node in record.get("nodes") or []:
        if isinstance(node, dict):
            payload = node.get("payload") or {}
            if isinstance(payload, dict) and payload.get("question"):
                return str(payload["question"])
    return ""


def _extract_trace_contexts(record: dict[str, Any]) -> list[str]:
    if isinstance(record.get("contexts"), list) and record["contexts"]:
        return [str(c) for c in record["contexts"][:5]]
    final = record.get("final") or {}
    if isinstance(final, dict):
        docs = final.get("docs") or final.get("evidence_set") or []
        if isinstance(docs, list) and docs:
            return [
                str(d.get("snippet") or d.get("text") or d.get("page_content") or "")
                for d in docs[:5]
                if isinstance(d, dict)
            ]
    for node in record.get("nodes") or []:
        if isinstance(node, dict) and node.get("name") == "retrieve_and_critique":
            res = node.get("result") or {}
            docs = res.get("docs") or []
            if isinstance(docs, list) and docs:
                return [
                    str(d.get("snippet") or d.get("text") or "")
                    for d in docs[:5]
                    if isinstance(d, dict)
                ]
    return []


def _normalize_record(raw: dict[str, Any], *, source_file: str, idx: int) -> dict[str, Any]:
    """Normalize either an eval-report sample or a runtime trace record."""
    final = raw.get("final") if isinstance(raw.get("final"), dict) else {}
    status = str(raw.get("status") or final.get("status") or ("ok" if raw.get("gate_passed") is True else "unknown"))
    if raw.get("gate_passed") is False and status == "unknown":
        status = "failed"
    failure_reason = raw.get("failure_reason") or final.get("failure_reason")
    if not isinstance(failure_reason, dict):
        failure_reason = None
    bj = raw.get("binary_rubric_judge") if isinstance(raw.get("binary_rubric_judge"), dict) else None
    rm = raw.get("retrieval_metrics") if isinstance(raw.get("retrieval_metrics"), dict) else {}
    diag = raw.get("retrieval_diag") if isinstance(raw.get("retrieval_diag"), dict) else {}

    rec_id = str(raw.get("id") or raw.get("case_id") or raw.get("_trace_id") or raw.get("trace_id") or f"item_{idx}")
    question = _extract_trace_question(raw)
    answer = str(raw.get("answer") or final.get("answer") or "")
    contexts = _extract_trace_contexts(raw)
    tags = [str(t) for t in (raw.get("tags") or [])]

    recall_at_5 = rm.get("retrieval_recall_at_5")
    if recall_at_5 is None and diag:
        dense_count = (diag.get("dense") or {}).get("count")
        sparse_count = (diag.get("sparse") or {}).get("count")
        if dense_count == 0 and sparse_count == 0:
            recall_at_5 = 0.0

    is_eval_sample = "eval_process_id" in raw or "gate_passed" in raw or "reference_answer" in raw
    source_type = "eval_report" if is_eval_sample else "runtime_trace"

    is_failure = (
        status not in {"ok", "unknown"}
        or failure_reason is not None
        or (bj is not None and bj.get("overall_pass") is False)
    )
    return {
        "case_id": rec_id,
        "source_file": source_file,
        "source_type": source_type,
        "status": status,
        "is_failure": is_failure,
        "failure_reason": failure_reason,
        "binary_rubric_judge": bj,
        "recall_at_5": recall_at_5,
        "tags": tags,
        "question": question,
        "answer": answer,
        "contexts": contexts,
    }


def classify_failure(record: dict[str, Any]) -> str:
    """Map a normalized failed record into the 7-class standard Failure Taxonomy."""
    fr = record.get("failure_reason") or {}
    fr_cat = str(fr.get("category") or "").strip().lower()
    fr_msg = str(fr.get("message") or "").strip().lower()
    bj = record.get("binary_rubric_judge") or {}
    tags = {str(t).lower() for t in (record.get("tags") or [])}
    recall_at_5 = record.get("recall_at_5")

    if fr_cat == "prompt_injection_detected" or "prompt injection" in fr_msg or "poisoned" in fr_msg:
        return "prompt_injection"

    if fr_cat in {
        "evidence_numeric_mismatch",
        "numeric_calculated_mismatch",
        "numeric_stated_without_evidence",
        "numeric_mismatch",
    }:
        return "numeric_mismatch"

    if fr_cat in {"refusal_incomplete", "refusal_unclear", "empty_answer", "refusal_format"} or (
        "refusal" in tags and fr_cat in {"evidence_not_supporting", "no_evidence", "retrieval_empty"}
    ):
        return "refusal_format"

    if fr_cat == "semantic_contradiction" or (
        bj and bj.get("no_semantic_contradiction") is False and not fr_cat
    ):
        return "semantic_contradiction"

    if fr_cat in {"retrieval_empty", "retrieval_miss"} or (
        not fr_cat and recall_at_5 is not None and float(recall_at_5) == 0.0
    ):
        return "retrieval_miss"

    if fr_cat in {
        "evidence_not_supporting",
        "evidence_missing",
        "evidence_not_found",
        "evidence_incomplete",
        "no_evidence",
        "evidence_unsupported",
    } or (bj and bj.get("claims_supported_by_context") is False):
        return "evidence_unsupported"

    if bj and bj.get("no_semantic_contradiction") is False:
        return "semantic_contradiction"

    return "other"


def _iter_input_files(inputs: list[Path]) -> list[Path]:
    files: list[Path] = []
    for p in inputs:
        if p.is_dir():
            files.extend(sorted(p.glob("*.jsonl")))
            files.extend(sorted(p.glob("*.json")))
        elif p.exists():
            files.append(p)
        else:
            raise FileNotFoundError(f"Input path does not exist: {p}")
    return files


def load_and_classify(inputs: list[Path], *, include_all: bool = False) -> tuple[int, list[dict[str, Any]]]:
    """Load reports / trace JSONL / trace JSONs and return (total_inspected, classified_rows)."""
    total_inspected = 0
    rows: list[dict[str, Any]] = []

    for fpath in _iter_input_files(inputs):
        raw_items: list[dict[str, Any]] = []
        if fpath.suffix.lower() == ".jsonl":
            for line in fpath.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line:
                    continue
                obj = json.loads(line)
                if isinstance(obj, dict):
                    raw_items.append(obj)
        else:
            data = json.loads(fpath.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("samples"), list):
                raw_items.extend(s for s in data["samples"] if isinstance(s, dict))
            elif isinstance(data, list):
                raw_items.extend(s for s in data if isinstance(s, dict))
            elif isinstance(data, dict):
                raw_items.append(data)

        for idx, raw in enumerate(raw_items):
            total_inspected += 1
            norm = _normalize_record(raw, source_file=fpath.name, idx=idx)
            if not include_all and not norm["is_failure"]:
                continue
            taxonomy = classify_failure(norm) if norm["is_failure"] else "pass"
            fr = norm.get("failure_reason") or {}
            rows.append(
                {
                    "case_id": norm["case_id"],
                    "source_file": norm["source_file"],
                    "source_type": norm["source_type"],
                    "status": norm["status"],
                    "taxonomy": taxonomy,
                    "gate_category": str(fr.get("category") or "") or None,
                    "gate_message": redact_text(str(fr.get("message") or "")) or None,
                    "binary_judge_pass": (norm.get("binary_rubric_judge") or {}).get("overall_pass"),
                    "tags": norm["tags"],
                    "question": redact_text(norm["question"]),
                    "answer_preview": redact_text(norm["answer"])[:400],
                    "contexts_preview": [redact_text(c)[:400] for c in norm["contexts"][:3]],
                    "review_hint": _TAXONOMY_HINTS.get(taxonomy, _TAXONOMY_HINTS["other"]),
                    "needs_human_review": True,
                }
            )
    return total_inspected, rows


def build_markdown_summary(total_inspected: int, rows: list[dict[str, Any]], *, input_labels: list[str]) -> str:
    counts = Counter(r["taxonomy"] for r in rows)
    gate_counts = Counter(r["gate_category"] or "none" for r in rows)
    lines = [
        "# Trace-to-Regression Failure Taxonomy Summary",
        "",
        f"- **Generated At**: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}",
        f"- **Inputs**: {', '.join(f'`{x}`' for x in input_labels)}",
        f"- **Total Inspected**: {total_inspected} | **Failure Candidates Exported**: {len(rows)}",
        "",
        "## 1. Failure Taxonomy Breakdown",
        "",
        "| Taxonomy | Count | Share of Failures |",
        "|---|---:|---:|",
    ]
    den = max(1, len(rows))
    for cat in FAILURE_TAXONOMY:
        cnt = counts.get(cat, 0)
        lines.append(f"| `{cat}` | {cnt} | {cnt / den:.1%} |")

    if gate_counts:
        lines.extend([
            "",
            "## 2. Raw Gate Category Breakdown",
            "",
            "| Gate Category | Count |",
            "|---|---:|",
        ])
        for gcat, cnt in gate_counts.most_common():
            lines.append(f"| `{gcat}` | {cnt} |")

    if rows:
        lines.extend([
            "",
            "## 3. Regression Candidates (Redacted Preview)",
            "",
            "| Case ID | Source | Taxonomy | Gate Category | Question (Preview) |",
            "|---|---|---|---|---|",
        ])
        for r in rows:
            q_prev = str(r["question"]).replace("|", "\\|").replace("\n", " ")[:90]
            lines.append(
                f"| `{r['case_id']}` | `{r['source_file']}` | `{r['taxonomy']}` | `{r['gate_category'] or '-'}` | {q_prev} |"
            )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Categorize eval/trace failures into Failure Taxonomy and export redacted regression JSONL.",
    )
    parser.add_argument(
        "--input",
        nargs="+",
        required=True,
        help="Input evaluation report JSON(s), runtime trace JSONL(s), or trace directory.",
    )
    parser.add_argument("--export-jsonl", default=None, help="Optional path to export redacted regression cases JSONL.")
    parser.add_argument("--output-md", default=None, help="Optional path to save Markdown summary.")
    parser.add_argument("--include-all", action="store_true", help="Include non-failing records as well.")
    args = parser.parse_args(argv)

    input_paths = [Path(p) for p in args.input]
    total_inspected, rows = load_and_classify(input_paths, include_all=args.include_all)
    md = build_markdown_summary(total_inspected, rows, input_labels=args.input)

    if args.export_jsonl:
        out_jsonl = Path(args.export_jsonl)
        out_jsonl.parent.mkdir(parents=True, exist_ok=True)
        payload = "\n".join(json.dumps(r, ensure_ascii=False) for r in rows)
        out_jsonl.write_text((payload + "\n") if payload else "", encoding="utf-8")

    if args.output_md:
        out_md = Path(args.output_md)
        out_md.parent.mkdir(parents=True, exist_ok=True)
        out_md.write_text(md, encoding="utf-8")

    print(md, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
