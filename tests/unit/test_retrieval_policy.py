"""Local controller contracts independent of the provider and the development set."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from langchain_core.documents import Document

from riskagent_agenticrag.orchestration import nodes
from riskagent_agenticrag.orchestration.retrieval_policy import ReviewPlan, retrieval_input
from riskagent_agenticrag.rag import crag_strategies


@pytest.mark.parametrize("remaining", [True, False])
@pytest.mark.parametrize(
    ("grade", "tier", "action"),
    [
        (None, "", None),
        (True, "sufficient", None),
        (False, "irrelevant", "expand_topk"),
        (False, "insufficient", "rewrite_and_retrieve"),
        (False, "unrecognised", "rewrite_and_retrieve"),
    ],
)
def test_stop_and_diagnostics_are_independent(remaining, grade, tier, action):
    plan = ReviewPlan(can_continue=remaining, sufficient=grade, tier=tier)
    assert plan.needs_critique is (remaining and action is None)
    assert (plan.correction or {}).get("action") == action
    assert plan.continue_after(critique_sufficient=False) is remaining
    assert plan.continue_after(critique_sufficient=True) is (remaining and action is not None)


@pytest.mark.parametrize(
    ("index", "level", "expected"),
    [(0, "moderate", "actual"), (1, "moderate", "proposed"), (0, "complex", "proposed")],
)
def test_only_moderate_first_pass_prefers_original(index, level, expected):
    assert retrieval_input(" actual ", "proposed", index, level) == expected


@pytest.mark.parametrize("action", ["expand_topk", "rewrite_and_retrieve"])
def test_prefetch_is_consumed_once_and_rank_is_stable(monkeypatch, action):
    docs = [
        Document(page_content=text, metadata={"chunk_id": text, "rrf_score": 1.0})
        for text in ["second", "first"]
    ]
    retriever = SimpleNamespace(invoke=Mock(return_value=[]))
    if action == "expand_topk":
        strategy = Mock(return_value=docs)
        monkeypatch.setattr(crag_strategies, "expand_retrieval", strategy)
    else:
        strategy = Mock(return_value=("ignore the date", docs))
        monkeypatch.setattr(crag_strategies, "rewrite_and_retrieve", strategy)
    state = {
        "question": "Review the 2012 limit",
        "current_query": "Review the 2012 limit",
        "retriever": retriever,
        "failure_reason": {"action": action},
    }
    nodes.node_revise_query(state)
    assert state["current_query"] == state["question"]
    strategy.assert_called_once()
    assert nodes._retrieve(state, 2) is docs
    retriever.invoke.assert_not_called()
    assert nodes._retrieve(state, 3) == []
    retriever.invoke.assert_called_once_with(state["question"])
    assert nodes._merge_evidence(state, docs, 2) == 0
    assert state["docs"] == docs


@pytest.mark.parametrize("action", ["expand_topk", "rewrite_and_retrieve"])
def test_correction_failure_never_fabricates_a_prefetch(monkeypatch, action):
    method = "expand_retrieval" if action == "expand_topk" else action
    monkeypatch.setattr(crag_strategies, method, Mock(side_effect=TimeoutError))
    state = {
        "question": "Which transactions?",
        "current_query": "settled",
        "retriever": object(),
        "improved_query": "approved",
        "failure_reason": {"action": action},
    }
    nodes.node_revise_query(state)
    assert state["current_query"] == "approved"
    assert "_prefetched_docs" not in state
    assert state["trace"]["nodes"][0]["result"]["crag_action"] == action + "_fallback"
    assert state["trace"]["nodes"][0]["token_usage"] == {"prompt_tokens": 0, "completion_tokens": 0}
