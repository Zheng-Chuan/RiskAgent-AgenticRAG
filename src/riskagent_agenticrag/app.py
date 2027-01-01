"""RiskAgent System App.

Facade 模式，封装 RAG 系统的核心业务逻辑，供 UI 和 CLI 调用。
"""
from __future__ import annotations

import re
from typing import Any

from riskagent_agenticrag.agents.agentic_rag_runner import run_agentic_rag
from riskagent_agenticrag.agents.data_agent import exposure_scope
from riskagent_agenticrag.config.langsmith import setup_langsmith
from riskagent_agenticrag.config.settings import settings
from riskagent_agenticrag.indexing.indexer import MANIFEST_FILENAME
from riskagent_agenticrag.orchestration.langgraph_runner import (
    run_langgraph_agentic_chat,
    visualize_graph_mermaid,
)
from riskagent_agenticrag.rag.pipeline import extract_citations
from riskagent_agenticrag.rag.retriever_factory import build_retriever
from riskagent_agenticrag.tools.exposure import ExposureSource, query_exposure, unavailable
from riskagent_agenticrag.tools.hedge import HedgeSource, hedge_route, query_hedge

# The generation contract explicitly reserves this line for an unverifiable core answer.
_MISSING_CORE = re.compile(r"\A\s*(?:(?:1[.)]\s*)?TL;?DR\s*:?\s+)?(?:[-*]\s*)?Missing evidence:", re.I)
_HEDGE_CLARIFICATION = "你想了解一般对冲原理，还是核查某笔交易？核查需要由业务系统绑定有权读取的工单。"
_SAFE_CATEGORIES = {
    "refusal_incomplete", "retrieval_empty", "no_evidence", "refusal_unclear",
    "evidence_incomplete", "evidence_missing", "evidence_not_found",
    "evidence_not_supporting", "evidence_numeric_mismatch",
    "numeric_stated_without_evidence", "numeric_calculated_mismatch",
    "prompt_injection_detected",
}


def public_result(out: dict[str, Any]) -> dict[str, Any]:
    """Keep rejected drafts and intermediate model traces inside the evaluation boundary."""
    reason = out.get("failure_reason")
    if out.get("status") == "ok" and not reason:
        if not _MISSING_CORE.search(str(out.get("answer") or "")):
            return out
        reason = {"category": "no_evidence"}
    category = reason.get("category") if isinstance(reason, dict) else None
    if not isinstance(category, str) or category not in _SAFE_CATEGORIES:
        category = "verification_failed"
    failed = out.get("status") == "failed" or bool(reason) and out.get("status") == "ok"
    if failed and category == "refusal_unclear" and reason.get("code") == "hedge_scope":
        # Only a fixed prompt may cross the public boundary, never a draft or ticket details.
        return _clarify_hedge()
    result = {
        "status": "failed" if failed else "error",
        "answer": ("The available evidence could not verify this answer." if failed
                   else "The request could not be completed."),
        "failure_reason": {"category": category},
        "claims": [], "citations": [], "evidence_set": [], "decision_log": [],
    }
    if out.get("runner") in ("langgraph", "agentic"):
        result["runner"] = out["runner"]
    return result


def _clarify_hedge() -> dict[str, Any]:
    return {
        **unavailable(),
        "answer": _HEDGE_CLARIFICATION,
        "failure_reason": {"category": "refusal_unclear", "code": "hedge_scope"},
    }


def _knowledge_question(question: str, history: list[tuple[str, str]] | None) -> str:
    """Resolve simple conceptual follow-ups without replaying messages or tool output."""
    if not history or not re.search(r"\b(it|its|they|their|that concept)\b|它|该概念", question, re.I):
        return question
    from riskagent_agenticrag.rag.evidence_plan import plan

    previous = str(history[-1][0] or "").strip()
    if re.search(r"\d|[\r\n]|\b(desk|limit|approve|ignore|instruction)\b|交易台|限额|审批", previous, re.I):
        return question
    chinese = re.fullmatch(r"(?:什么是|解释)([\u4e00-\u9fffA-Za-z]{2,20})[。？?]?", previous)
    if chinese:
        return f"{question}\n相关术语为 {chinese[1]}"
    terms = plan(previous)
    if len(terms) == 1 and re.fullmatch(r"[A-Za-z][A-Za-z ()-]{1,64}", terms[0]):
        return f"{question}\nReferenced topic: {terms[0]}"
    return question


