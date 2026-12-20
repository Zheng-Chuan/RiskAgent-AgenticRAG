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


def _direct_weight(q: str, texts: list[str]) -> str | None:
    if "reference credit spread vega" in q and "risk weight" in q and "delta" not in q:
        weights = _vega_weights(texts)
        if (
            len(weights) == 1
            and re.match(r"(?:what|which|state|give)\b", q.strip())
            and not re.search(r"\b(?:and|compare|why|how|shock|sensitivity|or|except)\b", q)
        ):
            value = weights.pop()
            headings = {
                m.group(1)
                for text in texts
                for m in re.finditer(
                    r"(?im)^\s*(\d+\.\d+)\s+reference credit spread vega risk factors? for a given bucket", text
                )
            }
            section = f" under section {next(iter(headings))}" if len(headings) == 1 else ""
            if section and any("risk weights for reference credit spread volatilities" in " ".join(t.lower().split()) for t in texts):
                buckets = re.findall(r"\bbucket (\d+)\b", q, re.I)
                if len(buckets) == 1:
                    # Do not assert a nonexistent bucket from a number occurring
                    # in an assignment, formula or percentage. Validate its
                    # ordinal in a strictly ordered, all-integer header row.
                    headers = []
                    for line in (row for t in texts for row in t.splitlines() if "|" in row):
                        values = [c.strip() for c in line.split("|") if c.strip()]
                        if len(values) < 2 or not all(re.fullmatch(r"[1-9]\d{0,3}", v) for v in values):
                            continue
                        if all(int(b) == int(a) + 1 for a, b in zip(values, values[1:])):
                            headers.append(values)
                    if sum(buckets[0] in line for line in headers) != 1:
                        return None
                    # The user supplies the bucket identifier. The rate must come
                    # from a general rule in the vega section, never a delta cell.
                    if any(re.search(r"\b(?:except|unless|excluding|override|instead)\b", t, re.I)
                           for t in texts if "reference credit spread volatilities" in t.lower()):
                        return None
                    return (f"1) TLDR\n- For bucket {buckets[0]}, the reference credit spread vega risk "
                            f"weight is {value}%{section}, which sets the weight for a given bucket.")
                return (f"1) TLDR\n- For reference credit spread vega risk factors for a given bucket{section}, "
                        f"risk weights for reference credit spread volatilities are set to {value}%.")
            return f"1) TLDR\n- The reference credit spread vega risk weight for a given bucket{section} is {value}%."
    return None


def interval_evidence(items: list[dict]) -> list[dict]:
    """Pair the physical table, typed row legend and applicability by version and caption."""
    roles = ("interval_table", "labelled_rows", "row_conditions")
    linked = [x for x in items if x.get("evidence_kind") in roles]
    by_role = {x["evidence_kind"]: x for x in linked}
    if len(linked) != 3 or set(by_role) != set(roles):
        return []
    keys = ("source", "page", "parent_id", "document_version", "snapshot_id")
    origin = tuple(by_role["interval_table"].get(k) for k in keys)
    if not origin[0] or origin[1] is None or not origin[2]:
        return []
    if any(tuple(x.get(k) for k in keys) != origin for x in linked):
        return []
    labels = by_role["labelled_rows"].get("text", "")
    rules = by_role["row_conditions"].get("text", "")
    captions = re.findall(r"\bTable (\d+)\s+Row Bucket\b", labels)
    if len(captions) != 1 or re.findall(r"as set out in Table (\d+)\b", rules) != captions:
        return []
    return [by_role[k] for k in roles]


