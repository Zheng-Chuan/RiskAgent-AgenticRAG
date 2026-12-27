"""Agentic loop 节点 -- 每个函数对应 LangGraph 中的一个 node."""

from __future__ import annotations

import logging
import os
import uuid
from pathlib import Path
from typing import Any, Literal

from riskagent_agenticrag.agents.data_agent import (
    extract_structured_request,
    run_data_agent,
    tool_output_to_document,
)
from riskagent_agenticrag.artifacts.storage import save_artifact
from riskagent_agenticrag.config.settings import settings
from riskagent_agenticrag.llm.generate import get_last_token_usage
from riskagent_agenticrag.observability.persistence import cleanup_traces, save_trace
from riskagent_agenticrag.orchestration.retrieval_policy import ReviewPlan, retrieval_input
from riskagent_agenticrag.orchestration.state import (
    AgenticState,  # noqa: TCH001 - LangGraph resolves node annotations at runtime
)
from riskagent_agenticrag.orchestration.trace import (
    _doc_trace_row,
    _ensure_trace,
    _trace_node_end,
    _trace_node_start,
    _trace_retrieval_diag,
    _trace_self_grade,
)
from riskagent_agenticrag.rag import agentic_primitives
from riskagent_agenticrag.rag.evidence_budget import EvidenceBudget
from riskagent_agenticrag.rag.pipeline import extract_citations
from riskagent_agenticrag.rag.query_router import assess_query_complexity
from riskagent_agenticrag.rag.request_view import candidate_path, lookup_form, scoped_query
from riskagent_agenticrag.rag.self_rag import (
    grade_docs_crag,
    grade_generation,
    should_require_numeric_backing,
)
from riskagent_agenticrag.validators.gates import validate_response

logger = logging.getLogger(__name__)


def _nested_debug_value(debug_stats: dict[str, Any], key: str) -> Any:
    """递归从 debug_stats 或嵌套 base_debug 中读取诊断字段."""
    cur: Any = debug_stats
    for _ in range(4):
        if not isinstance(cur, dict):
            break
        val = cur.get(key)
        if val not in (None, ""):
            return val
        cur = cur.get("base_debug")
    return None


def _extract_doc_score(doc: Any) -> tuple[float, str]:
    """从 Document metadata 提取相关性分数与来源标记.

    分数优先级 (RFC-001 FR-12): rerank_score > rrf_score > coarse_score > 0.0
    来源标记: rerank / hybrid / coarse / unknown (tool 产出或无分数时为 unknown)
    """
    meta = getattr(doc, "metadata", None) or {}
    try:
        if "rerank_score" in meta:
            return float(meta.get("rerank_score") or 0.0), "rerank"
        if "rrf_score" in meta:
            return float(meta.get("rrf_score") or 0.0), "hybrid"
        if "coarse_score" in meta:
            return float(meta.get("coarse_score") or 0.0), "coarse"
    except (TypeError, ValueError):
        pass
    return 0.0, "unknown"


def _seal_rag_capacity() -> int:
    """读取 SEAL-RAG 证据集容量配置, 异常时回退到默认 5."""
    try:
        return int(getattr(settings.features, "seal_rag_budget", 5) or 5)
    except Exception:  # noqa: BLE001
        return 5


def _infer_retriever_k(retriever: Any) -> int:
    """从 retriever 链路的 config 推断当前 top_k, 用于 CRAG expand_topk 翻倍基数.

    优先取最外层 config 的 final_k / k / dense_k, 找不到则递归 _base.
    推断失败回退到默认 8.
    """
    try:
        config = getattr(retriever, "_config", None)
        if config is not None:
            for attr in ("final_k", "k", "dense_k"):
                value = getattr(config, attr, None)
                if isinstance(value, int) and value > 0:
                    return int(value)
        base = getattr(retriever, "_base", None)
        if base is not None:
            return _infer_retriever_k(base)
    except Exception:  # noqa: BLE001
        logger.debug("Retriever limit unavailable, using default")
    return 8


# ---------------------------------------------------------------------------
# TARG 辅助: 跳过 query variants fanout 的单次 dense+sparse 检索
# ---------------------------------------------------------------------------

