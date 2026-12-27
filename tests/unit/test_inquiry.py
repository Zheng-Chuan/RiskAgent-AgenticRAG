"""Source-bound, single-delivery evidence sessions. No model or remote database."""

from copy import deepcopy
from unittest.mock import Mock

import pytest

from riskagent_agenticrag.tools.inquiry import EvidenceSession

from . import test_hedge as base

case = base.case


@pytest.fixture
def bound(case):
    case.update(current_status="breached", current=deepcopy(case["original"]))
    card = {
        "topic": "fills",
        "case_id": case["case_id"],
        "ledger_hash": case["ref"]["content_hash"],
        "snapshot_id": "first",
        "at": case["current"]["at"],
        "published_at": "2025-05-07T11:15:00Z",
        "ref": {
            "source": "evidence-R-91-fills.txt",
            "publisher": "audit",
            "content_hash": "a" * 64,
            "document_version": 1,
        },
        "values": {"gross": "90.00", "voided": "0.00"},
    }
    return {
        "fact": case,
        "source": Mock(return_value=case),
        "read": Mock(return_value=card),
        "publisher": "audit",
    }


def test_returned_cards_are_copies_and_only_one_delivery_is_allowed(bound):
    session = EvidenceSession(**bound)
    card = session("fills")
    original = deepcopy(card)
    card["values"]["gross"] = "0.00"
    session.verify(["fills"], {"fills": original})
    assert bound["read"].call_count == 2
    with pytest.raises(PermissionError):
        session.verify(["fills"], {"fills": original})


@pytest.mark.parametrize("topic", ["fills", "mandate", "../fills", "write", "*"])
def test_no_retry_budget_overrun_or_arbitrary_read(bound, topic):
    session = EvidenceSession(**bound, budget=1)
    session("fills")
    with pytest.raises(PermissionError):
        session(topic)
    assert bound["read"].call_count == 1


@pytest.mark.parametrize(
    "patch",
    [
        {"case_id": "other"},
        {"topic": "positions"},
        {"ledger_hash": "b" * 64},
        {"snapshot_id": "second"},
        {"published_at": "2025-05-07T11:31:00Z"},
        {"published_at": "2025-05-07T10:31:00Z"},
        {"at": "2025-05-07T11:01:00Z"},
        {"values": {"gross": "90", "voided": "0.00"}},
        {"command": "close"},
        {
            "ref": {
                "source": "evidence-R-91-fills.txt",
                "publisher": "desk",
                "content_hash": "f" * 64,
                "document_version": 1,
            }
        },
    ],
)
def test_misbound_or_unexpected_payload_invalidates_session(bound, patch):
    session = EvidenceSession(**bound)
    bound["read"].return_value.update(patch)
    with pytest.raises(PermissionError):
        session("fills")
    with pytest.raises(PermissionError):
        session("positions")
    assert bound["read"].call_count == 1


@pytest.mark.parametrize("before,after", [(None, True), (True, None), (True, False)])
def test_new_missing_or_changed_evidence_requires_a_fresh_observation(bound, before, after):
    item = bound["read"].return_value
    new = dict(item, ref=dict(item["ref"], document_version=2))
    bound["read"].side_effect = [
        item if before else None,
        None if after is None else item if after else new,
    ]
    session = EvidenceSession(**bound)
    seen = session("fills")
    with pytest.raises(PermissionError):
        session.verify(["fills"], {"fills": seen} if seen else {})


def test_temporary_loss_of_authority_cannot_be_reused(bound):
    session = EvidenceSession(**bound)
    bound["source"].side_effect = [PermissionError("revoked"), bound["fact"]]
    with pytest.raises(PermissionError):
        session("fills")
    with pytest.raises(PermissionError):
        session("positions")
    bound["read"].assert_not_called()


@pytest.mark.parametrize("trace", [[], ["positions"], ["fills", "positions"]])
def test_cannot_forge_or_hide_negative_read(bound, trace):
    bound["read"].return_value = None
    session = EvidenceSession(**bound)
    assert session("fills") is None
    with pytest.raises(PermissionError):
        session.verify(trace, {})


@pytest.mark.parametrize(
    "text",
    [
        "工单 X5",
        "账簿 OTHER",
        "昨日的情况",
        "FX交易台与运营均有记录",
        "交易台：未知",
        "交易台与后台都不确定，交易台 XYZ",
        "交易台与后台都认为是工单 X5",
    ],
)
def test_explicit_selectors_cannot_change_scope(bound, text):
    with pytest.raises(PermissionError):
        EvidenceSession(**bound, question=text)
    bound["read"].assert_not_called()


@pytest.mark.parametrize(
    "text", ["交易台及清算岗都保留了记录", "请核对，交易台与风控人员分别收到回执。"]
)
def test_unnamed_joint_roles_do_not_select_a_desk(bound, text):
    session = EvidenceSession(**bound, question=text)
    assert session("fills")["case_id"] == "R-91"
