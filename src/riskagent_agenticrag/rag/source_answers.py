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


def scoped_input(question: str, texts: list[str], *, include_estimation: bool = True) -> str | None:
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
    # Keep the regulatory scope and the defaulting party from the same input list.
    bodies = {" ".join(t.split()).replace(" -", "-") for t in texts}
    scoped = [b for b in bodies if entry in b and f"Regulatory {q[2]} must be calculated" in b]
    if scoped and "probability of default (pd)" in entry.lower():
        if len(scoped) != 1 or "losses resulting from default of the counterparty" not in scoped[0]:
            return None
        # Start with the definition and keep the regulatory input separate.
        # Avoid inferring that market calibration is part of the term's meaning.
        answer = (
            f"1) TLDR\n- {definition}"
            f"\n\n- The {entry} is one of the required inputs for regulatory {q[2]} "
            "for the counterparty."
        )
        rule = re.search(
            r"The term structure of market-implied PD must be estimated from credit spreads "
            r"observed in the markets\. For counterparties whose credit is not actively traded "
            r"\(ie illiquid counterparties\), the market-implied PD must be estimated from proxy credit spreads\b",
            scoped[0],
        )
        if include_estimation and rule and entry.lower().startswith("term structure of market-implied"):
            answer += "\n\n- " + rule[0] + "."
        return answer
    return f"1) TLDR\n- The calculation of {q[2]} requires the {entry}.\n\n- {definition}"


def event_date(question: str, texts: list[str]) -> str | None:
    """Distinguish finalisation from a later revision in the same history."""
    m = re.fullmatch(r"(?i:when was) ([A-Z]{2,9}) (?i:finali[zs]ed)[?.]?", question.strip())
    if not m:
        return None
    name = m[1]
    period = r"(?:January|February|March|April|May|June|July|August|September|October|November|December) (?:19|20)\d\d"
    dates = set()
    for text in texts:
        body = " ".join(text.split())
        dates.update(re.findall(r"\b" + name + r" was finali[zs]ed in (" + period + r")\b", body))
        dates.update(
            re.findall(
                r"\(" + name + r"\) is [^.]{5,270}\. Finali[zs]ed in (" + period + r")\b", body
            )
        )
    if len(dates) != 1:
        return None
    return f"1) TLDR\n- {name} was finalised in {dates.pop()}."


def sensitivity_use(question: str, texts: list[str]) -> str | None:
    """Require both a sensitivity glossary and an option-level operational definition."""
    m = re.fullmatch(
        r"What is ([A-Za-z]+) and when is it (?:important|relevant)[?.]?", question.strip(), re.I
    )
    if not m:
        return None
    subject = m[1]
    factors = {
        factor.lower()
        for text in texts
        for factor in re.findall(
            r"(?im)^\s*[-*]\s+" + re.escape(subject) + r": sensitivity to ([a-z]+)\.\s*$", text
        )
    }
    if len(factors) != 1:
        return None
    factor = factors.pop()
    pattern = (
        r"\b"
        + re.escape(subject)
        + r", [^;]{1,60} is defined as the change in the market value of the option "
        r"[^;]{0,35}as a result of a small amount of change to the (implied "
        + re.escape(factor)
        + r")\b"
    )
    if not any(re.search(pattern, " ".join(text.split()), re.I) for text in texts):
        return None
    return (
        f"1) TLDR\n- {subject} is sensitivity to {factor}.\n"
        f"- {subject} is important when assessing how a small change in implied {factor} changes the market value of an option."
    )


def numbered_definition(question: str, texts: list[str]) -> str | None:
    """Resolve aliases inside a numbered glossary entry, keeping the complete predicate."""
    query = re.fullmatch(r"(?:what is|define) (?:the )?([\w &-]+)[?.]?", question.strip(), re.I)
    if not query:
        return None

    def canonical(label: str) -> str:
        return " ".join(label.lower().replace("&", "n").split())

    entries = set()
    for text in texts:
        for match in re.finditer(
            r"(?m)^\s*\d+(?:\.\d+)+[ \t]+([^:\n]{2,85}):[ \t]+"
            r"((?:a|an|the) [^.!?<>:\[\]]{18,270}\.)"
            r"(?=\s*(?:\d+\.\d+\s|\Z))", text
        ):
            label, detail = match.groups()
            aliases = re.findall(r"\(([A-Z][A-Za-z&]{1,8})\)", label)
            if not aliases:
                continue
            names = {re.sub(r" *\([^)]+\)", "", label)}
            for alias in aliases:
                # Only substitute an inline expansion that precedes a qualifying noun.
                before, _, after = label.partition(f"({alias})")
                if before.strip() and after.strip():
                    names.add(alias + re.sub(r" *\([^)]+\)", "", after))
                elif not after.strip():
                    names.add(alias)
            if canonical(query[1]) in {canonical(name) for name in names}:
                entry = re.sub(r"(?<=[a-z]) -(?=[a-z])", "-", " ".join(f"{label}: {detail}".split()))
                if len(entry) <= 298:
                    entries.add(entry)
    return "1) TLDR\n- " + entries.pop() if len(entries) == 1 else None


def explicit_definition(question: str, texts: list[str]) -> str | None:
    """Keep the exact defining sentence when the user supplies the expanded name."""
    query = re.fullmatch(
        r"(?i:what is|define) (?i:an? |the )?([a-zA-Z -]{4,72}) \(([A-Z]{2,8})\)[?.]?",
        question.strip(),
    )
    if not query:
        return None
    full, symbol = query.groups()
    parts = re.findall(r"[a-z]+", full.lower())
    if "".join(w[0] for w in parts) != symbol.lower():
        return None
    # A conditional, partial sentence or another meaning of the acronym must
    # not produce a short definition stripped of its scope.
    pattern = re.compile(
        re.escape(symbol) + r"(?: for [^.!?<>;:\[\]]{2,80})? is defined as "
        r"[^.!?<>;:\[\]]{12,196}\.(?=\s|$)"
    )
    candidates = set()
    for text in texts:
        body = " ".join(text.split())
        for match in re.finditer(r"([A-Za-z -]{2,70}) \(" + symbol + r"\)", body):
            if not match[1].lower().endswith(full.lower()):
                return None
        m = pattern.match(body)
        if not m:
            continue
        if re.match(r"(?i)\s*(?:unless|except|however|provided that|subject to)\b", body[m.end():]):
            return None
        # Require both the subject and the event in the definition itself.
        words = set(re.findall(r"[a-z]+", m[0].lower()))
        if not {w for w in parts if len(w) > 2} <= words:
            return None
        candidates.add(m[0])
    if len(candidates) == 1:
        return "1) TLDR\n- " + candidates.pop()
    return None
