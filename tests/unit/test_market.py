"""Read-only scope and lineage controls. No external data, server or model calls."""

from copy import deepcopy
from unittest.mock import Mock, call

import pytest

from riskagent_agenticrag.tools.market import MarketSession


def _bound(kind="market"):
    scope = {
        "case_id": "MK-42",
        "desk": "Equity Options",
        "trade_id": "T15",
        "kind": kind,
        "synthetic": True,
        "currency": "USD",
        "as_of": "2026-06-15T08:30:00Z",
    }
    topics = {
        "market": ("quote", "peer", "positions", "fx"),
        "valuation": ("front", "risk", "terms"),
        "margin": ("agreement", "portfolio", "collateral", "ledger"),
    }[kind]
    publishers = {k: f"office-{k}" for k in ("report", *topics)}
    cards = {
        k: {
            "scope": scope.copy(),
            "topic": k,
            "ref": {
                "source": f"market-MK-42-{k}.txt",
                "publisher": v,
                "content_hash": "a" * 64,
                "document_version": 1,
            },
            "values": {"inputs": {"amount": "11.50"}},
        }
        for k, v in publishers.items()
    }
    return {"scope": scope, "publishers": publishers, "read": Mock(side_effect=cards.get)}, cards


@pytest.mark.parametrize("kind", ["market", "valuation", "margin"])
def test_scoped_read_rechecks_only_selected_topics_and_is_single_use(kind):
    args, cards = _bound(kind)
    session = MarketSession(**args)
    topics = list(cards)
    args["scope"]["trade_id"] = "T1"
    args["publishers"].clear()
    for topic in topics:
        observed = session.fetch(topic)
        assert observed == cards[topic]
        observed["values"]["inputs"].clear()
    session.recheck()
    assert args["read"].call_args_list == [call(t) for t in topics] * 2
    with pytest.raises(PermissionError):
        session.fetch("report")
    with pytest.raises(PermissionError):
        session.recheck()


@pytest.mark.parametrize("topic", ["risk", "../peer", "write", "report"])
def test_no_out_of_scope_or_repeat_reads(topic):
    args, _ = _bound()
    session = MarketSession(**args)
    session.fetch("report")
    with pytest.raises(PermissionError):
        session.fetch(topic)
    with pytest.raises(PermissionError):
        session.recheck()
    args["read"].assert_called_once_with("report")


@pytest.mark.parametrize("missing", [False, True])
def test_report_required_before_reading_detail(missing):
    args, cards = _bound()
    session = MarketSession(**args)
    if missing:
        del cards["report"]
        assert session.fetch("report") is None
    with pytest.raises(PermissionError):
        session.fetch("quote")
    assert args["read"].call_count == int(missing)


@pytest.mark.parametrize(
    "key, value",
    [
        ("desk", "Other"),
        ("case_id", "MK-41"),
        ("trade_id", "T16"),
        ("as_of", "2026-06-15T08:31:00Z"),
        ("kind", "valuation"),
        ("currency", "CNY"),
        ("synthetic", 1),
    ],
)
def test_card_cannot_rebind_request(key, value):
    args, cards = _bound()
    cards["report"]["scope"][key] = value
    with pytest.raises(PermissionError):
        MarketSession(**args).fetch("report")


@pytest.mark.parametrize(
    "key, value",
    [
        ("publisher", "another"),
        ("document_version", True),
        ("content_hash", "N/A"),
        ("source", "market-MK-43-report.txt"),
        ("extra", "other"),
    ],
)
def test_card_needs_exact_source_and_a_valid_reference(key, value):
    args, cards = _bound()
    cards["report"]["ref"][key] = value
    with pytest.raises(PermissionError):
        MarketSession(**args).fetch("report")


@pytest.mark.parametrize(
    "kind, first, second",
    [
        ("market", "quote", "peer"),
        ("valuation", "front", "risk"),
        ("margin", "collateral", "ledger"),
        ("margin", "report", "portfolio"),
    ],
)
def test_independent_observations_must_have_distinct_publishers(kind, first, second):
    args, _ = _bound(kind)
    args["publishers"][first] = args["publishers"][second]
    with pytest.raises(PermissionError):
        MarketSession(**args)
    args["read"].assert_not_called()


@pytest.mark.parametrize("change", ["missing", "appeared", "version", "digest", "value"])
def test_delivery_requires_current_evidence_including_negative_reads(change):
    args, cards = _bound()
    original = deepcopy(cards["peer"])
    if change == "appeared":
        del cards["peer"]
    session = MarketSession(**args)
    session.fetch("report")
    seen = session.fetch("peer")
    assert (seen is None) == (change == "appeared")
    if change == "missing":
        del cards["peer"]
    elif change == "appeared":
        cards["peer"] = original
    elif change == "version":
        cards["peer"]["ref"]["document_version"] += 1
    elif change == "digest":
        cards["peer"]["ref"]["content_hash"] = "b" * 64
    else:
        cards["peer"]["values"]["inputs"]["amount"] = "100.00"
    with pytest.raises(PermissionError, match="changed"):
        session.recheck()


@pytest.mark.parametrize("denied_on_delivery", [True, False])
def test_revoked_access_never_looks_like_missing_data(denied_on_delivery):
    args, _ = _bound()
    session = MarketSession(**args)
    session.fetch("report")
    if denied_on_delivery:
        session.fetch("fx")
    args["read"].side_effect = PermissionError("revoked")
    with pytest.raises(PermissionError, match="revoked"):
        if denied_on_delivery:
            session.recheck()
        else:
            session.fetch("fx")
    with pytest.raises(PermissionError):
        session.fetch("peer")


def test_stably_missing_evidence_can_be_reported_as_missing():
    args, cards = _bound()
    del cards["quote"]
    session = MarketSession(**args)
    session.fetch("report")
    assert session.fetch("quote") is None
    session.recheck()
    assert args["read"].call_args_list == [call("report"), call("quote")] * 2


@pytest.mark.parametrize(
    "change",
    [
        {"case_id": "../MK2"},
        {"trade_id": "X/4"},
        {"as_of": "2026-06-15T08:30:00"},
        {"kind": "write"},
        {"synthetic": 1},
        {"currency": "EUR"},
    ],
)
def test_bad_assignment_does_not_read_a_document(change):
    args, _ = _bound()
    args["scope"].update(change)
    with pytest.raises((PermissionError, ValueError)):
        MarketSession(**args)
    args["read"].assert_not_called()


def test_margin_requires_simulation_and_same_netting_set_at_delivery():
    args, cards = _bound("margin")
    with pytest.raises(PermissionError):
        MarketSession(**dict(args, scope=dict(args["scope"], synthetic=False)))
    args["read"].assert_not_called()
    session = MarketSession(**args)
    session.fetch("report")
    session.fetch("ledger")
    cards["ledger"]["scope"]["trade_id"] = "other-set"
    with pytest.raises(PermissionError, match="misbound"):
        session.recheck()
