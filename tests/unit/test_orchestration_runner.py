"""Unit tests for orchestration LangGraph runner."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

# ---------------------------------------------------------------------------
# Graph structure tests
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_build_graph_has_expected_nodes():
    """Graph should contain all 5 node names."""
    from riskagent_agenticrag.orchestration.langgraph_runner import build_langgraph_agentic_loop

    graph = build_langgraph_agentic_loop()
    graph_obj = graph.get_graph()
    node_ids = {n.id for n in graph_obj.nodes.values() if hasattr(n, "id")}

    for expected in ("rewrite", "retrieve_and_critique", "revise_query",
                     "synthesize_answer", "validate_and_save"):
        assert expected in node_ids, f"Missing node: {expected}"


@pytest.mark.unit
def test_build_graph_entry_point_is_rewrite():
    """Entry point should route to rewrite node."""
    from riskagent_agenticrag.orchestration.langgraph_runner import build_langgraph_agentic_loop

    graph = build_langgraph_agentic_loop()
    graph_obj = graph.get_graph()
    # __start__ node should have edge to rewrite
    start_edges = [e for e in graph_obj.edges if e[0] == "__start__"]
    assert any(e[1] == "rewrite" for e in start_edges)


@pytest.mark.unit
def test_build_graph_has_conditional_edge_from_retrieve():
    """retrieve_and_critique should have conditional edges."""
    from riskagent_agenticrag.orchestration.langgraph_runner import build_langgraph_agentic_loop

    graph = build_langgraph_agentic_loop()
    graph_obj = graph.get_graph()
    retrieve_targets = {e[1] for e in graph_obj.edges if e[0] == "retrieve_and_critique"}
    assert "revise_query" in retrieve_targets or "synthesize_answer" in retrieve_targets


@pytest.mark.unit
def test_build_graph_revise_loops_back():
    """revise_query should connect back to retrieve_and_critique."""
    from riskagent_agenticrag.orchestration.langgraph_runner import build_langgraph_agentic_loop

    graph = build_langgraph_agentic_loop()
    graph_obj = graph.get_graph()
    revise_targets = {e[1] for e in graph_obj.edges if e[0] == "revise_query"}
    assert "retrieve_and_critique" in revise_targets


@pytest.mark.unit
def test_build_graph_validate_ends():
    """validate_and_save should connect to __end__."""
    from riskagent_agenticrag.orchestration.langgraph_runner import build_langgraph_agentic_loop

    graph = build_langgraph_agentic_loop()
    graph_obj = graph.get_graph()
    validate_targets = {e[1] for e in graph_obj.edges if e[0] == "validate_and_save"}
    assert "__end__" in validate_targets


# ---------------------------------------------------------------------------
# Runner tests (full pipeline with mocks)
# ---------------------------------------------------------------------------

@pytest.mark.unit
@patch("riskagent_agenticrag.orchestration.nodes.save_artifact", return_value="/tmp/art.json")
@patch("riskagent_agenticrag.orchestration.nodes.validate_response", return_value=None)
@patch("riskagent_agenticrag.orchestration.nodes.should_require_numeric_backing", return_value=False)
@patch("riskagent_agenticrag.orchestration.nodes.grade_generation", return_value={"ok": True, "message": "", "category": ""})
@patch("riskagent_agenticrag.orchestration.nodes.grade_docs_crag")
@patch("riskagent_agenticrag.orchestration.nodes.extract_structured_request", return_value=None)
@patch("riskagent_agenticrag.orchestration.nodes.extract_citations", return_value=[])
@patch("riskagent_agenticrag.orchestration.nodes.agentic_primitives")
def test_run_langgraph_agentic_chat_returns_expected_keys(
    mock_prims, mock_cite, mock_extract, mock_grade, mock_gen,
    mock_num, mock_val, mock_save
):
    from riskagent_agenticrag.orchestration.langgraph_runner import run_langgraph_agentic_chat

    mock_prims.rewrite_query.return_value = "rewritten"
    mock_prims.critique_retrieval.return_value = (True, "", "ok")
    mock_prims.synthesize_answer.return_value = "final answer"
    mock_prims.attach_citations_to_each_paragraph.return_value = "final answer"
    mock_prims.build_evidence_set_from_docs.return_value = []
    mock_prims.build_claims_from_answer.return_value = []
    mock_grade.return_value = MagicMock(
        sufficient=True, reason="ok", top_isrel=0.9, avg_isrel=0.8, grades=[]
    )

    retriever = MagicMock(invoke=MagicMock(return_value=[]))
    result = run_langgraph_agentic_chat("What is FRTB?", retriever, max_rounds=2)

    assert "answer" in result
    assert "status" in result
    assert "decision_log" in result
    assert result["status"] == "ok"
    assert result["answer"] == "final answer"


# ---------------------------------------------------------------------------
# Max rounds loop logic
# ---------------------------------------------------------------------------

@pytest.mark.unit
@patch("riskagent_agenticrag.rag.crag_strategies.rewrite_and_retrieve", side_effect=Exception("mock"))
@patch("riskagent_agenticrag.orchestration.nodes.save_artifact", return_value="/tmp/a.json")
@patch("riskagent_agenticrag.orchestration.nodes.validate_response", return_value=None)
@patch("riskagent_agenticrag.orchestration.nodes.should_require_numeric_backing", return_value=False)
@patch("riskagent_agenticrag.orchestration.nodes.grade_generation", return_value={"ok": True, "message": "", "category": ""})
@patch("riskagent_agenticrag.orchestration.nodes.grade_docs_crag")
@patch("riskagent_agenticrag.orchestration.nodes.extract_structured_request", return_value=None)
@patch("riskagent_agenticrag.orchestration.nodes.extract_citations", return_value=[])
@patch("riskagent_agenticrag.orchestration.nodes.agentic_primitives")
def test_max_rounds_stops_retrieval_loop(
    mock_prims, mock_cite, mock_extract, mock_grade, mock_gen,
    mock_num, mock_val, mock_save, mock_rw
):
    """Even if critique says insufficient, loop stops at max_rounds."""
    from riskagent_agenticrag.orchestration.langgraph_runner import run_langgraph_agentic_chat

    mock_prims.rewrite_query.return_value = "q"
    # Always return insufficient to force looping
    mock_prims.critique_retrieval.return_value = (False, "need more", "bad")
    mock_prims.synthesize_answer.return_value = "ans"
    mock_prims.attach_citations_to_each_paragraph.return_value = "ans"
    mock_prims.build_evidence_set_from_docs.return_value = []
    mock_prims.build_claims_from_answer.return_value = []
    mock_grade.return_value = MagicMock(
        sufficient=False, reason="bad", top_isrel=0.2, avg_isrel=0.1, grades=[]
    )

    retriever = MagicMock(invoke=MagicMock(return_value=[]))
    # TARG moderate 查询会设置 skip_fanout=True, _invoke_without_fanout 会尝试下钻 _base._base.
    # 设置 _base=None 强制回退到 retriever.invoke, 确保 call_count 能正确统计检索次数.
    retriever._base = None
    # 使用 moderate 查询 (>=15 字符且无复杂信号) 确保 TARG 判定 needs_retrieval=True, 走检索链路
    result = run_langgraph_agentic_chat("What is FRTB delta capital charge", retriever, max_rounds=2)

    # Should still produce an answer (loop terminated by max_rounds)
    assert result["answer"] == "ans"
    # retrieve was called max_rounds times
    assert retriever.invoke.call_count == 2


# ---------------------------------------------------------------------------
# State transitions
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_state_transition_rewrite_to_retrieve():
    """After rewrite, state has current_query set for retrieval."""
    from riskagent_agenticrag.orchestration.nodes import node_rewrite

    with patch("riskagent_agenticrag.orchestration.nodes.agentic_primitives.rewrite_query",
               return_value="expanded query"):
        state = {
            # 使用 moderate 查询 (>=15 字符且无复杂信号) 确保 TARG 判定 needs_rewrite=True
            "question": "What is FRTB delta capital charge", "request_id": "r1", "run_id": "r1",
            "max_rounds": 2, "retriever": MagicMock(),
            "current_query": "", "improved_query": "", "current_round": 0,
            "docs": [], "critique_reason": "", "should_continue": False,
            "answer": "", "citations": [], "tool_traces": [], "decision_log": [],
            "status": "ok", "failure_reason": None, "debug": {},
            "trace": {"nodes": [], "events": []},
        }
        result = node_rewrite(state)
        # Ready for retrieve_and_critique
        assert result["current_query"] == "expanded query"
        assert result["current_round"] == 0


# ---------------------------------------------------------------------------
# Visualize (mermaid fallback)
# ---------------------------------------------------------------------------

@pytest.mark.unit
def test_visualize_graph_mermaid_returns_string():
    from riskagent_agenticrag.orchestration.langgraph_runner import visualize_graph_mermaid

    mermaid = visualize_graph_mermaid()
    assert isinstance(mermaid, str)
    assert len(mermaid) > 10


# ---------------------------------------------------------------------------
# wave1 state key: 预取复用 + 实际生效精排模型遥测
# ---------------------------------------------------------------------------


def test_prefetched_docs_reused_and_active_reranker_model_reported():
    """revise_query 预取的结果必须被下一轮复用, 且 retriever_version 记录真实精排模型."""
    from unittest.mock import MagicMock

    from langchain_core.documents import Document

    from riskagent_agenticrag.orchestration.langgraph_runner import run_langgraph_agentic_chat
    from riskagent_agenticrag.rag.query_router import QueryComplexity

    round1_doc = Document(
        page_content="FRTB overview",
        metadata={"source": "corpus/a.md", "chunk_id": "c1", "start_index": 0},
    )
    prefetched_doc = Document(
        page_content="FRTB delta detail",
        metadata={"source": "corpus/b.md", "chunk_id": "c2", "start_index": 0},
    )

    class _FakeRetriever:
        def __init__(self) -> None:
            self.calls: list[str] = []

        def invoke(self, query):
            self.calls.append(str(query))
            return [prefetched_doc] if len(self.calls) > 1 else [round1_doc]

        def debug_stats(self):
            return {
                "active_reranker_model": "BAAI/bge-reranker-v2-m3",
                "reranker_status": "enabled",
            }

    retriever = _FakeRetriever()

    with patch("riskagent_agenticrag.orchestration.nodes.assess_query_complexity") as mock_qc, patch(
        "riskagent_agenticrag.orchestration.nodes.grade_docs_crag"
    ) as mock_grade, patch(
        "riskagent_agenticrag.orchestration.nodes.extract_structured_request", return_value=None
    ), patch(
        "riskagent_agenticrag.orchestration.nodes.agentic_primitives.synthesize_answer",
        return_value="answer",
    ), patch(
        "riskagent_agenticrag.orchestration.nodes.agentic_primitives.attach_citations_to_each_paragraph",
        return_value="answer",
    ), patch(
        "riskagent_agenticrag.orchestration.nodes.agentic_primitives.build_evidence_set_from_docs",
        return_value=[],
    ), patch(
        "riskagent_agenticrag.orchestration.nodes.agentic_primitives.build_claims_from_answer",
        return_value=[],
    ), patch(
        "riskagent_agenticrag.orchestration.nodes.validate_response", return_value=None
    ), patch(
        "riskagent_agenticrag.orchestration.nodes.should_require_numeric_backing", return_value=False
    ), patch(
        "riskagent_agenticrag.orchestration.nodes.grade_generation",
        return_value={"ok": True, "message": "", "category": ""},
    ), patch(
        "riskagent_agenticrag.orchestration.nodes.save_artifact", return_value="/tmp/art.json"
    ), patch(
        "riskagent_agenticrag.orchestration.nodes.save_trace", return_value=""
    ), patch(
        "riskagent_agenticrag.orchestration.nodes.cleanup_traces", return_value=0
    ), patch(
        "riskagent_agenticrag.rag.agentic_primitives.revise_query", return_value="revised query"
    ):
        mock_qc.return_value = QueryComplexity(
            level="moderate",
            needs_retrieval=True,
            needs_rewrite=False,
            needs_fanout=False,
            confidence=0.7,
            reason="moderate",
        )
        mock_grade.return_value = MagicMock(
            sufficient=False,
            reason="insufficient",
            top_isrel=0.2,
            avg_isrel=0.1,
            crag_tier="insufficient",
            grades=[],
        )
        result = run_langgraph_agentic_chat("What is FRTB delta?", retriever, max_rounds=2)

    # 第一轮检索 + revise_query 预取各一次; 第二轮复用预取结果, 不得再检索
    assert retriever.calls == ["What is FRTB delta?", "revised query"]
    assert {d.metadata["chunk_id"] for d in result["docs"]} == {"c1", "c2"}
    assert result["debug"]["retriever_version"]["reranker_model"] == "BAAI/bge-reranker-v2-m3"
    assert result["debug"]["retriever_version"]["reranker_status"] == "enabled"
