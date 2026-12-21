"""Bind a document-level reporting date to a detached table without trusting cell values."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

from riskagent_agenticrag.rag.passage_scope import same_scope, source_position

if TYPE_CHECKING:
    from collections.abc import Iterable

    from langchain_core.documents import Document

_TITLE_LIMIT = 200
_MIN_HEADER_FIELDS = 2
_YEAR = re.compile(r"\b(?:19|20)\d{2}\b")
_TABLE = re.compile(r"(?im)^[ \t]*table[ \t]+([a-z0-9]+(?:[.-]\d+)*)[ \t]*(?:[:.\-–—][ \t]*|\r?\n)")
_PERIOD = re.compile(
    r"\b(?:as (?:at|of)|for (?:the )?(?:year|period|quarter)|"
    r"(?:period|year|quarter) end(?:ing|ed)?|dated|in)\b",
    re.I,
)
_DATE_UNIT = re.compile(
    r"\b(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|"
    r"aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?|q[1-4])\b",
    re.I,
)


def _flat(text: str) -> str:
    return " ".join(text.casefold().split())


def _caption(text: str, signature: str) -> list[tuple[str, str]]:
    """A bounded title must immediately precede the matching headers and complete row."""
    result = []
    for marker in _TABLE.finditer(text):
        block = text[marker.end() : marker.end() + len(signature) * 3 + _TITLE_LIMIT]
        matched = re.search(
            r"(?<!\S)" + r"\s+".join(map(re.escape, signature.split())) + r"[ \t]*(?=\r?\n|$)",
            block,
            flags=re.I,
        )
        if not matched:
            continue
        title = _flat(block[: matched.start()])
        if not 1 <= len(title) <= _TITLE_LIMIT or re.search(
            r"\b(?:table|see|source|figure|note)\b|https?://", title
        ):
            continue
        result.append((marker[1].casefold(), title))
    return result


def _same_precision(question: str, title: str) -> bool:
    """Reject finer dates when only a coarser period was verified."""
    # Purely numeric dates need a locale-aware parser, not a year-only fallback.
    if re.search(r"\d{1,4}[-/]\d{1,2}[-/]\d{1,4}", question):
        return False

    def qualifiers(text: str) -> set[str]:
        qualifiers = set()
        for marker in _DATE_UNIT.finditer(text):
            left = re.search(
                r"\b(\d{1,2}|end|early|mid|late|start)[\s-]+$", text[: marker.start()], re.I
            )
            right = re.match(r"\s+(\d{1,2})\b", text[marker.end() :])
            qualifiers.update(x[1].casefold() for x in (left, right) if x)
        return qualifiers

    request = qualifiers(question)
    return not request or request == qualifiers(title)


def _matches_period(question: str, caption: tuple[str, str]) -> bool:
    number, title = caption
    years = _YEAR.findall(question)
    if len(set(years)) != 1:
        return False
    year = years[0]
    requested = re.findall(r"\btable\s+([a-z]|\d+(?:[.-]\d+)*)\b", question.lower())
    if requested and set(requested) != {number}:
        return False
    if _YEAR.findall(title) != [year] or not _PERIOD.search(title[: title.index(year)]):
        return False
    dates = {token.lower()[:3] for token in _DATE_UNIT.findall(question)}
    actual = {token.lower()[:3] for token in _DATE_UNIT.findall(title)}
    if dates and (len(dates) != 1 or dates != actual):
        return False
    return title.rstrip(".:").endswith(year) and _same_precision(question, title)


def dated_caption(
    question: str,
    table: Document,
    cells: list[list[str]],
    anchor: Document | None,
    passages: Iterable[Document],
) -> bool:
    """Require one uniquely bound reporting caption from the same physical page."""
    if (
        anchor is None
        or not same_scope(anchor, table, page=True)
        or not anchor.metadata.get("parent_id")
        or type(anchor.metadata.get("page")) is not int
    ):
        return False
    headers = [cell for cell in cells[0] if cell]
    rows = [
        [cell for cell in row if cell]
        for row in cells[1:]
        if any(re.search(r"\w", cell) for cell in row)
    ]
    if len(headers) < _MIN_HEADER_FIELDS or not rows or len(rows[0]) < len(headers):
        return False
    signature = _flat(" ".join([*headers, *rows[0]]))
    peers = [d for d in passages if same_scope(anchor, d, page=True)]
    if source_position(anchor, peers) is None:
        return False
    captions = _caption(anchor.page_content, signature)
    if len(captions) != 1 or sum(len(_caption(d.page_content, signature)) for d in peers) != 1:
        return False
    if not _matches_period(question, captions[0]):
        return False
    # Reject captions hidden by parent expansion or the per-passage limit.
    visible = str(anchor.metadata.get("expanded_text") or anchor.page_content)[:900]
    return _caption(visible, signature) == captions
