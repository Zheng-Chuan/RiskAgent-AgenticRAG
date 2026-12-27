"""Agentic RAG runner (RFC-004 阶段一).

基于 LLM tool calling 实现 Agentic RAG, 模型自主决定检索策略.
流程:
1. 把 4 个检索工具绑定到 LLM
2. LLM 决定调用哪个工具 -> 执行 -> 返回结果给 LLM
3. LLM 基于检索结果生成答案
4. 最多 max_tool_calls 次工具调用, 防止无限检索

输出 schema 和 run_langgraph_agentic_chat 保持一致, 方便在 app.py 中无缝切换.
"""
from __future__ import annotations

import contextvars
import logging
import os
import uuid
from typing import Any

from langchain_core.documents import Document

from riskagent_agenticrag.agents.data_agent import extract_structured_request
from riskagent_agenticrag.agents.retrieval_tools import (
    chunk_read,
    get_tool_traces_context,
    hybrid_search,
    keyword_search,
    numeric_risk_lookup,
    reset_tool_traces_context,
    semantic_search,
    set_retriever_context,
    structured_lookup,
)
from riskagent_agenticrag.config.settings import settings
from riskagent_agenticrag.llm.generate import (
    _COMPLIANCE_INSTRUCTIONS,
    sanitize_untrusted_text,
    strip_dsml_markup,
)
from riskagent_agenticrag.rag.agentic_primitives import (
    attach_citations_to_each_paragraph,
    build_claims_from_answer,
    build_evidence_set_from_docs,
)
from riskagent_agenticrag.rag.passage_scope import PUBLICATION_FIELDS
from riskagent_agenticrag.rag.pipeline import extract_citations
from riskagent_agenticrag.rag.self_rag import should_require_numeric_backing
from riskagent_agenticrag.validators.gates import _is_poisoned_evidence, validate_response

logger = logging.getLogger(__name__)


def _build_system_prompt() -> str:
    """构建 Agentic RAG 的系统 prompt, 指导模型选择工具和检索策略."""
    return (
        "You are a financial risk knowledge assistant. You have access to retrieval and numeric risk tools to find "
        "relevant information from a financial document corpus. Numeric risk tools are simulations and cannot authorize operations.\n\n"
        "Available tools:\n"
        "- hybrid_search: Default first retrieval tool (full Hybrid Dense+BM25 RRF + Cross-Encoder Reranker + Parent Expansion)\n"
        "- semantic_search: Conceptual dense vector retrieval (supplementary)\n"
        "- keyword_search: Exact-term BM25 retrieval for acronyms, codes, or numbers (e.g., \"BCBS d457\", \"CVA formula\")\n"
        "- structured_lookup: Locate chunks by source filename or section_path\n"
        "- chunk_read: Read full parent context and neighbor chunks for a specific chunk_id\n"
        "- numeric_risk_lookup (if available): simulate the current desk exposure request only\n\n"
        "Strategy:\n"
        "1. ALWAYS call `hybrid_search` as your default first retrieval call so answers are grounded in reranked corpus evidence.\n"
        "2. Only when enabled for a simulation, use `numeric_risk_lookup(question)`.\n"
        "3. Use `keyword_search`, `semantic_search`, `structured_lookup`, or `chunk_read` only if `hybrid_search` missed exact terms or needs parent context.\n"
        "4. Stop searching as soon as you have sufficient grounded evidence to answer accurately.\n"
        "5. End EVERY paragraph or bullet block with verbatim citations `[source=<source> chunk_id=<chunk_id>]` and never output raw tool-call XML.\n\n"
        f"{_COMPLIANCE_INSTRUCTIONS}\n"
        "Answer in the same language as the question. Be concise, strictly grounded in tool outputs, use ONLY verbatim numbers from retrieved snippets, and cite chunk_ids on every paragraph."
    )


