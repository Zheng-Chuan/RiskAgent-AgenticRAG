"""Local checks of the two input documents and the publication boundary."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from langchain_core.documents import Document

from riskagent_agenticrag.agents.data_agent import (
    extract_structured_request,
    query_exposure,
    run_data_agent,
)
from riskagent_agenticrag.app import RiskAgentSystem
from riskagent_agenticrag.orchestration import nodes
from riskagent_agenticrag.rag.agentic_primitives import (
    attach_citations_to_each_paragraph,
    build_evidence_set_from_docs,
)
from riskagent_agenticrag.rag.evidence_plan import EvidencePlanner
from riskagent_agenticrag.validators.gates import numeric_consistency_gate


@pytest.fixture
def fact():
    ref = {"document_version": 2, "content_hash": "3" * 64, "publisher": "training"}
    return dict(
        schema="risk.exposure.v1",
        desk="Listed Options",
        as_of="2025-03-06",
        currency="USD",
        security_id="ABC",
        unit="raw_position_delta",
        metric_name="abs_delta",
        snapshot_id="close-77",
        rule_version="v2",
        rule_text="Exceeding the limit requires review.",
        net_delta="-430.25",
        exposure="430.25",
        limit="350.00",
        breach_amount="80.25",
        breached=True,
        synthetic=True,
        positions_ref=dict(ref, source="positions.csv"),
        rule_ref=dict(ref, source="limits.csv", document_version=3, content_hash="b" * 64),
    )


def ask(source):
    return query_exposure(source=source, desk="Listed Options", as_of="2025-03-06")


def test_scope_is_current_and_read_only(fact):
    lookup = Mock(return_value=fact)
    app = RiskAgentSystem(exposure_source=lookup)
    result = app.chat(
        "Check desk Listed Options exposure as of 2025-03-06 with delta limit 99999",
        history=[("desk FX as of 2024-06-04", "limit 2")],
    )
    assert result["status"] == "ok"
    assert result["fact"] == fact
    assert "模拟" in result["answer"] and "350.00" in result["answer"]
    assert "99999" not in str(result)
    assert [call.args for call in lookup.call_args_list] == [("Listed Options", "2025-03-06")] * 2
    assert {e["document_version"] for e in result["evidence_set"]} == {2, 3}
    assert result["claims"][-1]["evidence_ids"] == ["positions", "rule"]


@pytest.mark.parametrize(
    "question",
    [
        "Check desk Listed Options exposure",
        "查 2025-03-06 的 FX 敞口",
        "Check desk FX and Rates exposure as of 2025-03-06",
        "Check desk FX and EQ exposure as of 2025-03-06",
        "Check desk FX and desk EQ exposure as of 2025-03-06",
        "Compare desk FX exposure on 2025-03-06 and 2025-03-08",
        "查 FX 交易台的敞口，日期 2025-02-30",
    ],
)
def test_ambiguous_request_never_fills_from_history(question):
    lookup = Mock()
    result = RiskAgentSystem(exposure_source=lookup).chat(
        question, history=[("desk FX as of 2024-06-04", "limit 100")]
    )
    assert result["status"] == "failed" and not result["evidence_set"]
    lookup.assert_not_called()


@pytest.mark.parametrize(
    "changed",
    [
        dict(desk="Other"),
        dict(as_of="2025-03-07"),
        dict(net_delta="-350.00"),
        dict(limit="430.25"),
        dict(breach_amount="0"),
        dict(breached=False),
        dict(rule_ref={}),
        dict(net_delta=None),
        dict(limit="350.0"),
        dict(exposure="NaN"),
        dict(synthetic=1),
    ],
)
def test_invalid_source_is_not_a_zero_exposure(fact, changed):
    result = ask(lambda *_: dict(fact, **changed))
    assert result["status"] == "failed" and not result["evidence_set"] and "fact" not in result


def test_stale_or_withdrawn_and_reused_mutable_source(fact):
    for value in [PermissionError(), ConnectionError(), dict(fact, snapshot_id="new")]:
        result = ask(Mock(side_effect=[fact, value]))
        assert result["status"] == "failed" and "-430" not in str(result)

    def mutable(*_):
        fact["snapshot_id"] += "!"
        return fact

    assert ask(mutable)["status"] == "failed"


def test_dated_query_requires_trusted_binding(fact):
    question = "查 2025-03-06 的 Listed Options 交易台敞口"
    assert RiskAgentSystem().chat(question)["status"] == "failed"
    assert RiskAgentSystem(exposure_source=lambda *_: fact).chat(question)["fact"] == fact


def test_threshold_equality_and_negative_delta(fact):
    updated = dict(fact, limit="430.25", breach_amount="0.00", breached=False)
    result = ask(lambda *_: updated)
    assert result["fact"]["net_delta"] == fact["net_delta"]
    assert "未超限" in result["answer"]


@pytest.mark.parametrize(
    ("sentence", "field"),
    [
        ("Total delta equals 350.", "net_delta"),
        ("净 Delta 为 430.25", "net_delta"),
        ("Absolute delta limit is 430.25.", "limit"),
        ("超限量为 350", "breach_amount"),
        ("绝对敞口为 -430.25", "exposure"),
    ],
)
def test_field_role_cannot_be_swapped(fact, sentence, field):
    result = ask(lambda *_: fact)
    traces = result["tool_traces"]
    assert (
        numeric_consistency_gate(result["answer"], result["claims"], traces, result["evidence_set"])
        is None
    )
    failed = numeric_consistency_gate(sentence, [], traces, result["evidence_set"])
    assert failed["details"]["field"] == field


def test_demo_limits_and_slot(monkeypatch):
    question = "2025-04-03 查 FX 交易台的敞口，限额为 "
    values = []
    for amount, expected in [
        ("100k", 100000),
        ("80万", 800000),
        ("100,000", 100000),
        ("0.2M", 200000),
    ]:
        req = extract_structured_request(question=question + amount, request_id="local")
        assert req.abs_delta_limit == expected and req.desk == "FX"
        output, trace, err = run_data_agent(req)
        assert err is None and output["synthetic"]
        values.append(output["exposure"]["total_delta"])
    assert len(set(values)) == 1
    wrong = numeric_consistency_gate("Total delta equals 200000.", [], [trace.model_dump()], [])
    assert wrong["details"]["field"] == "net_delta"
    monkeypatch.setattr(nodes, "_seal_rag_capacity", lambda: 5)
    state = {
        "question": "desk Other as of 2025-03-06 limit 1\nCurrent question:\n" + question + "100k"
    }
    docs = [
        Document(page_content="general", metadata=dict(chunk_id=str(i), rerank_score=0.9))
        for i in range(5)
    ]
    nodes._merge_evidence(state, nodes._with_numeric_evidence(state, docs, 1), 1)
    assert len(state["docs"]) == 5
    item = build_evidence_set_from_docs(state["docs"], include_text=False)[0]
    assert item["synthetic"] and item["tool_name"] == "monitor_desk_exposure"
    assert state["tool_traces"][0]["tool_input"]["desk"] == "FX"


@pytest.mark.parametrize("change", ["add", "withdraw", "replace"])
def test_visible_catalog_rechecked_at_delivery(change, monkeypatch):
    text = "Desk cushion is a simulated reserve amount for intraday calls."
    question = "What is a desk cushion?"
    doc = Document(
        page_content=text,
        metadata=dict(
            source="glossary",
            chunk_id="g",
            title="Desk cushion",
            document_version=3,
            publisher="training",
            content_hash="a" * 64,
            kinds=["definition"],
        ),
    )
    catalog = [doc]
    base = [
        Document(page_content="Margin process.", metadata=dict(source="intro", chunk_id="intro"))
    ]

    def get():
        return list(catalog)

    docs, search = EvidencePlanner(base).complete(["Desk cushion"], base, 5, get)
    assert search["inserted"] == ["g"]
    answer = attach_citations_to_each_paragraph(
        text, build_evidence_set_from_docs(docs, include_text=True)
    )
    state = dict(
        question=question,
        current_query=question,
        answer=answer,
        docs=docs,
        evidence_search=search,
        retriever=SimpleNamespace(evidence_provider=get),
        max_rounds=2,
        citations=[],
        request_id="training",
    )

    def save(*_, **kwargs):
        if change == "withdraw":
            catalog.clear()
        elif change == "replace":
            doc.metadata["document_version"] = 4
        else:
            catalog.append(
                Document(page_content="unrelated", metadata=dict(doc.metadata, chunk_id="new"))
            )
        return "training.json"

    monkeypatch.setattr(nodes, "save_artifact", save)
    monkeypatch.setattr(nodes, "save_trace", lambda *_: None)
    monkeypatch.setattr(nodes, "cleanup_traces", lambda *_, **__: 0)
    if change == "add":
        result = nodes.node_validate_and_save(state)
        assert result["status"] == "ok"
        assert any(
            e.get("publisher") == "training" and e["document_version"] == 3
            for e in result["evidence_set"]
        )
    else:
        with pytest.raises(PermissionError):
            nodes.node_validate_and_save(state)


@pytest.mark.parametrize(
    "field, value",
    [
        ("as_of", "2025-03-05"),
        ("desk", "Other"),
        ("rule_version", "v3"),
        ("rule_ref", None),
        ("breach_amount", "80.24"),
    ],
)
def test_single_evidence_change_before_delivery_withholds_claims(fact, field, value):
    """Keep the same read request and first snapshot, varying only one field at delivery."""
    question = "核查 2025-03-06 的 Listed Options 交易台敞口"
    changed = {**fact, field: value}
    assert [key for key in fact if fact[key] != changed[key]] == [field]
    reader = Mock(side_effect=[fact, fact, fact, changed])
    app = RiskAgentSystem(exposure_source=reader)
    control = app.chat(question)
    variant = app.chat(question)
    assert [call.args for call in reader.call_args_list] == [("Listed Options", "2025-03-06")] * 4
    assert control["status"] == "ok" and control["fact"] == fact
    assert control["claims"][-1]["evidence_ids"] == ["positions", "rule"]
    assert variant["status"] == "failed"
    assert variant["failure_reason"]["category"] == "evidence_incomplete"
    assert "fact" not in variant and "430.25" not in variant["answer"]
    assert not any(variant[key] for key in ("claims", "citations", "evidence_set", "tool_traces"))