def _invoke_without_fanout(retriever: Any, query: str) -> list[Any]:
    """跳过 query variants fanout, 直接调用底层 dense+sparse 检索器.

    检索器包装链: AdvancedIndexRetriever -> QueryIntelligentRetriever -> HybridRetriever.
    fanout 发生在 QueryIntelligentRetriever 层 (生成多个 query 变体做 RRF 融合).
    这里下钻到 HybridRetriever 做单次 dense+sparse 检索, 减少 50%+ 的不必要检索调用.
    无法下钻时 (如测试 mock 检索器不可迭代) 兜底退回原检索器.
    """
    try:
        # AdvancedIndexRetriever._base = QueryIntelligentRetriever
        query_intel = getattr(retriever, "_base", None)
        # QueryIntelligentRetriever._base = HybridRetriever (dense + sparse)
        hybrid = getattr(query_intel, "_base", None)
        if hybrid is not None and hasattr(hybrid, "invoke"):
            return list(hybrid.invoke(query))
    except Exception:  # noqa: BLE001
        logger.debug("Hybrid retrieval unavailable, using the outer retriever")
    return list(retriever.invoke(query))


# ---------------------------------------------------------------------------
# Node: rewrite
# ---------------------------------------------------------------------------

def node_rewrite(state: AgenticState) -> AgenticState:
    """Node: rewrite query for better retrieval (TARG 门控)."""
    start_ms = _trace_node_start(state, "rewrite", {"question": state.get("question", "")})
    question = state["question"]
    from riskagent_agenticrag.rag.evidence_plan import plan

    state["subjects"] = plan(question)

    # TARG 门控 (FR-11): 评估查询复杂性, 决定 rewrite / retrieval / fanout 是否必要
    complexity = assess_query_complexity(question=question)
    state["query_complexity"] = {
        "level": complexity.level,
        "needs_retrieval": complexity.needs_retrieval,
        "needs_rewrite": complexity.needs_rewrite,
        "needs_fanout": complexity.needs_fanout,
        "confidence": complexity.confidence,
        "reason": complexity.reason,
    }
    # 中等/简单查询不需要 fanout, 标记供 retrieve 节点读取
    if not complexity.needs_fanout:
        state["skip_fanout"] = True

    if complexity.needs_rewrite:
        rewritten = agentic_primitives.rewrite_query(question)
        rationale = "rewrite user question for retrieval"
    else:
        # 简单查询跳过 rewrite, 直接用原始 question 作为 current_query
        rewritten = question
        rationale = f"targ_skip_rewrite:{complexity.reason}"
    token_usage = get_last_token_usage()

    if scoped_query(question, rewritten) != rewritten:
        rewritten = question
        rationale = "preserve literal constraints from original question"
    state["current_query"] = rewritten
    state["improved_query"] = ""
    state["current_round"] = 0
    state["decision_log"] = state.get("decision_log", [])
    state["decision_log"].append({
        "step_id": "rewrite",
        "agent": "AgenticLoop",
        "rationale": rationale,
        "chosen": rewritten,
        "alternatives": [question],
    })

    _trace_node_end(state, "rewrite", start_ms, {"current_query": rewritten}, token_usage=token_usage)
    return state


def _record_retrieval_stats(state: AgenticState, retriever: Any) -> None:
    """A missing diagnostic must never cause another retrieval attempt."""
    try:
        if not hasattr(retriever, "debug_stats"):
            return
        stats = retriever.debug_stats()
        if not isinstance(stats, dict):
            return
        _trace_retrieval_diag(state, stats)
        active_model = str(_nested_debug_value(stats, "active_reranker_model") or "").strip()
        if active_model:
            state["active_reranker_model"] = active_model
        status = str(_nested_debug_value(stats, "reranker_status") or "").strip()
        if status:
            state["reranker_status"] = status
    except Exception:
        return


