"""Opt-in definition lookup over a caller-authorized RiskData snapshot."""

from __future__ import annotations

import re
from typing import Any, Protocol

from langchain_core.documents import Document


class SourceReader(Protocol):
    def resolve(self, doc: str, reader: str) -> dict[str, Any]: ...


def definition_candidate(
    question: str, sources: list[str], registry: SourceReader, reader: str
) -> Document | None:
    """An exact, unique definition candidate, never an automatic answer or permission grant.

    Callers supply the authenticated service identity and approved source list,
    never user-selected access scopes. This linear lookup is for offline review.
    """
    match = re.fullmatch(
        r"(?:what is|define)\s+([a-z]+(?:[ -][a-z]+){1,4})[?.]?", question.strip(), re.I
    )
    if not match:
        return None
    phrase = re.compile(
        r"^(?:in [a-z -]+, )?" + re.escape(match[1]) + r"\s+(?:is|means|refers to)\s+\S", re.I
    )
    candidates = []
    for source in dict.fromkeys(sources):
        try:
            record = registry.resolve(source, reader)
        except PermissionError:
            continue
        if record["document_id"] != source:
            raise ValueError("source identity mismatch")
        for index, block in enumerate(record["blocks"]):
            if not phrase.search(block["text"]) or "line" not in block:
                continue
            if candidates:
                return None
            version = record["document_version"]
            line = block["line"]
            candidates.append(
                Document(
                    page_content=block["text"],
                    metadata={
                        "source": source,
                        "document_version": version,
                        "content_hash": record["content_hash"],
                        "publisher": record["publisher"],
                        "effective_from": record["effective_from"],
                        "chunk_id": f"{source}@{version}:L{line}",
                        "chunk_index": index,
                        "start_line": line,
                        "end_line": line,
                        "chunk_type": "text",
                        "indexing_sources": ["riskdata_definition"],
                    },
                )
            )
    return candidates[0] if candidates else None
