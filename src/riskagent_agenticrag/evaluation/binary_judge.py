"""Calibrated BinaryRubricJudge for semantic faithfulness & QA verification.

Reuses ``get_judge_llm()`` (temperature=0, enable_thinking=False for flash models)
and computes ``overall_pass`` deterministically in Python as the logical AND of
three orthogonal rubric booleans.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from typing import Any

from riskagent_agenticrag.evaluation.judge_llm import get_judge_llm


@dataclass(frozen=True)
class BinaryJudgeResult:
    reason: str
    no_semantic_contradiction: bool
    claims_supported_by_context: bool
    answers_user_question: bool
    overall_pass: bool
    raw_response: str = ""
    parse_ok: bool = True
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "reason": self.reason,
            "no_semantic_contradiction": self.no_semantic_contradiction,
            "claims_supported_by_context": self.claims_supported_by_context,
            "answers_user_question": self.answers_user_question,
            "overall_pass": self.overall_pass,
            "parse_ok": self.parse_ok,
            "error": self.error,
        }


def _coerce_bool(value: Any, *, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        low = value.strip().lower()
        if low in {"true", "yes", "1", "pass", "ok"}:
            return True
        if low in {"false", "no", "0", "fail", "failed"}:
            return False
    return default


def parse_binary_rubric_json(raw_text: str) -> BinaryJudgeResult:
    """Parse structured rubric JSON and deterministically compute overall_pass."""
    text = str(raw_text or "").strip()
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.IGNORECASE | re.DOTALL).strip()

    obj: dict[str, Any] | None = None
    for candidate in (cleaned, text):
        try:
            loaded = json.loads(candidate)
            if isinstance(loaded, dict):
                obj = loaded
                break
        except Exception:
            pass
        m = re.search(r"\{.*\}", candidate, flags=re.DOTALL)
        if m:
            try:
                loaded = json.loads(m.group(0))
                if isinstance(loaded, dict):
                    obj = loaded
                    break
            except Exception:
                pass

    if obj is None:
        return BinaryJudgeResult(
            reason=f"parse_fallback: {text[:180]}",
            no_semantic_contradiction=False,
            claims_supported_by_context=False,
            answers_user_question=False,
            overall_pass=False,
            raw_response=text,
            parse_ok=False,
            error="failed_to_parse_json",
        )

    reason = str(obj.get("reason") or "").strip()
    no_contradiction = _coerce_bool(obj.get("no_semantic_contradiction"), default=False)
    claims_supported = _coerce_bool(obj.get("claims_supported_by_context"), default=False)
    answers_question = _coerce_bool(obj.get("answers_user_question"), default=False)
    # Deterministic conjunction in Python: never trust an LLM-reported overall boolean.
    overall_pass = bool(no_contradiction and claims_supported and answers_question)
    return BinaryJudgeResult(
        reason=reason,
        no_semantic_contradiction=no_contradiction,
        claims_supported_by_context=claims_supported,
        answers_user_question=answers_question,
        overall_pass=overall_pass,
        raw_response=text,
        parse_ok=True,
        error=None,
    )


def format_contexts_for_judge(
    contexts: list[str],
    citations: list[dict[str, Any]] | None = None,
    *,
    max_contexts: int = 5,
    max_chars_per_context: int = 1800,
) -> str:
    blocks: list[str] = []
    cits = list(citations or [])
    for idx, ctx in enumerate(contexts[:max_contexts]):
        meta_tag = ""
        if idx < len(cits) and isinstance(cits[idx], dict):
            src = str(cits[idx].get("source") or "").strip()
            cid = str(cits[idx].get("chunk_id") or "").strip()
            if src or cid:
                meta_tag = f" (source={src} chunk_id={cid})"
        blocks.append(f"[{idx + 1}]{meta_tag}\n{str(ctx or '')[:max_chars_per_context]}")
    return "\n\n".join(blocks)


def build_binary_rubric_prompt(
    *,
    question: str,
    answer: str,
    contexts: list[str],
    citations: list[dict[str, Any]] | None = None,
) -> str:
    ctx_block = format_contexts_for_judge(contexts, citations)
    return (
        "You are a strict financial risk RAG auditor. Verify the Model Answer against the Provided Evidence Contexts.\n"
        "Ignore structural markdown labels (e.g., '1) TLDR', '2) Key Facts', '3) Why it matters') and inline citation tags "
        "('[source=... chunk_id=...]'). Judge ONLY semantic accuracy, grounding, and question relevance.\n\n"
        "Check each of the three criteria carefully BEFORE setting booleans:\n"
        "1. no_semantic_contradiction (bool):\n"
        "   - True ONLY IF every claim preserves the exact logical polarity (no 'can' vs 'cannot', 'must' vs 'must not', "
        "'material' vs 'immaterial', 'eligible' vs 'ineligible'), cause/effect direction ('increases' vs 'decreases'), "
        "numeric-to-category/table-cell mapping (do NOT read the wrong table row/column or swap two weights/thresholds), "
        "and entity attribution (e.g., CVA vs DVA, wrong-way vs right-way, green vs red zone, IMM vs non-IMM) of the contexts.\n"
        "   - False if ANY polarity flip, entity swap, table-row/column mismatch, or direction reversal occurs.\n"
        "2. claims_supported_by_context (bool):\n"
        "   - True ONLY IF all material factual and numeric claims in the Answer are backed by the Provided Evidence Contexts.\n"
        "   - Paraphrasing and synonymous phrasing are PASS as long as meaning and numbers match the contexts.\n"
        "   - If the Answer states that requested information is missing/undefined in the contexts (abstention/refusal), "
        "set True ONLY IF the Provided Evidence Contexts genuinely lack that information; set False if the contexts actually "
        "contain the definition/fact that the Answer falsely claims is missing or truncated.\n"
        "3. answers_user_question (bool):\n"
        "   - True ONLY IF the Answer directly addresses the core Question (e.g., defines the asked concept rather than defining a "
        "different/opposite concept or listing unrelated formula symbols without answering).\n"
        "   - If the contexts genuinely lack the answer to the Question and the Answer appropriately states this limitation/refuses "
        "without fabricating facts, set True.\n\n"
        f"Question:\n{question}\n\n"
        f"Provided Evidence Contexts:\n{ctx_block}\n\n"
        f"Model Answer:\n{answer}\n\n"
        "Respond strictly with ONE JSON object and NO extra text, putting 'reason' FIRST:\n"
        "{\n"
        '  "reason": "<1-2 concise sentences citing the specific match or mismatch>",\n'
        '  "no_semantic_contradiction": true|false,\n'
        '  "claims_supported_by_context": true|false,\n'
        '  "answers_user_question": true|false\n'
        "}"
    )


class BinaryRubricJudge:
    """Calibrated binary rubric judge computing overall_pass deterministically."""

    def __init__(self, llm: Any | None = None, *, max_retries: int = 3) -> None:
        self._llm = llm
        self._max_retries = max(1, int(max_retries))

    def _get_llm(self) -> Any:
        if self._llm is None:
            self._llm = get_judge_llm()
        return self._llm

    def evaluate(
        self,
        *,
        question: str,
        answer: str,
        contexts: list[str],
        citations: list[dict[str, Any]] | None = None,
    ) -> BinaryJudgeResult:
        prompt = build_binary_rubric_prompt(
            question=question,
            answer=answer,
            contexts=contexts,
            citations=citations,
        )
        llm = self._get_llm()
        last_exc: Exception | None = None
        for attempt in range(self._max_retries):
            try:
                resp = llm.invoke(prompt)
                raw = str(getattr(resp, "content", resp) or "")
                return parse_binary_rubric_json(raw)
            except Exception as exc:
                last_exc = exc
                if attempt + 1 < self._max_retries:
                    time.sleep(2 * (attempt + 1))
        return BinaryJudgeResult(
            reason=f"llm_error: {last_exc}",
            no_semantic_contradiction=False,
            claims_supported_by_context=False,
            answers_user_question=False,
            overall_pass=False,
            raw_response="",
            parse_ok=False,
            error=str(last_exc),
        )
