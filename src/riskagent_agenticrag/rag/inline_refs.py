"""Separate source identifiers from facts only after request-local attribution."""
from __future__ import annotations

import re

REFERENCE = re.compile(
    r"(?:[（(][ \t]*(?:source|来源)[ \t]*[:：=][ \t]*([^()（）\n]+)[）)]"
    r"|\[[ \t]*source[ \t]*=[ \t]*([^\[\]\n]+)\])", re.I,
)
_PAIR = re.compile(r"(.+?)(?:[ \t]*[,，][ \t]*|[ \t]+)chunk_id[ \t]*[=:：][ \t]*(\S+)", re.I)
_LOCATOR = re.compile(r"([^,，]+)[,，]\s*chunk\s+([\w-]+)(?:[,，]\s*para\.?\s+(\d+(?:\.\d+)*))?", re.I)


def _matches(body: str, evidence: list[dict]) -> list[str] | None:
    pair = _PAIR.fullmatch(body)
    locator = _LOCATOR.fullmatch(body)
    if not (pair or locator) and re.search(r"[,，]", body) and not re.search(r"\bchunk(?:_id)?\b", body, re.I):
        # Keep ordinary bibliographic prose and its numbers in the fact.
        return None
    matches = []
    for item in evidence:
        if not isinstance(item, dict) or not item.get("evidence_id"):
            continue
        source = str(item.get("source") or "").strip()
        chunk = str(item.get("chunk_id") or "").strip()
        if not source or not chunk:
            continue
        if pair:
            if (source, chunk) != (pair[1].strip(), pair[2]):
                continue
        elif locator:
            name, suffix, paragraph = locator.groups()
            if source.rsplit("/", 1)[-1] != name or chunk != f"{name}:{suffix}":
                continue
            text = str(item.get("text") or item.get("snippet") or "")
            if paragraph and not re.search(rf"(?<![\d.]){re.escape(paragraph)}(?!\d|\.\d)", text):
                continue
        elif chunk != body:
            continue
        matches.append(str(item["evidence_id"]))
    return matches


def resolve(text: str, evidence: list[dict]) -> tuple[str, list[str] | None]:
    """None means no explicit citation. An empty list means invalid attribution."""
    ids: list[str] = []
    parts = []
    start = 0
    for match in REFERENCE.finditer(text):
        hits = _matches((match[1] or match[2]).strip(), evidence)
        if hits is None:
            continue
        if len(hits) != 1:
            return text, []
        if hits[0] not in ids:
            ids.append(hits[0])
        parts.append(text[start:match.start()])
        start = match.end()
    if not ids:
        return text, None
    clean = " ".join([*parts, text[start:]]).strip()
    clean = re.sub(r" +([.!?。！？])", r"\1", clean)
    return clean, ids if any(c.isalnum() for c in clean) else []
