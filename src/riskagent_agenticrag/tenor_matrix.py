"""Lossless compression and exact lookup for year-tenor correlation matrices."""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal

_YEAR = re.compile(r"(?<![\d.])(\d+(?:\.\d+)?)[ ‑–-]*years?\b", re.I)
_PERCENT = re.compile(r"-?\d+(?:\.\d+)?%")


@dataclass(frozen=True)
class Matrix:
    caption: str
    axis: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]

    def render(self) -> str:
        labels = [f"{t} year" for t in self.axis]
        return "\n".join(
            [self.caption, "|".join(labels)]
            + ["|".join([label, *row]) for label, row in zip(labels, self.rows, strict=True)]
        )

    def lookup(self, a: str, b: str) -> str | None:
        if a not in self.axis or b not in self.axis:
            return None
        return self.rows[self.axis.index(a)][self.axis.index(b)]


def parse_matrix(text: str) -> Matrix | None:
    """Drop merged-cell padding only after checking shape, diagonal and symmetry."""
    if "correlation" not in text.lower() or "|" not in text:
        return None
    lines = [" ".join(line.replace("|", " ").split()) for line in text.splitlines()]
    for i, line in enumerate(lines):
        axis = tuple(_YEAR.findall(line))
        n = len(axis)
        if n < 2 or len(set(axis)) != n or _YEAR.sub("", line).strip() or len(lines) != i + 1 + n:
            continue
        caption = " ".join(s for s in lines[:i] if s.strip("- "))
        if "correlation" not in caption.lower():
            continue
        rows = []
        for j, row in enumerate(lines[i + 1 :]):
            values = tuple(_PERCENT.findall(row))
            if (
                _YEAR.findall(row) != [axis[j]]
                or len(values) != n
                or _PERCENT.sub("", _YEAR.sub("", row)).strip()
                or Decimal(values[j][:-1]) != 100
                or any(abs(Decimal(v[:-1])) > 100 for v in values)
                or any(values[k] != prev[j] for k, prev in enumerate(rows))
            ):
                return None
            rows.append(values)
        return Matrix(caption, axis, tuple(rows))
    return None


def exact_answer(question: str, texts: list[str]) -> str | None:
    """Use only direct delta GIRR lookups with an unambiguous, complete matrix."""
    q = question.lower()
    if not all(re.search(rf"\b{term}\b", q) for term in ("delta", "girr", "correlations?")):
        return None
    if re.search(
        r"\b(why|how|compare|explain|difference|different curves|other buckets|across)\b", q
    ):
        return None
    years = _YEAR.findall(q)
    if not years or len(years) % 2 or q.count("between") != len(years) // 2:
        return None
    matrices = {
        m for text in texts if (m := parse_matrix(text)) and "delta girr" in m.caption.lower()
    }
    if len(matrices) != 1:
        return None
    matrix = matrices.pop()
    lines = []
    for a, b in zip(years[::2], years[1::2], strict=True):
        value = matrix.lookup(a, b)
        if value is None:
            return None
        lines.append(f"- Delta GIRR correlation between {a}-year and {b}-year tenors: {value}.")
    return "1) TLDR\n" + "\n".join(lines)


def cells_supported(statement: str, texts: list[str]) -> bool:
    matrices = [m for text in texts if (m := parse_matrix(text))]
    if not matrices:
        return True
    for line in statement.splitlines():
        years = _YEAR.findall(line)
        if len(years) < 2:
            continue
        values = _PERCENT.findall(line)
        if len(years) != 2 * len(values):
            return False
        for a, b, v in zip(years[::2], years[1::2], values, strict=True):
            expected = {m.lookup(a, b) for m in matrices}
            if None in expected or {Decimal(x[:-1]) for x in expected if x} != {Decimal(v[:-1])}:
                return False
    return True