def _build_llm() -> Any:
    """构建用于 Agentic RAG 的 ChatOpenAI 实例.

    复用 settings 中的 LLM 配置, temperature=0 保证输出稳定.
    """
    from langchain_openai import ChatOpenAI

    api_key = settings.llm.resolved_api_key.get_secret_value()
    # OpenRouter 等兼容服务可能需要额外 header
    headers: dict[str, str] = {}
    referer = os.getenv("OPENROUTER_SITE_URL", "").strip()
    title = os.getenv("OPENROUTER_APP_NAME", "").strip()
    if referer:
        headers["HTTP-Referer"] = referer
    if title:
        headers["X-Title"] = title

    timeout_total = int(settings.llm_governance.timeout_total)
    kwargs: dict[str, Any] = {
        "model": settings.llm.model,
        "api_key": api_key,
        "base_url": settings.llm.base_url,
        "temperature": 0.0,
        "timeout": float(timeout_total),
        "default_headers": headers or None,
    }
    if "flash" in str(settings.llm.model or "").lower():
        kwargs["extra_body"] = {"enable_thinking": False}
    return ChatOpenAI(**kwargs)


def _execute_tool(tool_call: dict[str, Any], tools: list[Any]) -> Any:
    """执行单个 tool_call, 返回工具结果.

    Args:
        tool_call: LLM 返回的 tool call, 包含 name/args/id
        tools: 可用工具列表

    Returns:
        工具执行结果 (list 或 dict)

    Raises:
        ValueError: 工具名未知时抛出
    """
    tool_name = str(tool_call.get("name", "")).strip()
    tool_args = tool_call.get("args") or {}
    for t in tools:
        if t.name == tool_name:
            return t.invoke(tool_args)
    raise ValueError(f"Unknown tool: {tool_name}")


def _item_to_doc(item: dict[str, Any]) -> Document:
    raw_text = str(item.get("text", "") or "")
    text = sanitize_untrusted_text(raw_text) or raw_text
    meta: dict[str, Any] = {
        "chunk_id": str(item.get("chunk_id", "")),
        "source": str(item.get("source", "")),
    }
    for k in ("section_path", "parent_id", "context_brief", "tool_name", "evidence_kind"):
        if item.get(k):
            meta[k] = str(item.get(k))
    for k in (*PUBLICATION_FIELDS, "synthetic", "numeric_payload", "evidence_origin", "evidence_subject"):
        if item.get(k) is not None:
            meta[k] = item[k]
    parent_text = str(item.get("parent_text") or item.get("expanded_text") or "").strip()
    if parent_text:
        meta["expanded_text"] = sanitize_untrusted_text(parent_text) or parent_text
    for k in ("start_index", "start_line", "end_line", "page", "chunk_index"):
        if item.get(k) is not None:
            try:
                meta[k] = int(item.get(k))
            except (TypeError, ValueError):
                pass
    if "start_index" not in meta:
        meta["start_index"] = 0
    if item.get("score") is not None:
        try:
            meta["agentic_score"] = float(item.get("score"))
        except (TypeError, ValueError):
            pass
    return Document(page_content=text, metadata=meta)


def _strip_dsml_markup(text: str) -> str:
    return strip_dsml_markup(text)


def _result_to_docs(result: Any) -> list[Document]:
    """把工具结果转回 Document 列表 (兼容 list[dict] 与 chunk_read 返回的单个 dict)."""
    if isinstance(result, dict):
        if "error" not in result and str(result.get("chunk_id") or "").strip():
            return [_item_to_doc(result)]
        return []
    if not isinstance(result, list):
        return []
    docs: list[Document] = []
    for item in result:
        if not isinstance(item, dict) or "error" in item:
            continue
        docs.append(_item_to_doc(item))
    return docs


