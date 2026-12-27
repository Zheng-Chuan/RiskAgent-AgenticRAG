"""Identity checks for companions drawn from an already authorized passage set."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable

    from langchain_core.documents import Document


PUBLICATION_FIELDS = ("document_version", "snapshot_id", "content_hash", "publisher")


def parent_matches(child: Document, parent: Document) -> bool:
    """Legacy local parents may only carry a parent ID. Never mix editions."""
    if any(parent.metadata.get(k) != child.metadata.get(k) for k in PUBLICATION_FIELDS):
        return False
    source = parent.metadata.get("source")
    if not source:
        return all(child.metadata.get(k) is None for k in PUBLICATION_FIELDS)
    return source == child.metadata.get("source")


def same_scope(anchor: Document, other: Document, *, page: bool = False) -> bool:
    """Do not join versioned and unversioned passages, even with a matching filename."""
    fields = ("source", "parent_id", *PUBLICATION_FIELDS)
    if page:
        fields += ("page",)
    return bool(anchor.metadata.get("source")) and all(
        anchor.metadata.get(key) == other.metadata.get(key) for key in fields
    )


def source_position(anchor: Document, passages: Iterable[Document]) -> int | None:
    """Resolve an omitted dense ordinal only from one byte-identical sparse anchor."""
    meta = anchor.metadata
    if not all(meta.get(key) for key in ("source", "parent_id", "chunk_id")):
        return None
    rows = [
        d
        for d in passages
        if d.metadata.get("chunk_id") == meta["chunk_id"] and same_scope(anchor, d)
    ]
    if len(rows) != 1 or rows[0].page_content != anchor.page_content:
        return None
    position = rows[0].metadata.get("chunk_index")
    if type(position) is not int or position < 0:
        return None
    projected = meta.get("chunk_index", position)
    return position if type(projected) is int and position == projected else None
