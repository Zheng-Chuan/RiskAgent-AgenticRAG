"""Agentic RAG runner 单元测试 (RFC-004 阶段一)."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from langchain_core.documents import Document

# ===========================================================================
# _build_system_prompt
# ===========================================================================

@pytest.mark.unit
def test_build_system_prompt_returns_non_empty():
    """_build_system_prompt 应返回非空字符串, 包含工具说明."""
    from riskagent_agenticrag.agents.agentic_rag_runner import _build_system_prompt

    prompt = _build_system_prompt()
    assert isinstance(prompt, str)
    assert len(prompt) > 50
    assert "semantic_search" in prompt
    assert "keyword_search" in prompt


# ===========================================================================
# _execute_tool
# ===========================================================================

@pytest.mark.unit
def test_execute_tool_dispatches_correctly():
    """_execute_tool 应按名称分发到正确的工具."""
    from riskagent_agenticrag.agents.agentic_rag_runner import _execute_tool

    mock_tool = MagicMock()
    mock_tool.name = "semantic_search"
    mock_tool.invoke = MagicMock(return_value=[{"text": "result"}])

    result = _execute_tool({"name": "semantic_search", "args": {"query": "test"}}, [mock_tool])
    assert result == [{"text": "result"}]
    mock_tool.invoke.assert_called_once_with({"query": "test"})


@pytest.mark.unit
def test_execute_tool_raises_on_unknown():
    """_execute_tool 对未知工具名应抛 ValueError."""
    from riskagent_agenticrag.agents.agentic_rag_runner import _execute_tool

    mock_tool = MagicMock()
    mock_tool.name = "known_tool"

    with pytest.raises(ValueError, match="Unknown tool"):
        _execute_tool({"name": "unknown_tool", "args": {}}, [mock_tool])


# ===========================================================================
# _result_to_docs
# ===========================================================================

@pytest.mark.unit
def test_result_to_docs_converts_list():
    """_result_to_docs 应将 list[dict] 转为 Document 列表."""
    from riskagent_agenticrag.agents.agentic_rag_runner import _result_to_docs

    result = [
        {"text": "doc1", "chunk_id": "c1", "source": "a.pdf", "score": 0.9},
        {"text": "doc2", "chunk_id": "c2", "source": "b.pdf"},
    ]
    docs = _result_to_docs(result)
    assert len(docs) == 2
    assert docs[0].page_content == "doc1"
    assert docs[0].metadata["chunk_id"] == "c1"
    assert docs[0].metadata["agentic_score"] == 0.9
    assert docs[1].page_content == "doc2"


@pytest.mark.unit
def test_result_to_docs_non_list_returns_empty():
    """非 list 输入应返回空列表."""
    from riskagent_agenticrag.agents.agentic_rag_runner import _result_to_docs

    assert _result_to_docs({"text": "not a list"}) == []
    assert _result_to_docs("string") == []
    assert _result_to_docs(None) == []


@pytest.mark.unit
def test_result_to_docs_skips_non_dict_items():
    """list 中的非 dict 项应被跳过."""
    from riskagent_agenticrag.agents.agentic_rag_runner import _result_to_docs

    result = [{"text": "valid", "chunk_id": "c1"}, "not_dict", 42]
    docs = _result_to_docs(result)
    assert len(docs) == 1
    assert docs[0].page_content == "valid"


# ===========================================================================
# _extract_token_usage
# ===========================================================================

@pytest.mark.unit
def test_extract_token_usage_from_response():
    """_extract_token_usage 应从 response_metadata 提取 token usage."""
    from riskagent_agenticrag.agents.agentic_rag_runner import _extract_token_usage

    response = MagicMock()
    response.response_metadata = {
        "token_usage": {"prompt_tokens": 100, "completion_tokens": 50}
    }
    usage = _extract_token_usage(response)
    assert usage["prompt_tokens"] == 100
    assert usage["completion_tokens"] == 50


@pytest.mark.unit
def test_extract_token_usage_defaults_to_zero():
    """无 token_usage 时应返回 0."""
    from riskagent_agenticrag.agents.agentic_rag_runner import _extract_token_usage

    response = MagicMock()
    response.response_metadata = {}
    usage = _extract_token_usage(response)
    assert usage["prompt_tokens"] == 0
    assert usage["completion_tokens"] == 0


# ===========================================================================
# run_agentic_rag: 完整流程 (mock LLM)
# ===========================================================================

@pytest.mark.unit
@patch("riskagent_agenticrag.agents.agentic_rag_runner._build_llm")
@patch("riskagent_agenticrag.agents.agentic_rag_runner.extract_citations", return_value=[{"source": "a.pdf"}])
@patch("riskagent_agenticrag.agents.agentic_rag_runner.build_evidence_set_from_docs", return_value=[])
@patch("riskagent_agenticrag.agents.agentic_rag_runner.build_claims_from_answer", return_value=[])
def test_run_agentic_rag_returns_expected_keys(
    mock_claims, mock_evidence, mock_citations, mock_build_llm
):
    """run_agentic_rag 应返回包含所有必需字段的 dict."""
    from riskagent_agenticrag.agents.agentic_rag_runner import run_agentic_rag

    # mock LLM: 第一次 invoke 返回有 tool_calls, 第二次返回最终答案
    tool_response = MagicMock()
    tool_response.tool_calls = [{"name": "semantic_search", "args": {"query": "FRTB"}, "id": "tc1"}]
    tool_response.content = "searching..."
    tool_response.response_metadata = {}

    final_response = MagicMock()
    final_response.tool_calls = []
    final_response.content = "FRTB is a framework"
    final_response.response_metadata = {}

    mock_llm = MagicMock()
    mock_llm.bind_tools = MagicMock(return_value=mock_llm)
    mock_llm.invoke = MagicMock(side_effect=[tool_response, final_response])
    mock_build_llm.return_value = mock_llm

    # mock retriever 和工具结果
    retriever = MagicMock()
    # semantic_search 内部通过 contextvar 获取 retriever
    with patch("riskagent_agenticrag.agents.retrieval_tools._retriever_ctx") as mock_ctx:
        mock_ctx.get.return_value = retriever
        mock_ctx.set = MagicMock()
        # semantic_search 调用 retriever._base._base._dense.invoke
        dense = MagicMock()
        dense.invoke = MagicMock(return_value=[
            Document(page_content="FRTB content", metadata={"chunk_id": "c1", "dense_score": 0.9})
        ])
        hybrid = MagicMock()
        hybrid._dense = dense
        query_intel = MagicMock()
        query_intel._base = hybrid
        retriever._base = query_intel

        result = run_agentic_rag(question="What is FRTB?", retriever=retriever, max_tool_calls=2)

    assert "request_id" in result
    assert "answer" in result
    assert "docs" in result
    assert "citations" in result
    assert "claims" in result
    assert "evidence_set" in result
    assert "decision_log" in result
    assert "status" in result
    assert "failure_reason" in result
    assert "debug" in result
    assert "total_token_usage" in result
    assert result["answer"] == "FRTB is a framework"
    assert result["status"] == "ok"
    assert result["debug"]["runner"] == "agentic"


@pytest.mark.unit
@patch("riskagent_agenticrag.agents.agentic_rag_runner._build_llm")
@patch("riskagent_agenticrag.agents.agentic_rag_runner.extract_citations", return_value=[])
@patch("riskagent_agenticrag.agents.agentic_rag_runner.build_evidence_set_from_docs", return_value=[])
@patch("riskagent_agenticrag.agents.agentic_rag_runner.build_claims_from_answer", return_value=[])
def test_run_agentic_rag_handles_llm_failure(
    mock_claims, mock_evidence, mock_citations, mock_build_llm
):
    """run_agentic_rag 在 LLM invoke 失败时应记录 failure_reason."""
    from riskagent_agenticrag.agents.agentic_rag_runner import run_agentic_rag

    mock_llm = MagicMock()
    mock_llm.bind_tools = MagicMock(return_value=mock_llm)
    mock_llm.invoke = MagicMock(side_effect=RuntimeError("LLM down"))
    mock_build_llm.return_value = mock_llm

    retriever = MagicMock()
    result = run_agentic_rag(question="test", retriever=retriever, max_tool_calls=2)

    assert result["status"] == "error"
    assert result["failure_reason"] is not None
    assert result["failure_reason"]["stage"] == "agent_loop"


# ===========================================================================
# (a) Partial chunk_id= paragraph citation completion
# ===========================================================================

@pytest.mark.unit
def test_attach_citations_partial_paragraph_preserves_cited_and_completes_uncited():
    """已有 chunk_id= / Citations: / 结构头部的段落保持原样, 缺 chunk_id= 的段落补全 Citations."""
    from riskagent_agenticrag.rag.agentic_primitives import attach_citations_to_each_paragraph

    answer = (
        "1) **TLDR**\n\n"
        "FRTB delta risk measures linear sensitivity to market risk factors. [source=frtb.md chunk_id=c1]\n\n"
        "Citations: [source=frtb.md chunk_id=c1]\n\n"
        "CVA capital charge covers counterparty credit spread volatility."
    )
    citations = [
        {"source": "frtb.md", "chunk_id": "c1", "snippet": "FRTB delta risk linear sensitivity market risk factors"},
        {"source": "cva.md", "chunk_id": "c2", "snippet": "CVA capital charge counterparty credit spread volatility"},
    ]
    out = attach_citations_to_each_paragraph(answer, citations)
    blocks = out.split("\n\n")
    assert blocks[0] == "1) **TLDR**"
    assert blocks[1] == "FRTB delta risk measures linear sensitivity to market risk factors. [source=frtb.md chunk_id=c1]"
    assert blocks[2] == "Citations: [source=frtb.md chunk_id=c1]"
    assert blocks[3] == "CVA capital charge covers counterparty credit spread volatility."
    assert blocks[4] == "Citations: [source=cva.md chunk_id=c2]"


# ===========================================================================
# (b) RRF cross-tool doc merging
# ===========================================================================

@pytest.mark.unit
def test_merge_docs_rrf_fuses_ranks_without_raw_score_bias():
    """RRF 跨工具融合应按 1/(60+rank) 累加排名, 避免原始分数尺度的偏置."""
    from riskagent_agenticrag.agents.agentic_rag_runner import _merge_docs_rrf

    # hybrid_search returned [c_shared (rank 0), c_only_hybrid (rank 1)]
    batch_hybrid = [
        Document(page_content="shared doc", metadata={"chunk_id": "c_shared", "source": "a.md", "agentic_score": 0.5}),
        Document(page_content="only hybrid", metadata={"chunk_id": "c_only_hybrid", "source": "b.md", "agentic_score": 0.99}),
    ]
    # keyword_search returned [c_only_kw (rank 0), c_shared (rank 1)]
    batch_kw = [
        Document(page_content="only kw", metadata={"chunk_id": "c_only_kw", "source": "c.md", "agentic_score": 1.0}),
        Document(page_content="shared doc", metadata={"chunk_id": "c_shared", "source": "a.md", "agentic_score": 0.6, "expanded_text": "full parent text"}),
    ]

    merged = _merge_docs_rrf([batch_hybrid, batch_kw])
    assert [d.metadata["chunk_id"] for d in merged] == ["c_shared", "c_only_kw", "c_only_hybrid"]
    # c_shared gets 1/60 + 1/61 > 1/60, and preserves expanded_text from batch_kw
    assert merged[0].metadata["expanded_text"] == "full parent text"
    assert merged[0].metadata["rrf_score"] > merged[1].metadata["rrf_score"]


@pytest.mark.unit
@patch("riskagent_agenticrag.agents.agentic_rag_runner._build_llm")
def test_run_agentic_rag_merges_hybrid_and_keyword_via_rrf(mock_build_llm):
    """run_agentic_rag 跨工具调用 hybrid_search + keyword_search 应通过 RRF 融合排序."""
    from riskagent_agenticrag.agents.agentic_rag_runner import run_agentic_rag

    tc_resp = MagicMock()
    tc_resp.tool_calls = [
        {"name": "hybrid_search", "args": {"query": "FRTB delta", "top_k": 2}, "id": "tc1"},
        {"name": "keyword_search", "args": {"query": "FRTB delta", "top_k": 2}, "id": "tc2"},
    ]
    tc_resp.content = ""
    tc_resp.response_metadata = {}

    final_resp = MagicMock()
    final_resp.tool_calls = []
    final_resp.content = "FRTB delta risk measures linear sensitivity to market risk factors. [source=frtb.md chunk_id=c1]"
    final_resp.response_metadata = {}

    mock_llm = MagicMock()
    mock_llm.bind_tools = MagicMock(return_value=mock_llm)
    mock_llm.invoke = MagicMock(side_effect=[tc_resp, final_resp])
    mock_build_llm.return_value = mock_llm

    d1 = Document(page_content="FRTB delta risk measures linear sensitivity to market risk factors.", metadata={"chunk_id": "c1", "source": "frtb.md", "start_index": 0})
    d2 = Document(page_content="BCBS d457 market risk framework overview.", metadata={"chunk_id": "c2", "source": "bcbs.md", "start_index": 0})
    d3 = Document(page_content="FRTB vega risk measures implied volatility sensitivity.", metadata={"chunk_id": "c3", "source": "frtb.md", "start_index": 10})

    retriever = MagicMock()
    retriever.invoke = MagicMock(return_value=[d2, d1])
    bm25 = MagicMock()
    bm25.get_scores = MagicMock(return_value=[10.0, 1.0, 5.0])  # d1 rank 0, d3 rank 1
    hybrid = MagicMock()
    hybrid._sparse_docs = [d1, d2, d3]
    hybrid._bm25 = bm25
    retriever._base = MagicMock(_base=hybrid)

    res = run_agentic_rag(question="What is FRTB delta risk?", retriever=retriever, max_tool_calls=4)
    assert res["status"] == "ok"
    assert res["docs"][0].metadata["chunk_id"] == "c1"
    assert res["tool_traces"] == []


# ===========================================================================
# (c) Internal validate_response gate + 1-shot grounded self-repair
# ===========================================================================

@pytest.mark.unit
@patch("riskagent_agenticrag.agents.agentic_rag_runner._build_llm")
def test_run_agentic_rag_gate_triggers_one_shot_repair_and_passes(mock_build_llm):
    """首次回答含无支撑数字触发 evidence_numeric_mismatch 时, 应执行 1 次 grounded self-repair 并转 ok."""
    from riskagent_agenticrag.agents.agentic_rag_runner import run_agentic_rag

    tc_resp = MagicMock()
    tc_resp.tool_calls = [{"name": "hybrid_search", "args": {"query": "CET1 minimum", "top_k": 2}, "id": "tc1"}]
    tc_resp.content = ""
    tc_resp.response_metadata = {"token_usage": {"prompt_tokens": 10, "completion_tokens": 5}}

    # Initial answer hallucinates 12.5%
    bad_resp = MagicMock()
    bad_resp.tool_calls = []
    bad_resp.content = "Under Basel III, the minimum CET1 capital ratio is 12.5%. [source=basel.md chunk_id=c1]"
    bad_resp.response_metadata = {"token_usage": {"prompt_tokens": 20, "completion_tokens": 10}}

    # 1-shot repair rewrites verbatim from evidence
    repaired_resp = MagicMock()
    repaired_resp.tool_calls = []
    repaired_resp.content = "Under Basel III, the minimum CET1 capital ratio is 4.5%. [source=basel.md chunk_id=c1]"
    repaired_resp.response_metadata = {"token_usage": {"prompt_tokens": 30, "completion_tokens": 15}}

    mock_llm = MagicMock()
    mock_llm.bind_tools = MagicMock(return_value=mock_llm)
    mock_llm.invoke = MagicMock(side_effect=[tc_resp, bad_resp, repaired_resp])
    mock_build_llm.return_value = mock_llm

    retriever = MagicMock()
    retriever.invoke = MagicMock(return_value=[
        Document(
            page_content="Under Basel III, the minimum CET1 capital ratio is 4.5%.",
            metadata={"chunk_id": "c1", "source": "basel.md", "start_index": 0},
        )
    ])

    res = run_agentic_rag(question="What is the minimum CET1 ratio?", retriever=retriever, max_tool_calls=3)
    assert res["status"] == "ok"
    assert res["failure_reason"] is None
    assert "4.5%" in res["answer"]
    assert res["total_token_usage"] == {"prompt_tokens": 60, "completion_tokens": 30}
    repair_logs = [entry for entry in res["decision_log"] if entry.get("action") == "gate_repair"]
    assert len(repair_logs) == 1
    assert repair_logs[0]["initial_category"] == "evidence_numeric_mismatch"
    assert repair_logs[0]["repaired_status"] == "ok"


@pytest.mark.unit
@patch("riskagent_agenticrag.agents.agentic_rag_runner._build_llm")
def test_run_agentic_rag_gate_fails_after_single_repair_if_still_ungrounded(mock_build_llm):
    """1 次 repair 后仍不满足 gate 时, status 应标记 failed 且不再二次重试."""
    from riskagent_agenticrag.agents.agentic_rag_runner import run_agentic_rag

    tc_resp = MagicMock()
    tc_resp.tool_calls = [{"name": "hybrid_search", "args": {"query": "CET1", "top_k": 1}, "id": "tc1"}]
    tc_resp.content = ""
    tc_resp.response_metadata = {}

    bad_resp_1 = MagicMock()
    bad_resp_1.tool_calls = []
    bad_resp_1.content = "The ratio is 88.8%. [source=basel.md chunk_id=c1]"
    bad_resp_1.response_metadata = {}

    bad_resp_2 = MagicMock()
    bad_resp_2.tool_calls = []
    bad_resp_2.content = "The ratio is still 77.7%. [source=basel.md chunk_id=c1]"
    bad_resp_2.response_metadata = {}

    mock_llm = MagicMock()
    mock_llm.bind_tools = MagicMock(return_value=mock_llm)
    mock_llm.invoke = MagicMock(side_effect=[tc_resp, bad_resp_1, bad_resp_2])
    mock_build_llm.return_value = mock_llm

    retriever = MagicMock()
    retriever.invoke = MagicMock(return_value=[
        Document(
            page_content="Under Basel III, the minimum CET1 capital ratio is 4.5%.",
            metadata={"chunk_id": "c1", "source": "basel.md", "start_index": 0},
        )
    ])

    res = run_agentic_rag(question="What is the minimum CET1 ratio?", retriever=retriever, max_tool_calls=3)
    assert res["status"] == "failed"
    assert res["failure_reason"] is not None
    assert res["failure_reason"]["category"] == "evidence_numeric_mismatch"
    assert mock_llm.invoke.call_count == 3  # 1 tool call + 1 initial answer + 1 repair max