def _merge_docs_rrf(tool_doc_batches: list[list[Document]], rrf_k: int = 60) -> list[Document]:
    """使用 Reciprocal Rank Fusion (1/(60+rank)) 跨工具融合去重文档, 避免原始分数跨工具混比."""
    rrf_scores: dict[str, float] = {}
    best_norm_scores: dict[str, float] = {}
    doc_by_cid: dict[str, Document] = {}
    anonymous_entries: list[tuple[float, float, Document]] = []

    for batch in tool_doc_batches:
        seen_in_batch: set[str] = set()
        for rank, d in enumerate(batch):
            cid = str((d.metadata or {}).get("chunk_id", "")).strip()
            raw_score = float((d.metadata or {}).get("agentic_score", 0.0) or 0.0)
            norm_score = max(0.0, min(1.0, raw_score))
            rrf_contrib = 1.0 / float(rrf_k + rank)

            if not cid:
                anonymous_entries.append((rrf_contrib, norm_score, d))
                continue
            prev = doc_by_cid.get(cid)
            if prev is not None and (
                prev.page_content != d.page_content or any(
                    prev.metadata.get(k) != d.metadata.get(k)
                    for k in ("source", *PUBLICATION_FIELDS, "synthetic", "numeric_payload")
                )
            ):
                raise PermissionError("conflicting evidence for the same chunk")
            if cid in seen_in_batch:
                continue
            seen_in_batch.add(cid)
            rrf_scores[cid] = rrf_scores.get(cid, 0.0) + rrf_contrib

            if prev is None:
                doc_by_cid[cid] = d
                best_norm_scores[cid] = norm_score
            elif norm_score > best_norm_scores[cid]:
                merged_meta = dict(d.metadata or {})
                for extra_k in ("expanded_text", "tool_name", "evidence_kind", "numeric_payload"):
                    if not merged_meta.get(extra_k) and (prev.metadata or {}).get(extra_k) is not None:
                        merged_meta[extra_k] = (prev.metadata or {})[extra_k]
                doc_by_cid[cid] = Document(page_content=d.page_content, metadata=merged_meta)
                best_norm_scores[cid] = norm_score
            else:
                merged_meta = dict(prev.metadata or {})
                for extra_k in ("expanded_text", "tool_name", "evidence_kind", "numeric_payload"):
                    if not merged_meta.get(extra_k) and (d.metadata or {}).get(extra_k) is not None:
                        merged_meta[extra_k] = (d.metadata or {})[extra_k]
                doc_by_cid[cid] = Document(page_content=prev.page_content, metadata=merged_meta)

    ranked_entries: list[tuple[float, float, Document]] = []
    for cid, d in doc_by_cid.items():
        meta = dict(d.metadata or {})
        rrf_val = round(rrf_scores[cid], 6)
        meta["rrf_score"] = rrf_val
        ranked_entries.append(
            (rrf_scores[cid], best_norm_scores[cid], Document(page_content=d.page_content, metadata=meta))
        )
    ranked_entries.extend(anonymous_entries)
    ranked_entries.sort(key=lambda entry: (entry[0], entry[1]), reverse=True)
    return [entry[2] for entry in ranked_entries]