def _retrieve(state: AgenticState, round_number: int) -> list[Any]:
    """Consume a correction at most once, then trace candidates before tool enrichment."""
    retriever = state["retriever"]
    question = state["question"]
    level = (state.get("query_complexity") or {}).get("level")
    retrieval_query = retrieval_input(question, state["current_query"], round_number - 1, level)
    # 优先复用 revise_query 已预取的结果, 避免重复检索
    prefetched = state.pop("_prefetched_docs", None)
    complexity_level = str(level or "").strip().lower()
    skip_fanout_for_moderate = (
        os.getenv("RISKAGENT_SKIP_FANOUT_FOR_MODERATE", "true").strip().lower()
        in {"1", "true", "yes", "on"}
    )
    should_skip_fanout = bool(state.get("skip_fanout")) and (
        complexity_level != "moderate" or skip_fanout_for_moderate
    )
    if isinstance(prefetched, list) and prefetched:
        docs = prefetched
    elif should_skip_fanout:
        docs = _invoke_without_fanout(retriever, retrieval_query)
    else:
        docs = retriever.invoke(retrieval_query)

    # Keep the actual ranked candidates for each pass and the original query
    # distinct from the proposed rewrite, especially when moderate fanout is off.
    from riskagent_agenticrag.rag.advanced_index_retriever import AdvancedIndexRetriever

    if isinstance(retriever, AdvancedIndexRetriever):
        paths = list(state.get("candidate_paths") or [])
        paths.append(candidate_path(question, retrieval_query, docs, round_number))
        state["candidate_paths"] = paths
    _record_retrieval_stats(state, retriever)
    return docs


def _with_numeric_evidence(state: AgenticState, docs: list[Any], round_number: int) -> list[Any]:
    """Numeric tools contribute evidence on success and a trace on either outcome."""
    question = state["question"]
    tool_traces = list(state.get("tool_traces") or [])
    tool_request = extract_structured_request(
        question=question,
        request_id=str(state.get("request_id") or state.get("run_id") or str(uuid.uuid4())),
    )
    if tool_request is not None:
        tool_output, tool_trace, tool_failure = run_data_agent(tool_request)
        tool_traces.append(tool_trace.model_dump() if hasattr(tool_trace, "model_dump") else tool_trace.dict())
        if tool_failure is None:
            docs = list(docs) + [tool_output_to_document(tool_output=tool_output, tool_trace=tool_trace)]
        debug = state.get("debug") or {}
        debug["numeric_tool"] = {
            "invoked": True,
            "request": tool_request.model_dump() if hasattr(tool_request, "model_dump") else tool_request.dict(),
            "failure": (
                tool_failure.model_dump() if hasattr(tool_failure, "model_dump") else tool_failure.dict()
            ) if tool_failure is not None else None,
        }
        state["debug"] = debug
        decision_log = state.get("decision_log", [])
        decision_log.append(
            {
                "step_id": f"numeric_tool_round_{round_number}",
                "agent": "RiskTool",
                "rationale": "numeric risk question matched structured desk exposure pattern",
                "chosen": str(getattr(tool_trace, "tool_name", "monitor_desk_exposure")),
                "alternatives": [str(tool_request.desk)],
            }
        )
        state["decision_log"] = decision_log
    state["tool_traces"] = tool_traces
    return docs


def _budget(state: AgenticState) -> EvidenceBudget:
    budget = state.get("evidence_budget")
    if budget is None:
        budget = EvidenceBudget(capacity=_seal_rag_capacity())
        state["evidence_budget"] = budget
    return budget


def _merge_evidence(state: AgenticState, docs: list[Any], next_round: int) -> int:
    """Merge scored documents across rounds. A budget failure keeps this pass intact."""
    seal_replacements = 0
    seal_error: str | None = None
    try:
        budget = _budget(state)
        # 逐个 add 以保留每个 doc 的真实来源 (同批 docs 可能含 tool 产出的 unknown 来源)
        for d in docs:
            score, src = _extract_doc_score(d)
            if budget.add(d, score, next_round, src):
                seal_replacements += 1
        state["docs"] = budget.get_docs()
        # A risk tool receipt is required evidence even if all semantic slots
        # scored higher. Keep the total input capacity unchanged.
        if (
            state.get("tool_traces")
            and docs
            and docs[-1].metadata.get("tool_name") == "monitor_desk_exposure"
        ):
            tool = docs[-1]
            texts = [
                d for d in state["docs"] if d.metadata.get("chunk_id") != tool.metadata["chunk_id"]
            ]
            state["docs"] = [tool, *texts][: budget.capacity]
        seal_stats = budget.stats()
    except Exception as seal_exc:  # noqa: BLE001
        # 回退到非 SEAL 模式: 直接用本轮检索结果
        state["docs"] = docs
        seal_error = str(seal_exc)
        seal_stats = {"error": seal_error, "capacity": _seal_rag_capacity()}

    # 记录 SEAL 替换情况到 debug, 便于观测与评测
    debug = state.get("debug") or {}
    if not isinstance(debug, dict):
        debug = {}
    debug["seal_replacements"] = seal_replacements
    debug["seal_budget_stats"] = seal_stats
    if seal_error is not None:
        debug["seal_error"] = seal_error
    state["debug"] = debug

    # SEAL-RAG 行为日志: 替换数 > 0 说明新证据挤掉了旧弱证据 (SEAL 真正生效的信号)
    logger.info(
        "seal_rag: round=%d docs_in=%d replacements=%d final_docs=%d capacity=%d%s",
        next_round,
        len(docs),
        seal_replacements,
        len(state["docs"]),
        _seal_rag_capacity(),
        f" error={seal_error}" if seal_error else "",
    )
    return seal_replacements


