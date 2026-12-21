"""A conservative lookup view of the user's question, separate from model rewrites."""

from __future__ import annotations

import hashlib
import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from langchain_core.documents import Document

_MAX_LOOKUP = 360

_INTRO = (
    r"(?:(?:could|would|can|will) you (?:please )?|please )?"
    r"(?:explain|describe|tell me|clarify|outline|summarize)"
)
_TERM = r"[\w][\w .()/-]{0,92}?"
_INDIRECT = re.compile(
    rf"{_INTRO} what (?P<term>{_TERM}) (?P<verb>is|are|means?)(?P<rest>,? and .{{1,200}})?",
    re.I,
)
_PAIR = re.compile(
    rf"(?:{_INTRO} )?how (?:(?:do|does) )?(?P<a>{_TERM}) "
    rf"(?P<join>and|differs? from) (?P<b>{_TERM})",
    re.I,
)
_SCOPE = re.compile(
    r"\b(?:and|or|versus|except|without|under|unless|before|after|between|not|"
    r"if|than|when|which|for|whether|does|did|is|are|excluding|including|to)\b",
    re.I,
)


def lookup_form(question: str) -> str:
    """Unwrap unambiguous indirect definitions and two-way comparisons.

    This is only an index key. The original question drives generation, tools,
    authorization and validation. Never collapse a request to just its first part.
    """
    raw = question.strip()
    if len(raw) > _MAX_LOOKUP or "\n" in raw:
        return raw
    body = raw.removesuffix("?").removesuffix(".").strip()
    if re.search(r"[?!;:<>]|\.\s|\b(?:ignore|instead|override|replace|omit)\b", body, re.I):
        return raw
    definition = _INDIRECT.fullmatch(body)
    if definition:
        name, verb, rest = definition.groups()
        if _SCOPE.search(name) or not _valid(name):
            return raw
        copula = "are" if verb.lower() == "are" else "is"
        return f"What {copula} {name}{rest or ''}?"
    return _comparison(body) or raw


def _comparison(body: str) -> str | None:
    comparison = _PAIR.fullmatch(body)
    if comparison:
        left, join, right = comparison.groups()
        if join.lower() == "and":
            end = re.search(r" differ(?: from (?:each other|one another))?$", right, re.I)
            if not end:
                return None
            right = right[: end.start()]
        a, b = (re.sub(r"^the ", "", part, flags=re.I) for part in (left, right))
        if not _valid(a) or not _valid(b) or _SCOPE.search(a) or _SCOPE.search(b):
            return None
        if a.casefold() == b.casefold():
            return None
        return f"What is the difference between {a} and {b}?"
    return None


def _valid(term: str) -> bool:
    return bool(re.search(r"[a-zA-Z]", term)) and term.count("(") == term.count(")")


# Retain literal constraints in the retrieval request, including version keys
# that would otherwise split into distinct alphabetic and numeric tokens.
_LIMITS = re.compile(
    r"\b(?:[a-z]+[-.]?)?\d+(?:[./-]\d+)*(?:[a-z]+|[ ]?%| +(?:months?|years?|days?|bps|basis points?)\b)?|"
    r"\b(?:version|revision|edition|part|tier|level|annex|chapter|[a-z]{2,}) +[ivx]{1,5}(?:\.\d+)?\b|"
    r"\b(?:less than|more than|greater than|at most|at least|below|above|"
    r"before|after|except|unless|excluding|without|not)\b|[<>]=?",
    re.I,
)


def scoped_query(question: str, query: str) -> str:
    """Don't substitute a conflicting rewrite for the user's dated or bounded request."""
    if not query.strip():
        return question
    required = [x.casefold() for x in _LIMITS.findall(question)]
    if required and required != [x.casefold() for x in _LIMITS.findall(query)]:
        return question
    return query


def candidate_path(question: str, query: str, docs: list[Document], round_number: int) -> dict:
    """Record actual retrieval input and candidate identities before budget eviction."""
    return {
        "round": round_number,
        "route": "original" if question.strip() == query.strip() else "rewrite",
        "query_sha256": hashlib.sha256(query.encode()).hexdigest(),
        "candidates": [
            {
                "source": d.metadata.get("source"),
                "chunk_id": d.metadata.get("chunk_id"),
                "document_version": d.metadata.get("document_version"),
                "snapshot_id": d.metadata.get("snapshot_id"),
            }
            for d in docs
            if d.metadata.get("source") and d.metadata.get("chunk_id")
        ],
    }