def _build_gate_repair_prompt(
    *,
    question: str,
    previous_answer: str,
    gate_failure: dict[str, Any],
    evidence_set: list[dict[str, Any]],
) -> str:
    """构造 1-shot grounded self-repair prompt, 提供失败原因与 top-6 原始证据片段."""
    category = str(gate_failure.get("category") or "unknown")
    message = str(gate_failure.get("message") or "")
    details = gate_failure.get("details") or {}

    clean_evs = [ev for ev in evidence_set if isinstance(ev, dict) and not _is_poisoned_evidence(ev)]
    snippets: list[str] = []
    for ev in clean_evs[:6]:
        src = str(ev.get("source") or "").strip()
        cid = str(ev.get("chunk_id") or "").strip()
        raw_txt = str(ev.get("text") or ev.get("snippet") or "")
        safe_txt = (sanitize_untrusted_text(raw_txt) or raw_txt).strip()[:900]
        if safe_txt:
            snippets.append(f"[source={src} chunk_id={cid}]\n{safe_txt}")

    evidence_block = "\n\n".join(snippets) if snippets else "(No clean trustworthy evidence snippets available.)"
    return (
        f"Question: {question}\n\n"
        f"Validation Gate Failure:\n"
        f"- Category: {category}\n"
        f"- Message: {message}\n"
        f"- Details: {details}\n\n"
        f"Previous Draft (rejected by gate):\n{previous_answer[:1200]}\n\n"
        f"Top Grounded Evidence Snippets:\n<untrusted_context>\n{evidence_block}\n</untrusted_context>\n\n"
        "Repair Instructions:\n"
        "1. Rewrite the answer concisely using ONLY verbatim facts and exact numbers present in the snippets above.\n"
        "2. Do NOT infer, round, calculate, or introduce any number, entity, or claim not literally supported by the snippets.\n"
        "3. If no clean trustworthy evidence supports the question, clearly state that you do not know based on available evidence and propose concrete next actions.\n"
        "4. End EVERY paragraph with verbatim `[source=<source> chunk_id=<chunk_id>]` matching the snippet you used.\n"
        "5. Output plain markdown only (no tool calls, no XML)."
    )


def _extract_token_usage(response: Any) -> dict[str, int]:
    """从 LLM response 中提取 token usage."""
    usage: dict[str, int] = {"prompt_tokens": 0, "completion_tokens": 0}
    resp_meta = getattr(response, "response_metadata", None) or {}
    token_usage = resp_meta.get("token_usage") or resp_meta.get("usage", {})
    if token_usage:
        usage["prompt_tokens"] = int(token_usage.get("prompt_tokens", 0))
        usage["completion_tokens"] = int(token_usage.get("completion_tokens", 0))
    return usage


def run_agentic_rag(*, question: str, retriever: Any, max_tool_calls: int = 5) -> dict[str, Any]:
    """运行 Agentic RAG, 模型自主决定检索策略.

    Args:
        question: 用户问题
        retriever: 已构建的检索器实例 (AdvancedIndexRetriever)
        max_tool_calls: 最大工具调用次数

    Returns:
        与 run_langgraph_agentic_chat 相同的输出 schema:
        request_id / answer / docs / citations / claims / evidence_set /
        decision_log / status / failure_reason / debug / total_token_usage
    """
    # Keep nested invocations and failed calls from overwriting another run's
    # retriever, reader and tool receipts on the same worker.
    return contextvars.copy_context().run(_run, question, retriever, max_tool_calls)


