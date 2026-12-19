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
    """Use only direct year-tenor lookups with an unambiguous, complete matrix."""
    q = question.lower()
    if "bucket" in q and "boundar" in q and "liquidity horizon" in q:
        interval = re.search(
            r"\d+(?:\.\d+)?≤t<\d+(?:\.\d+)?", re.sub(r"\s+", "", q.replace("<=", "≤"))
        )
        if interval:
            variants = set()
            for text in texts:
                for line in text.splitlines():
                    cells = tuple(s.strip() for s in line.split("|") if s.strip())
                    if len(cells) < 2 or cells[0] != interval[0]:
                        continue
                    if (
                        all(re.fullmatch(r"\d+(?:\.\d+)?≤t<(?:\d+(?:\.\d+)?|∞)", c) for c in cells)
                        and cells[-1].endswith("∞")
                        and all(
                            a.split("<")[1] == b.split("≤")[0] for a, b in zip(cells, cells[1:])
                        )
                    ):
                        variants.add(cells)
            if len(variants) > 1:
                return (
                    "1) TLDR\n- The opening interval matches multiple liquidity horizon rows. Please specify the applicable row.\n"
                    + "\n".join(
                        f"- {len(cells)} buckets: {', '.join(cells)}."
                        for cells in sorted(variants, key=len, reverse=True)
                    )
                )
    girr = "delta" in q and "girr" in q
    cva = all(term in q for term in ("cva", "interest rate risk factors", "specified currencies"))
    if girr == cva or not re.search(r"\bcorrelations?\b", q):
        return None
    if re.search(r"\b(?:not specified|unspecified|non[- ]specified|inflation|vega)\b", q):
        return None
    if re.search(
        r"\b(why|how|compare|explain|difference|different curves|other buckets|across)\b", q
    ):
        return None
    years = _YEAR.findall(q)
    if not years or len(years) % 2 or q.count("between") != len(years) // 2:
        return None
    matrices = {m for text in texts if (m := scoped_matrix(text, question))}
    if len(matrices) != 1:
        return None
    matrix = matrices.pop()
    lines = []
    for a, b in zip(years[::2], years[1::2], strict=True):
        value = matrix.lookup(a, b)
        if value is None:
            return None
        label = "Delta GIRR" if girr else "CVA interest rate risk factors (specified currencies)"
        lines.append(f"- {label} correlation between {a}-year and {b}-year tenors: {value}.")
    return "1) TLDR\n" + "\n".join(lines)


def cells_supported(statement: str, texts: list[str]) -> bool:
    if not _vega_supported(statement, texts):
        return False
    matrices = [m for text in texts if (m := scoped_matrix(text, statement))]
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


def upper_triangle(text: str) -> Matrix | None:
    """Recover a labelled upper triangle from PDF text, excluding any trailing inflation axis."""
    if "correlation" not in text.lower():
        return None
    lines = [" ".join(line.split()) for line in text.splitlines() if line.strip()]
    for i, line in enumerate(lines):
        axis = tuple(_YEAR.findall(line))
        n = len(axis)
        suffix = _YEAR.sub("", line).strip().lower()
        if n < 2 or len(set(axis)) != n or suffix not in {"", "inflation"}:
            continue
        caption = " ".join(lines[max(0, i - 3) : i])
        if "correlation" not in caption.lower():
            continue
        labels = list(axis) + ([suffix] if suffix else [])
        size = len(labels)
        if len(lines) < i + 1 + size:
            return None
        rows = [[""] * n for _ in axis]
        for j, label in enumerate(labels):
            row = lines[i + j + 1]
            heading = _YEAR.match(row) if j < n else re.match("inflation", row, re.I)
            if not heading or (j < n and heading.group(1) != label):
                return None
            remainder = row[heading.end() :]
            values = _PERCENT.findall(remainder)
            if (
                len(values) != size - j
                or _PERCENT.sub("", remainder).strip()
                or Decimal(values[0][:-1]) != 100
                or any(abs(Decimal(v[:-1])) > 100 for v in values)
            ):
                return None
            for k in range(j, n):
                rows[j][k] = rows[k][j] = values[k - j]
        return Matrix(caption, axis, tuple(tuple(row) for row in rows))
    return None


def scoped_matrix(text: str, claim: str) -> Matrix | None:
    matrix = parse_matrix(text) or upper_triangle(text)
    if not matrix:
        return None
    scope = claim.lower()
    title = matrix.caption.lower()
    if "girr" in scope and "delta girr" not in title:
        return None
    if "specified currencies" in scope and not (
        "interest rate risk factors (specified currencies)" in title
        and "credit valuation adjustment" in title
    ):
        return None
    return matrix


def _vega_supported(statement: str, texts: list[str]) -> bool:
    # A delta weight table often ends just before the vega section starts.
    # Never join percentages from that earlier table to the later heading.
    if not re.search(r"reference credit spread vega", statement, re.I):
        return True
    values = _PERCENT.findall(statement)
    if not values:
        return True
    for text in texts:
        for section in re.split(r"(?m)^\s*\d+\.\d+\s+", text):
            if re.search(r"reference credit spread vega", section, re.I):
                weights = {Decimal(v[:-1]) for v in _PERCENT.findall(section)}
                if weights and all(Decimal(v[:-1]) in weights for v in values):
                    return True
    return False