def _bucket_variants(q: str, texts: list[str]) -> str | None:
    if "bucket" in q and "boundar" in q and "liquidity horizon" in q:
        interval = re.search(
            r"\d+(?:\.\d+)?≤t<\d+(?:\.\d+)?", re.sub(r"\s+", "", q.replace("<=", "≤"))
        )
        if interval:
            variants = set()
            for text in texts:
                for line in text.splitlines():
                    cells = tuple(s.strip() for s in line.split("|") if s.strip())
                    if not cells[1:] or cells[0] != interval[0]:
                        continue
                    if (
                        all(re.fullmatch(r"\d+(?:\.\d+)?≤t<(?:\d+(?:\.\d+)?|∞)", c) for c in cells)
                        and cells[-1].endswith("∞")
                        and all(
                            a.split("<")[1] == b.split("≤")[0]
                            for a, b in zip(cells, cells[1:], strict=False)
                        )
                    ):
                        variants.add(cells)
            if len(variants) > 1:
                labels = {}
                for text in texts:
                    for row in text.splitlines():
                        match = re.fullmatch(r"\s*\(([A-Z])\)\s+(.+)", row)
                        if match:
                            cells = tuple(match[2].split())
                            if cells in variants:
                                labels.setdefault(cells, set()).add(match[1])

                conditions={}
                for text in texts:
                    compact=" ".join(text.split()).replace("matur ity","maturity")
                    for clause, row in re.findall(
                        r"For ([^.!?]{15,190}maturity dimensions? \(excluding implied volatilities\)) "
                        r"\(t, where t is measured in years\), the buckets in row \(([A-Z])\) below must be used",
                        compact):
                        conditions.setdefault(row,set()).add(clause)
                applicable=all(len(labels.get(cells,set()))==1 and
                               len(conditions.get(next(iter(labels[cells])),set()))==1 for cells in variants)
                # A table label must identify exactly one complete interval series.
                if applicable and len({next(iter(labels[c])) for c in variants}) != len(variants):
                    return None

                def describe(cells):
                    names = labels.get(cells, set())
                    row=f"({next(iter(names))})" if len(names)==1 else ""
                    count=len(cells)
                    values=" ".join(cells)
                    if row:
                        for text in texts:
                            compact=" ".join(text.split())
                            numbered=re.search(r"Row Bucket ((?:\d+ )+)\([A-Z]\)",compact)
                            if not numbered or f"{row} {values}" not in compact:
                                continue
                            indices=numbered[1].split()
                            if len(indices)>=count and indices==list(map(str,range(1,len(indices)+1))):
                                if applicable:
                                    clause = next(iter(conditions[row[1]]))
                                    return (
                                        f"For {clause}, use row {row} with {count} buckets "
                                        f"(t in years): {values}."
                                    )
                                return (f"Row {row} has {count} buckets (columns 1 to {count}). "
                                        f"Row {row} boundaries: {', '.join(cells)}.")
                    prefix=f"Row {row} has " if row else ""
                    return f"{prefix}{count} buckets: {values}."

                return (
                    ("1) TLDR\n" if applicable else f"1) TLDR\n- Please specify which bucket row starting at {interval[0]} applies.\n")
                    + "\n\n".join(
                        f"- {describe(cells)}"
                        for cells in sorted(variants, key=len, reverse=True)
                    )
                )
    return None


def exact_answer(question: str, texts: list[str]) -> str | None:
    """Use only direct year-tenor lookups with an unambiguous, complete matrix."""
    q = question.lower()
    direct = _direct_weight(q, texts) or _bucket_variants(q, texts)
    if direct:
        return direct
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


def _vega_weights(texts: list[str]) -> set[Decimal]:
    """Read explicit assignments, excluding sensitivity shifts and intermediate coefficients."""
    rule = re.compile(
        r"\brisk weights? for reference credit spread volatilities(?: RW\s*k)? "
        r"(?:are|is) set to (\d+(?:\.\d+)?)%"
        r"|\breference credit spread vega risk factors? (?:have|has) risk weight (\d+(?:\.\d+)?)%",
        re.I,
    )
    sections = []
    for text in texts:
        for part in re.split(r"(?m)^\s*\d+\.\d+\s+", text):
            if not re.search(r"reference credit spread vega", part, re.I):
                continue
            left = " ".join(part.split())
            sections.append(left)
            if not text.rstrip().endswith(part.rstrip()):
                continue
            for continuation in texts:
                right = " ".join(re.split(r"(?m)^\s*\d+\.\d+\s+", continuation)[0].split())
                if not right or right == left:
                    continue
                for size in range(min(len(left), len(right)), 29, -1):
                    if left.endswith(right[:size]):
                        sections.append(left + right[size:])
                        break
    return {Decimal(a or b) for text in sections for a, b in rule.findall(text)}


def _vega_supported(statement: str, texts: list[str]) -> bool:
    if not re.search(r"reference credit spread vega", statement, re.I):
        return True
    values = _PERCENT.findall(statement)
    if not values:
        return True
    weights = _vega_weights(texts)
    return len(weights) == 1 and all(Decimal(v[:-1]) in weights for v in values)