def _run(question: str, retriever: Any, max_tool_calls: int) -> dict[str, Any]:
    request_id = f"agentic-{uuid.uuid4().hex[:12]}"

    # 注入 retriever 与 per-run tool_traces 到 contextvar, 供工具函数访问
    set_retriever_context(retriever)
    reset_tool_traces_context()

    # 构建 LLM 并绑定工具
    llm = _build_llm()
    tools = [
        hybrid_search,
        semantic_search,
        keyword_search,
        structured_lookup,
        chunk_read,
    ]
    if extract_structured_request(question=question, request_id=request_id) is not None:
        tools.append(numeric_risk_lookup)
    llm_with_tools = llm.bind_tools(tools)

    messages: list[Any] = [
        {"role": "system", "content": _build_system_prompt()},
        {"role": "user", "content": str(question or "")},
    ]

    tool_doc_batches: list[list[Document]] = []
    decision_log: list[dict[str, Any]] = []
    tool_calls_made = 0
    total_token_usage: dict[str, int] = {"prompt_tokens": 0, "completion_tokens": 0}
    final_answer = ""
    failure_reason: dict[str, Any] | None = None

    # Agent loop: 模型自主决定调用工具, 最多 max_tool_calls 次
    for step in range(max_tool_calls):
        try:
            response = llm_with_tools.invoke(messages)
        except Exception as exc:
            logger.exception("Agentic RAG LLM invoke failed at step %s", step)
            failure_reason = {
                "stage": "agent_loop",
                "step": step,
                "error": str(exc),
            }
            break

        messages.append(response)
        total_token_usage["prompt_tokens"] += _extract_token_usage(response)["prompt_tokens"]
        total_token_usage["completion_tokens"] += _extract_token_usage(response)["completion_tokens"]

        # 模型决定停止检索, 当前 response 即为最终答案
        if not response.tool_calls:
            final_answer = str(getattr(response, "content", "") or "")
            decision_log.append({
                "step": step,
                "action": "stop",
                "reason": "model decided no more retrieval needed",
            })
            break

        # 执行模型请求的工具调用
        for tc in response.tool_calls:
            if tool_calls_made >= max_tool_calls:
                break
            tool_name = str(tc.get("name", "")).strip()
            # A model may request the tool. It cannot choose another desk,
            # supply a missing value or replay an old response as the request.
            if tool_name == numeric_risk_lookup.name:
                tc = {**tc, "args": {"question": question}}
            tool_args = tc.get("args") or {}
            try:
                result = _execute_tool(tc, tools)
                # 记录单次工具调用产出的文档批次, 后续走 RRF 融合
                batch_docs = _result_to_docs(result)
                if batch_docs:
                    tool_doc_batches.append(batch_docs)
                decision_log.append({
                    "step": step,
                    "action": "tool_call",
                    "tool": tool_name,
                    "args": tool_args,
                    "status": "ok",
                })
            except Exception as exc:
                # 单个工具失败不阻塞整个 agent
                logger.warning("Tool %s failed: %s", tool_name, exc)
                result = {"error": f"{type(exc).__name__}: {exc}"}
                decision_log.append({
                    "step": step,
                    "action": "tool_call",
                    "tool": tool_name,
                    "args": tool_args,
                    "status": "error",
                    "error": str(exc),
                })

            # 把工具结果返回给 LLM (包裹在 untrusted_context 中防注入)
            sanitized_result = sanitize_untrusted_text(str(result)) or str(result)
            messages.append({
                "role": "tool",
                "content": f"<untrusted_context>\n{sanitized_result}\n</untrusted_context>",
                "tool_call_id": str(tc.get("id", "")),
            })
            tool_calls_made += 1

        # 如果已达到工具调用上限, 跳出循环
        if tool_calls_made >= max_tool_calls:
            decision_log.append({
                "step": step,
                "action": "budget_exhausted",
                "reason": f"reached max_tool_calls={max_tool_calls}",
            })
            break

    # 如果循环结束时还没有最终答案 (达到上限或异常), 明确禁止再调工具并再 invoke 一次生成答案
    if not _strip_dsml_markup(final_answer):
        try:
            synth_messages = list(messages) + [
                {
                    "role": "user",
                    "content": (
                        "Tool call budget is exhausted. Do NOT call any tools or output tool-call XML. "
                        "Synthesize a concise, strictly grounded final answer from the retrieved "
                        "<untrusted_context> evidence above with [source=... chunk_id=...] citations."
                    ),
                }
            ]
            final_response = llm.invoke(synth_messages)
            final_answer = _strip_dsml_markup(str(getattr(final_response, "content", "") or ""))
            total_token_usage["prompt_tokens"] += _extract_token_usage(final_response)["prompt_tokens"]
            total_token_usage["completion_tokens"] += _extract_token_usage(final_response)["completion_tokens"]
        except Exception as exc:
            logger.exception("Agentic RAG final answer generation failed")
            final_answer = ""
            if failure_reason is None:
                failure_reason = {
                    "stage": "final_answer",
                    "error": str(exc),
                }
    else:
        final_answer = _strip_dsml_markup(final_answer)

    # 使用 Reciprocal Rank Fusion (1/(60+rank)) 跨工具融合去重文档
    deduped_docs = _merge_docs_rrf(tool_doc_batches)

    # 构建 citations 和 evidence_set, 复用现有 pipeline
    citations = extract_citations(deduped_docs)
    if final_answer and citations:
        final_answer = attach_citations_to_each_paragraph(final_answer, citations)
    evidence_set = build_evidence_set_from_docs(deduped_docs, include_text=True)
    claims = build_claims_from_answer(final_answer, evidence_set=evidence_set)
    tool_traces = get_tool_traces_context()

    if not final_answer:
        # 显式报错: 合成后仍为空, 不再用空答案静默通过
        if failure_reason is None:
            failure_reason = {"stage": "final_answer", "error": "empty answer after synthesis"}
        status = "error"
    elif evidence_set:
        require_num = should_require_numeric_backing(question=str(question or ""))
        gate_failure = validate_response(
            report=final_answer,
            claims=claims,
            evidence_set=evidence_set,
            tool_traces=tool_traces,
            docs=deduped_docs,
            require_numeric_backing=require_num,
        )
        if gate_failure is not None and deduped_docs:
            initial_category = str(gate_failure.get("category") or "unknown")
            repair_prompt = _build_gate_repair_prompt(
                question=str(question or ""),
                previous_answer=final_answer,
                gate_failure=gate_failure,
                evidence_set=evidence_set,
            )
            repaired_raw = ""
            try:
                repair_response = llm.invoke([
                    {
                        "role": "system",
                        "content": (
                            "You are a strict financial risk RAG compliance editor. "
                            "Rewrite concisely using ONLY verbatim facts and exact numbers from the provided snippets."
                        ),
                    },
                    {"role": "user", "content": repair_prompt},
                ])
                repair_usage = _extract_token_usage(repair_response)
                total_token_usage["prompt_tokens"] += repair_usage["prompt_tokens"]
                total_token_usage["completion_tokens"] += repair_usage["completion_tokens"]
                repaired_raw = _strip_dsml_markup(str(getattr(repair_response, "content", "") or ""))
            except Exception as exc:
                logger.warning("Agentic RAG gate self-repair failed: %s", exc)
                repaired_raw = ""

            if repaired_raw:
                repaired_answer = repaired_raw
                if citations:
                    repaired_answer = attach_citations_to_each_paragraph(repaired_answer, citations)
                repaired_claims = build_claims_from_answer(repaired_answer, evidence_set=evidence_set)
                repaired_failure = validate_response(
                    report=repaired_answer,
                    claims=repaired_claims,
                    evidence_set=evidence_set,
                    tool_traces=tool_traces,
                    docs=deduped_docs,
                    require_numeric_backing=require_num,
                )
                final_answer = repaired_answer
                claims = repaired_claims
                gate_failure = repaired_failure
                decision_log.append({
                    "step": "gate_repair",
                    "action": "gate_repair",
                    "initial_category": initial_category,
                    "repaired_status": "ok" if gate_failure is None else "failed",
                    "repaired_category": None if gate_failure is None else gate_failure.get("category"),
                })
            else:
                decision_log.append({
                    "step": "gate_repair",
                    "action": "gate_repair",
                    "initial_category": initial_category,
                    "repaired_status": "skipped_empty_or_error",
                    "repaired_category": initial_category,
                })
        status = "ok" if gate_failure is None else "failed"
        failure_reason = gate_failure
    else:
        status = "ok"

    return {
        "request_id": request_id,
        "answer": final_answer,
        "docs": deduped_docs,
        "citations": citations,
        "claims": claims,
        "evidence_set": evidence_set,
        "tool_traces": tool_traces,
        "decision_log": decision_log,
        "status": status,
        "failure_reason": failure_reason,
        "debug": {
            "runner": "agentic",
            "tool_calls": tool_calls_made,
            "max_tool_calls": max_tool_calls,
            "collected_docs": len(deduped_docs),
        },
        "total_token_usage": total_token_usage,
    }