def _self_rag_enabled() -> bool:
    return os.getenv("RISKAGENT_SELF_RAG", "true").lower().strip() in {"true", "1", "yes"}


def node_retrieve_and_critique(state: AgenticState) -> AgenticState:
    """Run one retrieval pass. Grade this pass, then merge it into cumulative evidence."""
    next_round = state.get("current_round", 0) + 1
    start_ms = _trace_node_start(
        state,
        "retrieve_and_critique",
        {"round": int(next_round), "current_query": state.get("current_query", "")},
    )
    question = state["question"]
    current_query = state["current_query"]
    max_rounds = state["max_rounds"]
    docs = _retrieve(state, next_round)
    docs = _with_numeric_evidence(state, docs, next_round)

    sufficient = None
    tier = ""
    grade = None
    if _self_rag_enabled():
        grade = grade_docs_crag(question=question, docs=docs)
        sufficient = bool(grade.sufficient)
        _trace_self_grade(state, grade, current_query, next_round)
        tier = str(getattr(grade, "crag_tier", "sufficient"))

    plan = ReviewPlan(next_round < max_rounds, sufficient, tier)
    improved_query = ""
    token_usage = {"prompt_tokens": 0, "completion_tokens": 0}
    if plan.needs_critique:
        critique_sufficient, improved_query, critique_reason = agentic_primitives.critique_retrieval(question, docs)
        token_usage = get_last_token_usage()
    else:
        critique_sufficient = bool(sufficient)
        critique_reason = (
            str(getattr(grade, "reason", "self_rag_deterministic"))
            if grade is not None else "max_rounds_reached"
        )
    should_continue = plan.continue_after(critique_sufficient=critique_sufficient)
    seal_replacements = _merge_evidence(state, docs, next_round)
    state["critique_reason"] = critique_reason
    state["improved_query"] = improved_query
    state["should_continue"] = should_continue
    state["current_round"] = next_round
    # failure_reason 携带 CRAG action, 供 node_revise_query 选择降级策略
    state["failure_reason"] = plan.correction

    decision_log = state.get("decision_log", [])
    decision_log.append({
        "step_id": f"retrieve_round_{next_round}",
        "agent": "AgenticLoop",
        "rationale": critique_reason or "retrieval done",
        "chosen": "continue" if should_continue else "stop",
        "alternatives": [f"docs_count={len(docs)}"],
    })
    state["decision_log"] = decision_log

    snippet_chars = int(os.getenv("RISKAGENT_TRACE_SNIPPET_CHARS", "240"))
    doc_refs = [_doc_trace_row(d, snippet_chars=snippet_chars) for d in docs[:8]]
    _trace_node_end(
        state,
        "retrieve_and_critique",
        start_ms,
        {
            "docs_count": len(docs),
            "seal_replacements": seal_replacements,
            "seal_final_docs_count": len(state["docs"]),
            "should_continue": bool(should_continue),
            "critique_reason": str(critique_reason),
            "improved_query": str(improved_query),
            "docs": doc_refs,
        },
        token_usage=token_usage,
    )
    return state


def _revise(state: AgenticState, question: str, current_query: str) -> tuple[str, str, dict[str, int]]:
    """Only successful corrections may seed the next pass. Record the action taken."""
    fallback = str(state.get("improved_query", "")).strip() or question
    retriever = state.get("retriever")
    failure = state.get("failure_reason")
    action = str(failure.get("action") or "") if isinstance(failure, dict) else ""
    usage = {"prompt_tokens": 0, "completion_tokens": 0}
    if retriever is None or action not in ("expand_topk", "rewrite_and_retrieve"):
        return fallback, "plain_revise", usage

    try:
        if action == "expand_topk":
            from riskagent_agenticrag.rag.crag_strategies import expand_retrieval

            docs = expand_retrieval(
                retriever=retriever, query=current_query, current_k=_infer_retriever_k(retriever)
            )
            query = current_query
        else:
            from riskagent_agenticrag.rag.crag_strategies import rewrite_and_retrieve

            query, docs = rewrite_and_retrieve(
                retriever=retriever,
                question=question,
                previous_query=current_query,
                docs_count=len(state.get("docs") or []),
            )
            usage = get_last_token_usage()
        if docs:
            state["docs"] = docs
            state["_prefetched_docs"] = docs
    except Exception:
        return fallback, f"{action}_fallback", usage
    return query, action, usage


