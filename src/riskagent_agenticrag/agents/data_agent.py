"""DataAgent.

中文注释: DataAgent 只负责调用工具获取结构化数据, 不写业务结论.
它的主要产出是 tool_traces, 为后续 Validator 的 numeric consistency 提供依据.
"""

from __future__ import annotations

import datetime
import hashlib
import json
import math
import re
from typing import Any

from langchain_core.documents import Document

from riskagent_agenticrag.contracts.structured import (
    FailureReason,
    StructuredRequest,
    ToolTrace,
    build_tool_trace,
)
from riskagent_agenticrag.tools.exposure import query_exposure as query_exposure
from riskagent_agenticrag.tools.mock_risk_tool import monitor_desk_exposure


def _utc_now_iso() -> str:
    # 中文注释: 与 contract 文件保持一致的格式.
    return (
        datetime.datetime.now(datetime.timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


_DATE = re.compile(r"(?<!\d)\d{4}-\d{2}-\d{2}(?!\d)")
_LIMIT = re.compile(
    r"(?:\blimit\b|限额)\s*(?:=|is|of|:|：|为)?\s*"
    r"(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?\s*([kKmM万亿]?)"
    r"(?![a-zA-Z0-9]|[.,]\d|\s*(?:%|[kKmM万亿]|thousand|billion))",
    re.I,
)
_SCALE = {"": 1, "k": 1000, "m": 1000000, "万": 10000, "亿": 100000000}
_DESK = re.compile(
    r"(?:\bdesk\b|交易台)\s*[:=：]?\s*"
    r"([A-Za-z][A-Za-z0-9_/-]*(?:[ ]+[A-Za-z][A-Za-z0-9_/-]*)*?)"
    r"(?=\s+(?:with|as|on|for|at|limit|exposure|delta|abs|breach|has|is|and|or|vs)\b"
    r"|\s*(?:$|\d{4}-|[,.，。?？]|[\u4e00-\u9fff]))",
    re.I,
)
_PREFIX = re.compile(r"([A-Za-z][A-Za-z0-9_/-]*(?:[ ]+[A-Za-z][A-Za-z0-9_/-]*)*)\s*交易台")
_QUOTED = re.compile(r'(?:交易台|\bdesk\b)\s*[:=：]?\s*["“]([^"”\n]+)["”]', re.I)


def exposure_scope(question: str) -> tuple[str, str] | None:
    """Only the current utterance can select the desk and business day."""
    text = question.rsplit("Current question:\n", 1)[-1].strip()
    days = _DATE.findall(text)
    if len(days) != 1 or len(re.findall(r"\bdesk\b|交易台", text, re.I)) != 1:
        return None
    if re.search(r"\b(?i:and|or|vs)\s+[A-Z][a-zA-Z_/-]*\b|[和与]\s*[A-Z]|、", text):
        return None
    match = _QUOTED.search(text) or _PREFIX.search(text) or _DESK.search(text)
    if not match:
        return None
    desk = match[1].strip()
    try:
        day = datetime.date.fromisoformat(days[0])
    except ValueError:
        return None
    if not desk or day.isoformat() != days[0]:
        return None
    return desk, days[0]


def extract_structured_request(*, question: str, request_id: str) -> StructuredRequest | None:
    q = str(question or "").rsplit("Current question:\n", 1)[-1].strip()
    scope = exposure_scope(q)
    limits = _LIMIT.findall(q)
    if not scope or len(limits) != 1:
        return None
    whole, fraction, suffix = limits[0]
    limit = float(whole.replace(",", "") + fraction) * _SCALE[suffix.lower()]
    if not math.isfinite(limit) or limit <= 0:
        return None
    desk, as_of = scope
    return StructuredRequest(
        request_id=str(request_id or "risk-tool"),
        query=q,
        as_of=as_of,
        desk=desk,
        abs_delta_limit=limit,
    )


def tool_output_to_document(*, tool_output: dict[str, Any], tool_trace: ToolTrace) -> Document:
    exposure = tool_output.get("exposure") or {}
    total_delta = float(exposure["total_delta"])
    breaches = tool_output.get("breaches") or []
    breach = bool(breaches)
    limit_value = float(
        breaches[0]["limit"] if breach else tool_trace.tool_input["abs_delta_limit"]
    )

    tool_name = str(
        getattr(tool_trace, "tool_name", "monitor_desk_exposure") or "monitor_desk_exposure"
    )
    desk = str(tool_output.get("desk") or "")
    as_of = str(tool_output.get("as_of") or "")
    identity = json.dumps([tool_output, limit_value], sort_keys=True, allow_nan=False)
    chunk_id = (
        f"tool:{tool_name}:{desk}:{as_of}:{hashlib.sha256(identity.encode()).hexdigest()[:16]}"
    )
    text = (
        f"Simulated tool result for desk {desk} as of {as_of}. "
        f"Total delta is {total_delta:.2f}. "
        f"Absolute delta limit is {limit_value:.2f}. "
        f"Limit breach is {'yes' if breach else 'no'}."
    )
    return Document(
        page_content=text,
        metadata={
            "source": f"tool://{tool_name}",
            "chunk_id": chunk_id,
            "start_index": 0,
            "tool_name": tool_name,
            "evidence_kind": "tool_output",
            "synthetic": True,
            "desk": desk,
            "as_of": as_of,
            "numeric_payload": {
                "total_delta": total_delta,
                "abs_delta_limit": limit_value,
                "breach": breach,
            },
        },
    )


def run_data_agent(
    request: StructuredRequest,
    *,
    as_of: str | None = None,
) -> tuple[dict[str, Any], ToolTrace, FailureReason | None]:
    # 中文注释: 返回 tool_output, tool_trace, failure_reason.
    tool_name = "monitor_desk_exposure"
    tool_input = {
        "desk": request.desk,
        "as_of": as_of or request.as_of,
        "abs_delta_limit": request.abs_delta_limit,
        "market_snapshot_url": None,
    }

    started_at = _utc_now_iso()
    try:
        as_of_value = tool_input.get("as_of")
        as_of_str = str(as_of_value) if as_of_value is not None else None
        tool_output = monitor_desk_exposure(
            desk=request.desk,
            as_of=as_of_str,
            abs_delta_limit=request.abs_delta_limit,
            market_snapshot_url=None,
        )
        finished_at = _utc_now_iso()
        trace = build_tool_trace(
            tool_name=tool_name,
            tool_input=tool_input,
            tool_output=tool_output,
            started_at=started_at,
            finished_at=finished_at,
            error=None,
        )
        return tool_output, trace, None
    except Exception as exc:  # pragma: no cover
        finished_at = _utc_now_iso()
        trace = build_tool_trace(
            tool_name=tool_name,
            tool_input=tool_input,
            tool_output={},
            started_at=started_at,
            finished_at=finished_at,
            error=str(exc),
        )
        failure = FailureReason(
            category="tool_error",
            message="tool invocation failed",
            details={
                "tool_name": tool_name,
            },
        )
        return {}, trace, failure
