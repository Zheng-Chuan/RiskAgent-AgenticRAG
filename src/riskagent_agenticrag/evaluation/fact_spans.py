"""Stable, non-overlapping answer offsets for citation review."""

from __future__ import annotations

import re

_CITE = re.compile(
    r"\[source=[^\]\n]*chunk_id=[^\]\n]*\]|"
    r"[\[(](?:(?:source\s*:\s*)?(?:ctx|context|source|ref)\s*#?\s*)\d+(?:\s*[,;]\s*\d+)*[\])]|"
    r"(?<=\s)\[\d+(?:\s*,\s*\d+)*\](?=\s|[.,;]|$)",
    re.I,
)
_PREFIX = re.compile(
    r"^\s*(?:(?:[#>*]+\s*|-\s+))?(?:\d+[.)]\s+)?(?:\*\*)?(?:(?:TL;?DR|Key Facts|Why it matters|Citations|References|Sources|Summary|Answer)(?:\*\*)?\s*(?:[:：]|$)\s*)?",
    re.I,
)
_BOUNDARY = re.compile(r"[。！？!?]+|(?<!\b[eE]\.g)(?<!\b[iI]\.e)\.(?=\s|$)|\n+")


def fact_spans(text: str) -> list[dict]:
    masked = _CITE.sub(lambda m: " " * len(m[0]), text)
    rows = []
    for line in re.finditer(r"[^\n]+", masked):
        raw = line[0]
        start = _PREFIX.match(raw).end()
        for boundary in [*_BOUNDARY.finditer(raw, start), None]:
            end = boundary.start() if boundary else len(raw)
            part = raw[start:end]
            if part.strip(" \t\r*"):
                left = line.start() + start + len(part) - len(part.lstrip(" \t\r*"))
                right = line.start() + start + len(part.rstrip(" \t\r*"))
                rows.append(
                    {"id": len(rows), "start": left, "end": right, "text": masked[left:right]}
                )
            start = boundary.end() if boundary else end
    return rows
