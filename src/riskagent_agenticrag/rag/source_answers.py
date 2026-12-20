"""Short, deterministic answers for independently identifiable source spans."""

from __future__ import annotations

import re
from decimal import Decimal


def maturity_weights(question: str, texts: list[str]) -> str | None:
    """Match a coupon column and exact maturity bands. Do not interpolate between rows."""
    q = " ".join(question.lower().split())
    column = re.search(r"coupon (?:of )?(less than \d+(?:\.\d+)?%)", q)
    bands = re.findall(r"\b\d+(?:\.\d+)? to \d+(?:\.\d+)? (?:months|years)\b", q)
    if not column or "maturity" not in q or "risk weight" not in q or len(bands) != 2:
        return None
    condition = column[1]
    results = set()
    for text in texts:
        rows = [
            [x.strip().lower() for x in row.split("|") if x.strip()]
            for row in text.splitlines()
            if "|" in row
        ]
        if not rows or rows[0] != ["coupon " + condition, "risk weight"]:
            continue
        matched = []
        for band in bands:
            values = {
                row[1]
                for row in rows[1:]
                if len(row) == 2 and row[0] == band and re.fullmatch(r"\d+(?:\.\d+)?%", row[1])
            }
            if len(values) > 1:
                return None
            if values:
                matched.append(values.pop())
        if len(matched) == 2:
            results.add(tuple(matched))
    if len(results) != 1:
        return None
    x, y = results.pop()
    a, b = Decimal(x[:-1]), Decimal(y[:-1])
    order = "higher" if b > a else "lower" if b < a else "the same"
    return (
        f"1) TLDR\n- For a coupon {condition}, the risk weight for {bands[0]} is {x}.\n"
        f"- For a coupon {condition}, the risk weight for {bands[1]} is {y}, {order} compared with {x}."
    )


def eligibility_test(question: str, texts: list[str]) -> str | None:
    """Require a named test, its criterion, and an explicit matching failure consequence."""
    q = re.fullmatch(
        r"(?:what is|define) (?:the )?([a-z -]+ eligibility)[?.]?", question.strip(), re.I
    )
    if not q:
        return None
    name = re.escape(q[1])
    rules = set()
    consequences = set()
    for text in texts:
        body = " ".join(text.split())
        rules.update(
            re.findall(
                r"\b(" + name + r" t\s*est \([A-Z]{2,8}\))\. This test requires ([^.!?]{15,210}\.)",
                body,
                re.I,
            )
        )
        consequences.update(
            re.findall(
                r"(?:^|\. )([A-Z][^.!?]{0,65}do not meet the requirements for the "
                + name
                + r" test are deemed [^.!?]{3,85}\.)",
                body,
                re.I,
            )
        )
    if len(rules) != 1 or len(consequences) != 1:
        return None
    subject, rule = rules.pop()
    subject = re.sub(r"\bt\s+est\b", "test", subject)
    return f"1) TLDR\n- The {subject} requires {rule}\n\n- {consequences.pop()}"


def scoped_input(question: str, texts: list[str]) -> str | None:
    """Pair a concept definition with the requested calculation's explicit input list."""
    from riskagent_agenticrag.rag.evidence_plan import _names

    q = re.fullmatch(r"(?i:what is (?:the )?)([A-Za-z -]+) in ([A-Z]{2,8})[?.]?", question.strip())
    if not q:
        return None
    entries = set()
    definitions = set()
    for text in texts:
        body = " ".join(text.split())
        for name in _names(q[1]):
            term = re.escape(name)
            definitions.update(
                re.findall(r"\b(" + term + r" \([A-Z]{2,6}\) is [^.!?]{20,180}\.)", body, re.I)
            )
            if re.search(r"\b" + q[2] + r" must be calculated", body):
                entries.update(
                    re.findall(
                        r"sets of inputs: \([a-z]\) ([^;]{0,100}\b" + term + r" \([A-Z]{2,6}\));",
                        body,
                        re.I,
                    )
                )
    if len(entries) != 1 or len(definitions) != 1:
        return None
    entry = entries.pop().replace(" -", "-")
    definition = definitions.pop()
    if definition.split(") is ")[0].casefold() not in entry.casefold():
        return None
    return f"1) TLDR\n- {definition}\n\n- The calculation of {q[2]} requires the {entry}."