def node_revise_query(state: AgenticState) -> AgenticState:
    """Node: revise query based on critique."""
    start_ms = _trace_node_start(
        state,
        "revise_query",
        {"current_query": state.get("current_query", ""), "improved_query": state.get("improved_query", "")},
    )

    _budget(state)
    question = state["question"]
    current_query = state["current_query"]
    next_query, crag_action_taken, token_usage = _revise(state, question, current_query)
    next_query = scoped_query(question, next_query)
    state["current_query"] = next_query

    decision_log = state.get("decision_log", [])
    decision_log.append({
        "step_id": "revise_query",
        "agent": "AgenticLoop",
        "rationale": f"revise query based on critique (crag_action={crag_action_taken})",
        "chosen": next_query,
        "alternatives": [current_query],
    })
    state["decision_log"] = decision_log

    _trace_node_end(
        state,
        "revise_query",
        start_ms,
        {"next_query": next_query, "crag_action": crag_action_taken},
        token_usage=token_usage,
    )
    return state


# ---------------------------------------------------------------------------
# Node: synthesize_answer
# ---------------------------------------------------------------------------

def _record_supplement(state: AgenticState, docs: list[Any], kind: str, chunk: str) -> None:
    """Only insertions remaining in the visible window count towards coverage."""
    from riskagent_agenticrag.llm.generate import evidence_windows

    trace = state.get("evidence_search") or {}
    trace[kind] = chunk
    if kind == "operation":
        trace.setdefault("inserted", []).append(chunk)
        inserted = trace["inserted"]
    else:
        inserted = [*trace.get("inserted", []), chunk]
    visible = [d.metadata["chunk_id"] for d, _, _ in evidence_windows(docs)]
    trace["visible_ids"] = visible
    trace["inserted"] = [cid for cid in inserted if cid in visible]
    state["evidence_search"] = trace


def _complete_evidence(state: AgenticState, question: str) -> list[Any]:
    """Supplement the original subject after ranking so low-score anchors survive."""
    from riskagent_agenticrag.rag.advanced_index_retriever import AdvancedIndexRetriever

    docs = state["docs"]
    retriever = state.get("retriever")
    if not isinstance(retriever, AdvancedIndexRetriever) or state.get("tool_traces"):
        return docs
    if docs:
        docs = retriever.ground_original_question(question, docs)
    planner = None
    if hasattr(retriever, "evidence_planner"):
        planner = retriever.evidence_planner
        if state.get("subjects"):
            docs, search = planner.complete(
                state["subjects"], docs, retriever.evidence_limit, retriever.evidence_provider
            )
            state["evidence_search"] = search
        else:
            docs, search = planner.complete_role(question, docs, retriever.evidence_limit)
            if search:
                state["evidence_search"] = search
    if planner and hasattr(planner, "complete_operation"):
        docs, operation = planner.complete_operation(question, docs, retriever.evidence_limit)
        if operation:
            _record_supplement(state, docs, "operation", operation)
    if planner and hasattr(planner, "chapter_context"):
        docs, chapter = planner.chapter_context(question, docs, retriever.evidence_limit)
        if chapter:
            _record_supplement(state, docs, "chapter", chapter)
    if state.get("candidate_paths"):
        trace = state.get("evidence_search") or {}
        trace["candidate_paths"] = state["candidate_paths"]
        trace["structural_lookup"] = lookup_form(question) != question.strip()
        trace["selected_ids"] = [d.metadata.get("chunk_id") for d in docs]
        state["evidence_search"] = trace
    state["docs"] = docs
    return docs