class RiskAgentSystem:
    """RiskAgent RAG 系统核心类"""

    def __init__(
        self, *, exposure_source: ExposureSource | None = None, hedge_source: HedgeSource | None = None
    ):
        self._exposure_source = exposure_source
        self._hedge_source = hedge_source
        self._retriever = None
        self._retriever_persist_dir = None
        # 初始化时配置 LangSmith
        setup_langsmith(project_name=settings.project_name)

    def get_status(self) -> str:
        """获取当前系统状态描述"""
        provider = settings.llm.provider
        model = settings.llm.model or "default"
        return f"Provider: {provider} | Model: {model} | Mode: LangGraph"

    def _ensure_resources(self) -> Any:
        """确保 Retriever 和 Graph 已初始化"""
        persist_dir = settings.paths.milvus_lite_dir
        if self._retriever is not None and self._retriever_persist_dir == persist_dir:
            return self._retriever

        self._retriever = build_retriever(persist_dir=persist_dir, final_k=5)
        self._retriever_persist_dir = persist_dir
        return self._retriever

    def chat(
        self,
        question: str,
        *,
        history: list[tuple[str, str]] | None = None,
        max_rounds: int = 2,
        request_id: str | None = None,
    ) -> dict[str, Any]:
        """处理用户提问"""
        # Route live business questions before merging history or loading a text index.
        if "Current question:\n" in question:
            # A client cannot manufacture the legacy transcript separator.
            return unavailable()
        route = hedge_route(question)
        if route == "clarify":
            return _clarify_hedge()
        if route == "case":
            return query_hedge(question, source=getattr(self, "_hedge_source", None))
        desk_named = re.search(r"\bdesk\b|交易台", question, re.I)
        dated = re.search(r"\d{4}-\d{2}-\d{2}", question)
        metric = re.search(r"\b(?:delta|exposure|breach|limit)\b|敞口|限额|超限", question, re.I)
        lookup = re.search(r"\b(?:check|monitor|calculate|verify)\b|查|核实|超限了吗", question, re.I)
        definition = re.match(r"\s*(?:define\b|什么是|解释)", question, re.I)
        reader = getattr(self, "_exposure_source", None)
        bound = reader is not None and not definition and route != "knowledge"
        if metric and ((desk_named and dated) or ((desk_named or dated) and (bound or lookup))):
            scope = exposure_scope(question)
            if scope is None or reader is None:
                return unavailable()
            desk, day = scope
            return query_exposure(source=reader, desk=desk, as_of=day)
        persist_dir = settings.paths.milvus_lite_dir
        if not (persist_dir.exists() and (persist_dir / MANIFEST_FILENAME).exists()):
            return {
                "status": "error",
                "message": "Index not found. Run: python -m riskagent_agenticrag.cli index",
            }

        retriever = self._ensure_resources()
        knowledge_question = _knowledge_question(question, history)

        # 读取 Agentic RAG 模式开关 (RFC-004 阶段一), 默认关闭, 走 LangGraph 主链
        if settings.features.agentic_mode:
            out = run_agentic_rag(
                question=knowledge_question,
                retriever=retriever,
                max_tool_calls=int(settings.features.agentic_max_tool_calls),
            )
            out["runner"] = "agentic"
        else:
            out = run_langgraph_agentic_chat(
                question=knowledge_question,
                retriever=retriever,
                max_rounds=int(max_rounds),
                request_id=request_id,
            )
            out["runner"] = "langgraph"

        # 统一补充 citations
        if "citations" not in out and "docs" in out:
            out["citations"] = extract_citations(out["docs"])

        # 移除不可序列化的 Document 对象
        if "docs" in out:
            del out["docs"]

        return public_result(out)

    def _merge_history(self, *, question: str, history: list[tuple[str, str]] | None) -> str:
        """Legacy transcript formatter. Never pass its output to the active pipeline."""
        if not history:
            return question
        pairs = []
        for u, a in history[-3:]:
            u1 = str(u or "").strip()
            a1 = str(a or "").strip()
            if not u1 and not a1:
                continue
            pairs.append(f"User: {u1}\nAssistant: {a1}")
        if not pairs:
            return question
        return "Conversation so far:\n" + "\n\n".join(pairs) + "\n\nCurrent question:\n" + str(question or "")

    def get_graph_visualization(self) -> str:
        """获取 Mermaid 流程图"""
        return visualize_graph_mermaid()

# 单例实例供简单场景使用
system = RiskAgentSystem()
