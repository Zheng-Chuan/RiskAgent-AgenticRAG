"""RAG pipeline.

这个模块提供对外稳定的数据结构化输出
目前保留 citations 提取作为对外 contract
"""

from __future__ import annotations

from hashlib import sha256
from typing import Any

from langchain_core.documents import Document


def extract_citations(docs: list[Document]) -> list[dict[str, Any]]:
    # citations 是一个最小可展示结构.
    # UI 会将其渲染为 markdown 列表.
    # 技术难点: citations 字段一旦对外展示, 就会变成对外 contract.
    # 业务不清晰点: 什么算有效 citations.
    # - 只要能定位 source + chunk_id 就算, 还是要包含 section path, page, score.
    # - 未来还需要定义引用覆盖率, 作为 Week 2 的核心指标.
    citations: list[dict[str, Any]] = []
    from riskagent_agenticrag.llm.generate import evidence_windows

    for d, _, raw_text in evidence_windows(docs):
        meta = d.metadata or {}
        item: dict[str, Any] = {
            "source": str(meta.get("source", "")),
            "chunk_id": str(meta.get("chunk_id", "")),
        }
        if "start_index" in meta:
            try:
                item["start_index"] = int(meta.get("start_index"))
            except Exception:
                pass
        if meta.get("section_path"):
            item["section_path"] = str(meta.get("section_path"))
        if meta.get("page"):
            try:
                item["page"] = int(meta.get("page"))
            except Exception:
                pass
        if meta.get("start_line") is not None:
            try:
                item["start_line"] = int(meta.get("start_line"))
            except Exception:
                pass
        if meta.get("end_line") is not None:
            try:
                item["end_line"] = int(meta.get("end_line"))
            except Exception:
                pass
        if raw_text:
            item["snippet"] = raw_text[:300]
            # Keep the short preview contract. The full bounded, sanitized
            # quote is eligible for a locator only if the raw child contains
            # it verbatim exactly once. Offsets are Unicode code points in
            # the indexed chunk, not byte offsets in a PDF or parent page.
            content = d.page_content
            start = content.find(raw_text)
            if item["chunk_id"] and start >= 0 and content.find(raw_text, start + 1) < 0:
                item["quote"] = raw_text
                item["chunk_span"] = [start, start + len(raw_text)]
                item["chunk_sha256"] = sha256(content.encode("utf-8")).hexdigest()
                if meta.get("evidence_kind"):
                    item["evidence_kind"] = str(meta["evidence_kind"])
        for field in ("document_version", "snapshot_id", "content_hash", "publisher"):
            if field in meta:
                item[field] = meta[field]
        citations.append(item)
    return citations