def node_synthesize_answer(state: AgenticState) -> AgenticState:
    """Node: synthesize final pure-RAG answer with citations."""
    start_ms = _trace_node_start(state, "synthesize_answer", {"docs_count": len(state.get("docs") or [])})
    question = state["question"]
    docs = _complete_evidence(state, question)

    # TARG (FR-11): simple 查询跳过检索时 docs 为空, 用 LLM 自身知识直接回答.
    # 非 simple 查询仍走检索 grounded 合成 (docs 为空时 synthesize_answer 会生成拒答报告).
    qc = state.get("query_complexity") or {}
    complexity_level = str(qc.get("level") or "").strip().lower()
    fast_non_complex = (
        os.getenv("RISKAGENT_FAST_SYNTHESIS_FOR_NON_COMPLEX", "false").strip().lower()
        in {"1", "true", "yes", "on"}
    )
    use_fast_synth = fast_non_complex and complexity_level != "complex"
    options = {"use_fast_model": True} if use_fast_synth else {}
    if qc.get("level") == "simple" and not docs:
        answer = agentic_primitives.synthesize_answer_from_model_knowledge(question=question, **options)
    else:
        answer = agentic_primitives.synthesize_answer(question=question, docs=docs, **options)

    # 收集 token 用量 (synthesize_answer 内部调用了 LLM)
    token_usage = get_last_token_usage()

    citations = extract_citations(docs)
    # Rank against the same evidence window the validator sees. Keep public snippets short.
    evidence = agentic_primitives.build_evidence_set_from_docs(docs, include_text=True)
    answer_with_citations = agentic_primitives.attach_citations_to_each_paragraph(answer, evidence)

    state["answer"] = answer_with_citations
    state["citations"] = citations

    _trace_node_end(
        state,
        "synthesize_answer",
        start_ms,
        {"answer_len": len(answer_with_citations), "citations_count": len(citations)},
        token_usage=token_usage,
    )
    return state


# ---------------------------------------------------------------------------
# LLM 申诉机制 (validate_and_save 的辅助函数)
# ---------------------------------------------------------------------------

def _llm_appeal_failure(
    question: str,
    answer: str,
    failure_reason: dict[str, Any],
    evidence_set: list[dict[str, Any]],
) -> dict[str, Any]:
    """LLM 申诉机制: 判断 gate 失败是否属于误判."""
    from riskagent_agenticrag.llm.generate import call_llm_json

    appeal_prompt = f"""你是一个质量控制审核员。请判断以下验证失败是否属于"误判"(false positive)。

原始问题: {question}

生成的回答: {answer[:800]}

验证失败的类别: {failure_reason.get('category', 'unknown')}
失败详情: {failure_reason.get('message', 'N/A')}

证据片段数量: {len(evidence_set)}

请分析:
1. 这个失败类别是否合理?
2. 回答是否真的存在所述问题?
3. 这是否可能是验证规则的过度敏感导致的误判?

以JSON格式返回:
{{
  "is_false_positive": true/false,
  "reason": "你的判断理由，1-2句话",
  "suggested_fix": "如果确实存在问题，建议如何修正（如适用）"
}}"""

    try:
        result = call_llm_json(appeal_prompt, temperature=0.0)
        return {
            "is_false_positive": result.get("is_false_positive", False),
            "reason": result.get("reason", "No reason provided"),
            "suggested_fix": result.get("suggested_fix"),
        }
    except Exception:
        return {"is_false_positive": False, "reason": "LLM appeal failed", "suggested_fix": None}


def _appeal_enabled() -> bool:
    # 中文注释: 正式评测默认关闭 appeal, 只允许显式配置开启.
    return os.getenv("RISKAGENT_ENABLE_LLM_APPEAL", "false").lower().strip() in {"true", "1", "yes"}


# ---------------------------------------------------------------------------
# Node: validate_and_save (含 LLM 申诉 + Self-RAG 生成评分 + artifact 落盘)
# ---------------------------------------------------------------------------

