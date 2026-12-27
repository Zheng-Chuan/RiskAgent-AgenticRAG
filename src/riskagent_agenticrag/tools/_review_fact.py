"""Validate a current RiskData handoff. Authorization and raw ledger checks stay upstream."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from decimal import Decimal, localcontext

from .exposure import _reference


def _fields(row: dict, names: str) -> bool:
    return type(row) is dict and row.keys() == set(names.split())


def _name(value: str) -> bool:
    return type(value) is str and bool(re.fullmatch(r"[\w.-]{1,80}", value))


def _time(value: str) -> datetime:
    instant = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if instant.tzinfo is None or value.endswith("-00:00"):
        raise ValueError("invalid_timestamp")
    return instant


def _amount(value: str) -> Decimal:
    if type(value) is not str or not re.fullmatch(r"-?[0-9]{1,18}\.[0-9]{2}", value):
        raise ValueError("invalid_amount")
    return Decimal(value)


def _reports(fact: dict, cutoff: datetime, as_of: datetime) -> bool:
    limit = _amount(fact["limit"])
    for key in ("original", "close", "current"):
        row = fact[key]
        if not _fields(
            row, "snapshot_id at published_at net_delta exposure breach_amount breached"
        ):
            return False
        at = _time(row["at"])
        absolute = abs(_amount(row["net_delta"]))
        if (
            not _name(row["snapshot_id"])
            or not at <= _time(row["published_at"]) <= as_of
            or (at <= cutoff if key == "current" else at != cutoff)
            or absolute != _amount(row["exposure"])
            or _amount(row["breach_amount"]) != max(0, absolute - limit)
            or row["breached"] is not (absolute > limit)
        ):
            return False
    return (
        limit > 0
        and fact["original"]["breached"]
        and fact["current"]["breached"]
        and fact["current"]["snapshot_id"]
        not in {fact["original"]["snapshot_id"], fact["close"]["snapshot_id"]}
    )


def _single(fact: dict, as_of: datetime) -> bool:
    trade, bridge, cause = fact["trade"], fact["bridge"], fact["cause"]
    original, close, status = fact["original"], fact["close"], fact["close_status"]
    if status == "restated":
        if (
            cause not in {"late_arrival", "late_booking", "snapshot_omission"}
            or close["snapshot_id"] == original["snapshot_id"]
            or _time(close["published_at"]) <= _time(original["published_at"])
        ):
            return False
    elif close != original or status != (
        "original" if cause in {"post_cutoff", "already_included"} else "pending"
    ):
        return False
    if trade is None:
        return cause == "unverified" and bridge is None
    if (
        not _fields(trade, "trade_id position_id executed_at confirmed_at booked_at recorded_at")
        or cause == "unverified"
        or not _name(trade["trade_id"])
        or not _name(trade["position_id"])
        or not _time(trade["executed_at"]) <= _time(trade["confirmed_at"]) <= as_of
    ):
        return False
    if trade["recorded_at"] is None:
        return (
            trade["booked_at"] is None
            and bridge is None
            and cause in {"missing_booking", "post_cutoff"}
        )
    return (
        cause != "missing_booking"
        and _time(trade["booked_at"]) <= _time(trade["recorded_at"]) <= as_of
        and _fields(bridge, "included hedge_change other_change net_change")
        and type(bridge["included"]) is bool
        and _amount(bridge["hedge_change"]) + _amount(bridge["other_change"])
        == _amount(bridge["net_change"])
        == _amount(fact["current"]["net_delta"]) - _amount(original["net_delta"])
    )


def _split(fact: dict) -> bool:
    data = fact["split"]
    if not _fields(
        data, "order_id through_seq duplicates active busted pending expected_net report_id state"
    ):
        return False
    for key in ("active", "busted"):
        ids = data[key]
        if type(ids) is not list or not all(map(_name, ids)) or ids != sorted(set(ids)):
            return False
    return (
        data["state"] == "matched"
        and _name(data["order_id"])
        and data["pending"] == []
        and not set(data["active"]).intersection(data["busted"])
        and type(data["through_seq"]) is int
        and data["through_seq"] >= len(data["active"]) + 2 * len(data["busted"]) > 0
        and type(data["duplicates"]) is int
        and data["duplicates"] >= 0
        and data["report_id"] == fact["current"]["snapshot_id"]
        and data["expected_net"] == fact["current"]["net_delta"]
        and fact["close_status"] == "original"
        and fact["close"] == fact["original"]
    )


def reviewed_breach(fact: dict) -> bool:
    """Check both schemas without deriving any trade or reconstructing events."""
    if type(fact) is not dict or fact.get("schema") not in ("risk.hedge.v1", "risk.hedge.v2"):
        return False
    split = fact["schema"] == "risk.hedge.v2"
    fields = (
        "schema case_id desk book security_id currency unit synthetic cutoff as_of "
        "limit rule_id close_status current_status original close current ref "
    )
    if not _fields(fact, fields + ("split" if split else "trade cause bridge")):
        return False
    ref = fact["ref"]
    cutoff, as_of = _time(fact["cutoff"]), _time(fact["as_of"])
    with localcontext() as ctx:
        ctx.prec = 40
        return (
            fact["current_status"] == "breached"
            and fact["unit"] == "raw_position_delta"
            and type(fact["synthetic"]) is bool
            and _name(fact["case_id"])
            and _name(fact["rule_id"])
            and all(
                type(fact[key]) is str
                and fact[key] == fact[key].strip()
                and re.fullmatch(r"[\w .-]{1,80}", fact[key])
                for key in ("desk", "book", "security_id", "currency")
            )
            and _fields(ref, "source publisher document_version content_hash")
            and _reference(ref)
            and ref["source"] == f"hedge-{fact['case_id']}.txt"
            and ref["publisher"] == ref["publisher"].strip()
            and ref["publisher"].isprintable()
            and cutoff < as_of <= datetime.now(timezone.utc)
            and _reports(fact, cutoff, as_of)
            and (_split(fact) if split else _single(fact, as_of))
        )
