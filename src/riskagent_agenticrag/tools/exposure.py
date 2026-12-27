"""Read-only desk Delta. The authenticated host owns the source and the reader."""

from __future__ import annotations

import re
from collections.abc import Callable
from copy import deepcopy
from datetime import date
from decimal import Decimal, localcontext
from typing import Any

from riskagent_agenticrag.contracts.structured import build_tool_trace

ExposureSource = Callable[[str, str], dict[str, Any]]


def _reference(ref: dict) -> bool:
    return (
        isinstance(ref, dict)
        and all(isinstance(ref.get(k), str) and ref[k].strip() for k in ("source", "publisher"))
        and type(ref.get("document_version")) is int
        and ref["document_version"] > 0
        and isinstance(ref.get("content_hash"), str)
        and bool(re.fullmatch("[0-9a-f]{64}", ref["content_hash"]))
    )


def _valid(fact: dict, desk: str, day: str) -> bool:
    """Reject mismatched scope, incomplete lineage and inconsistent wire values."""
    if not isinstance(fact, dict) or any(
        fact.get(k) != v
        for k, v in {
            "schema": "risk.exposure.v1",
            "desk": desk,
            "as_of": day,
            "metric_name": "abs_delta",
            "unit": "raw_position_delta",
        }.items()
    ):
        return False
    if not all(
        isinstance(fact.get(k), str) and fact[k].strip()
        for k in ("snapshot_id", "rule_version", "currency", "security_id", "rule_text")
    ):
        return False
    if not all(_reference(fact.get(k)) for k in ("rule_ref", "positions_ref")):
        return False
    if fact["rule_ref"]["source"] == fact["positions_ref"]["source"]:
        return False
    values = [fact.get(k) for k in ("net_delta", "exposure", "limit", "breach_amount")]
    if not all(isinstance(v, str) and re.fullmatch(r"-?[0-9]{1,18}\.[0-9]{2}", v) for v in values):
        return False
    with localcontext() as ctx:
        ctx.prec = 40
        net, absolute, limit, over = map(Decimal, values)
        return (
            type(fact.get("synthetic")) is bool
            and limit > 0
            and absolute == abs(net)
            and over == max(0, absolute - limit)
            and fact.get("breached") is (absolute > limit)
        )


def _result(fact: dict) -> dict:
    desk, day = fact["desk"], fact["as_of"]
    trace = build_tool_trace(
        tool_name="monitor_desk_exposure",
        tool_input={"desk": desk, "as_of": day},
        tool_output=fact,
    )
    scope = f"{desk}，{day}，{fact['security_id']}，{fact['currency']}，{fact['unit']}"
    label = "模拟数据" if fact["synthetic"] else "业务数据"
    measurement = f"净 Delta 为 {fact['net_delta']}，绝对敞口为 {fact['exposure']}"
    threshold = f"生效限额为 {fact['limit']}"
    decision = f"超限量为 {fact['breach_amount']}" if fact["breached"] else "未超限"
    evidence = [
        dict(
            **fact["positions_ref"],
            evidence_id="positions",
            snapshot_id=fact["snapshot_id"],
            snippet=measurement,
        ),
        dict(
            **fact["rule_ref"],
            evidence_id="rule",
            rule_version=fact["rule_version"],
            snippet=fact["rule_text"],
            limit=fact["limit"],
        ),
    ]
    return {
        "status": "ok",
        "fact": fact,
        "answer": f"{label}（{scope}）。{measurement}。{threshold}，{decision}。仅核对敞口，未提交申请或执行预警。",
        "tool_traces": [trace.model_dump()],
        "evidence_set": evidence,
        "citations": evidence,
        "claims": [
            {"statement": measurement, "evidence_ids": ["positions"]},
            {"statement": threshold, "evidence_ids": ["rule"]},
            {"statement": decision, "evidence_ids": ["positions", "rule"]},
        ],
    }


def unavailable() -> dict:
    return {
        "status": "failed",
        "failure_reason": {"category": "evidence_incomplete"},
        "answer": "请明确指定一个交易台和业务日期，并核实数据与规则的读取权限。",
        "citations": [],
        "evidence_set": [],
        "claims": [],
        "tool_traces": [],
    }


def query_exposure(*, source: ExposureSource, desk: str, as_of: str) -> dict[str, Any]:
    """Use a reader-bound callback twice. A different second read invalidates the draft."""
    try:
        if (
            not isinstance(desk, str)
            or not desk
            or desk != desk.strip()
            or date.fromisoformat(as_of).isoformat() != as_of
        ):
            return unavailable()
        fact = deepcopy(source(desk, as_of))
        if not _valid(fact, desk, as_of):
            return unavailable()
        result = _result(fact)
        current = source(desk, as_of)
        if current != fact or not _valid(current, desk, as_of):
            return unavailable()
    except Exception:
        # The host may reject stale ACLs or fail to load either input. Never fall back to demo data.
        return unavailable()
    return result