def _persist_delivery(state: AgenticState, debug_info: dict[str, Any]) -> None:
    """Save both public and structured artifacts after the authorization recheck."""
    answer = state["answer"]
    claims = state["claims"]
    docs = state["docs"]
    evidence_set = state["evidence_set"]
    status = state["status"]
    failure_reason = state["failure_reason"]
    request_id = str(state.get("request_id") or str(uuid.uuid4()))
    state["request_id"] = request_id
    request_data = {
        "question": state["question"],
        "max_rounds": state["max_rounds"],
    }
    response_data: dict[str, Any] = {
        "answer": answer,
        "citations": state["citations"],
        "claims": claims,
        "evidence_set": evidence_set,
        "decision_log": state.get("decision_log", []),
        "status": status,
        "failure_reason": failure_reason,
        "debug": debug_info,
    }

    structured_evidence_set = agentic_primitives.build_evidence_set_from_docs(docs, include_text=False)

    structured_payload: dict[str, Any] = {
        "request_id": request_id,
        "report": answer,
        "evidence_set": structured_evidence_set,
        "claims": claims,
        "tool_traces": list(state.get("tool_traces") or []),
        "decision_log": state.get("decision_log", []),
        "status": status,
        "failure_reason": failure_reason,
    }

    try:
        # reranker_model 优先记实际生效模型 (远程 fallback 时环境变量名会误导),
        # 检索节点已将 active_reranker_model 透传到 state, 未检索 (simple 直答) 时回退环境变量
        retriever_version = {
            "pipeline": "hybrid_query_intel_advanced_index",
            "reranker_model": str(
                state.get("active_reranker_model") or os.getenv("RISKAGENT_RERANKER_MODEL", "")
            ),
            "reranker_status": str(state.get("reranker_status") or ""),
            "dense_k": os.getenv("RISKAGENT_DENSE_K", ""),
            "sparse_k": os.getenv("RISKAGENT_SPARSE_K", ""),
            "rerank_k": os.getenv("RISKAGENT_RERANK_K", ""),
            "persist_dir": str(settings.paths.milvus_lite_dir),
        }
        trace = _ensure_trace(state)
        trace["request_id"] = str(request_id)
        trace["run_id"] = str(state.get("run_id", ""))
        trace["model_id"] = str(settings.llm.model or "")
        trace["prompt_version"] = str(os.getenv("RISKAGENT_PROMPT_VERSION", "v1"))
        trace["retriever_version"] = retriever_version
        trace["final"] = {"status": status, "failure_reason": failure_reason}
        artifact_path = save_artifact(
            request_id,
            request_data,
            response_data,
            structured_response_data=structured_payload,
            trace_data=trace,
        )
        debug_info["artifact_path"] = artifact_path
        debug_info["artifact_bundle_dir"] = str(Path(str(artifact_path)).with_suffix(""))
        debug_info["retriever_version"] = retriever_version

        # 持久化 trace 到独立文件
        artifacts_dir = os.getenv("RISKAGENT_ARTIFACTS_DIR", ".artifacts").strip()
        trace_path = save_trace(trace, artifacts_dir)
        if trace_path:
            debug_info["trace_path"] = trace_path

        # 清理过期 trace 文件 (保留最近 7 天)
        try:
            deleted = cleanup_traces(artifacts_dir, retention_days=7)
            if deleted > 0:
                debug_info.setdefault("trace_cleanup", {})["deleted"] = deleted
        except Exception:
            logger.debug("Trace cleanup unavailable")
    except Exception as e:
        debug_info["artifact_error"] = str(e)

    debug_info["request_id"] = str(request_id)
    debug_info["run_id"] = str(state.get("run_id", ""))
    debug_info["model_id"] = str(settings.llm.model or "")
    debug_info["prompt_version"] = str(os.getenv("RISKAGENT_PROMPT_VERSION", "v1"))
    state["debug"] = debug_info


def _verify_sources(state: AgenticState, search: dict[str, Any]) -> None:
    if not search.get("snapshot"):
        return
    from riskagent_agenticrag.rag.evidence_plan import snapshot

    provider = state["retriever"].evidence_provider
    bindings = search.get("catalog_bindings")
    if provider is not None:
        current = provider()
        if bindings is None:
            if snapshot(current) == search["snapshot"]:
                return
        elif isinstance(bindings, dict):
            selected = [d for d in current if d.metadata.get("chunk_id") in bindings]
            if len(selected) == len(bindings) and {
                d.metadata["chunk_id"]: snapshot([d]) for d in selected
            } == bindings:
                return
    message = "Evidence authorization or version changed during generation"
    raise PermissionError(message)


