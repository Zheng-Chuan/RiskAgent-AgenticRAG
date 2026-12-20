"""Read reviewed PDF excerpts from trusted RiskData releases at citation time."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

from langchain_core.documents import Document

if TYPE_CHECKING:
    from .source_definitions import SourceReader


@dataclass(frozen=True)
class Release:
    """Pin from the trusted ingestion job, never from model or caller text."""

    source: str
    publisher: str
    version: int
    content_hash: str
    review_id: str


def reviewed_documents(registry: SourceReader, reader: str, pin: Release) -> list[Document]:
    """Resolve the live release. A stale or malformed release yields no citations."""
    try:
        record = registry.resolve(pin.source, reader)
    except PermissionError:
        return []
    if (
        record.get("excerpts_only") is not True
        or record.get("document_id") != pin.source
        or record.get("publisher") != pin.publisher
        or type(record.get("document_version")) is not int
        or record.get("document_version") != pin.version
        or record.get("content_hash") != pin.content_hash
        or not re.fullmatch(r"[0-9a-f]{64}", pin.content_hash)
        or not pin.review_id.strip()
        or not isinstance(record.get("blocks"), list)
    ):
        return []
    docs = []
    last = (0, 0)
    for i, block in enumerate(record["blocks"]):
        if not isinstance(block, dict):
            return []
        text = block.get("text")
        page, start, end = (block.get(k) for k in ("page", "start", "end"))
        if (
            block.get("review_id") != pin.review_id
            or not isinstance(text, str)
            or not text.strip()
            or "\ufffd" in text
            or "\0" in text
            or any(type(v) is not int for v in (page, start, end))
            or page < 1
            or start < 0
            or (page, start) < last
            or end - start != len(text)
            or hashlib.sha256(text.encode()).hexdigest() != block.get("span_sha256")
        ):
            return []
        last = (page, end)
        parent = f"{pin.source}@{pin.version}:P{page}"
        docs.append(
            Document(
                page_content=text,
                metadata={
                    "source": pin.source,
                    "publisher": pin.publisher,
                    "document_version": pin.version,
                    "content_hash": pin.content_hash,
                    "review_id": pin.review_id,
                    "page": page,
                    "start": start,
                    "start_index": start,
                    "end": end,
                    "span_sha256": block["span_sha256"],
                    "effective_from": record["effective_from"],
                    "chunk_id": f"{parent}:{start}-{end}",
                    "chunk_type": "text",
                    "chunk_index": i,
                    "indexing_sources": ["riskdata_excerpt"],
                },
            )
        )
    return docs


def citation_current(doc: Document, registry: SourceReader, reader: str, pin: Release) -> bool:
    """Re-read before delivery. Never use an indexed copy to authorize itself."""
    return any(
        item.page_content == doc.page_content and item.metadata == doc.metadata
        for item in reviewed_documents(registry, reader, pin)
    )


def exact_reviewed_answer(
    question: str, registry: SourceReader, reader: str, pin: Release
) -> str | None:
    """Offline exact lookup only. Never stitch separate excerpts or invoke a model."""
    from riskagent_agenticrag.rag.agentic_primitives import (
        attach_citations_to_each_paragraph,
        build_claims_from_answer,
        build_evidence_set_from_docs,
    )
    from riskagent_agenticrag.tenor_matrix import exact_answer
    from riskagent_agenticrag.validators.gates import evidence_gate

    docs = reviewed_documents(registry, reader, pin)
    if len(docs) != 1:
        return None
    answer = exact_answer(question, [docs[0].page_content])
    if not answer:
        return None
    evidence = build_evidence_set_from_docs(docs, include_text=True)
    answer = attach_citations_to_each_paragraph(answer, evidence)
    claims = build_claims_from_answer(answer, evidence_set=evidence)
    if not claims or evidence_gate(claims, evidence) is not None:
        return None
    return answer if citation_current(docs[0], registry, reader, pin) else None