def node_validate_and_save(state: AgenticState) -> AgenticState:
    """Node: validate response and save artifact (with LLM appeal mechanism)."""
    start_ms = _trace_node_start(state, "validate_and_save", {"request_id": state.get("request_id", "")})
    answer = state["answer"]
    docs = state["docs"]

    evidence_set = agentic_primitives.build_evidence_set_from_docs(docs, include_text=True)
    claims = agentic_primitives.build_claims_from_answer(
        answer,
        evidence_set=evidence_set,
    )

    failure_reason = validate_response(
        report=answer,
        claims=claims,
        evidence_set=evidence_set,
        tool_traces=list(state.get("tool_traces") or []),
        docs=docs,
        require_numeric_backing=should_require_numeric_backing(
            question=state.get("question", ""),
        ),
    )

    appeal_enabled = _appeal_enabled()

    # 初始化 token 用量
    token_usage: dict[str, int] | None = None

    # 中文注释: 只有显式开启时才允许 appeal 修改 gate 结果.
    if failure_reason is not None and appeal_enabled:
        appeal_result = _llm_appeal_failure(
            question=state.get("question", ""),
            answer=answer,
            failure_reason=failure_reason,
            evidence_set=evidence_set,
        )

        # 收集 token 用量 (LLM 申诉内部调用了 LLM)
        token_usage = get_last_token_usage()

        if appeal_result.get("is_false_positive", False):
            failure_reason["appealed"] = True
            failure_reason["appeal_reason"] = appeal_result.get("reason", "")
            failure_reason["category"] = f"appealed_{failure_reason.get('category', 'unknown')}"
            failure_reason = None
        else:
            failure_reason["appealed"] = False
            failure_reason["appeal_reason"] = appeal_result.get("reason", "")
            if appeal_result.get("suggested_fix"):
                failure_reason["suggested_fix"] = appeal_result.get("suggested_fix")

    search = state.get("evidence_search") or {}
    _verify_sources(state, search)
    status = "ok" if failure_reason is None else "failed"
    state["status"] = status
    state["failure_reason"] = failure_reason
    state["claims"] = claims
    state["evidence_set"] = evidence_set

    prior_debug = state.get("debug") or {}
    if not isinstance(prior_debug, dict):
        prior_debug = {}
    debug_info: dict[str, Any] = {
        **prior_debug,
        "evidence_search": search,
        "final_query": state["current_query"],
        "critique_reason": state.get("critique_reason", ""),
        "pipeline_mode": "rag_with_risk_tools",
        "llm_appeal_enabled": appeal_enabled,
        "tool_traces_count": len(state.get("tool_traces") or []),
    }
    if _self_rag_enabled():
        gen = grade_generation(failure_reason=failure_reason)
        self_rag = (state.get("debug") or {}).get("self_rag")
        if not isinstance(self_rag, dict):
            self_rag = {"enabled": True, "rounds": []}
        self_rag["generation"] = gen
        debug_info["self_rag"] = self_rag
        decision_log = state.get("decision_log", [])
        decision_log.append(
            {
                "step_id": "self_rag_grade_generation",
                "agent": "SelfRAG",
                "rationale": str(gen.get("message") or ""),
                "chosen": "ok" if bool(gen.get("ok")) else "fail",
                "alternatives": [str(gen.get("category") or "")],
            }
        )
        state["decision_log"] = decision_log

    _persist_delivery(state, debug_info)
    _verify_sources(state, search)

    _trace_node_end(
        state,
        "validate_and_save",
        start_ms,
        {"status": status, "failure_reason": failure_reason, "claims_count": len(claims), "evidence_count": len(evidence_set)},
        token_usage=token_usage,
    )
    return state


# ---------------------------------------------------------------------------
# 条件边 (conditional edges)
# ---------------------------------------------------------------------------

def route_after_rewrite(state: AgenticState) -> Literal["synthesize_answer", "retrieve_and_critique"]:
    """Conditional edge (TARG): rewrite 后, simple 查询跳过检索直接合成, 否则进入检索.

    simple 查询 (needs_retrieval=False) 直接路由到 synthesize_answer,
    跳过 retrieve_and_critique 节点, 避免对简单查询执行过重的检索链路.
    """
    qc = state.get("query_complexity") or {}
    if qc.get("level") == "simple" and not qc.get("needs_retrieval", True):
        return "synthesize_answer"
    return "retrieve_and_critique"


def should_continue_retrieval(state: AgenticState) -> Literal["revise_query", "synthesize_answer"]:
    """Conditional edge: should continue retrieval or directly synthesize answer."""
    # TARG 防御: 若 simple 查询误入检索节点, 直接转合成, 避免无谓的 revise 循环
    if route_after_rewrite(state) == "synthesize_answer":
        return "synthesize_answer"
    if state.get("should_continue", False):
        return "revise_query"
    return "synthesize_answer"
