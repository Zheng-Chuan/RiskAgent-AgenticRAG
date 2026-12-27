"""Lexical vetoes for a single bound observation. No intent inference or lookup."""

from __future__ import annotations

import re
import unicodedata
from datetime import date

# Keep ASCII boundaries local to English words. Chinese characters can touch a selector.
_NAMES = {
    "case_id": ("工单|案号|案件|案例", "case|ticket"),
    "desk": ("交易台|交易桌", "desk"),
    "book": ("[账帐][簿本]", "book"),
    "security_id": ("标的|证券", "security|ticker"),
    "trade_id": ("成交|交易(?!台|桌|员)", "trade|fill"),
    "order_id": ("委托|订单", "order"),
    "snapshot_id": (r"快照|截面|报告(?=\s*(?:号|编号|id|[:=#]))", r"snapshot|report(?=[_-]?id)"),
    "currency": ("币种", "currency"),
    "rule_id": ("规则", "rule"),
}
_LABEL = re.compile(
    "|".join(rf"(?P<{key}>{zh}|\b(?:{en})(?![a-z0-9]))" for key, (zh, en) in _NAMES.items()),
    re.I | re.ASCII,
)
_QUALIFIER = re.compile(
    r"\s*(?:[_-]?(?:id|name|code|no\.?|number)(?![a-z])|编号|代码|名称|号)?"
    r"\s*(?:[:=#]|[为是](?=\s*[a-z0-9]))?\s*",
    re.I | re.ASCII,
)
_WORD = re.compile(r"[a-z0-9_]+(?:[./-][a-z0-9_]+)*", re.I | re.ASCII)
_RELATIVE = re.compile(
    r"[昨今明前后][天日早晚晨夜]|[上本这下前](?:个|一)?(?:周|星期|月|季度|年度?|交易日|工作日|营业日)"
    r"|(?:上|前|下)一(?:个)?(?:交易|工作|营业)?日|[0-9一二三四五六七八九十两]+(?:天|日|周|个月)(?:前|后|内)"
    r"|\b(?:today|yesterday|tomorrow|tonight|(?:mon|tues|wednes|thurs|fri|satur|sun)day"
    r"|(?:last|previous|prior|this|next|past)\s+(?:(?:business|trading|working)\s+)?(?:days?|week|month|year|close|session)"
    r"|(?:days?|weeks?|months?)\s+ago)\b",
    re.I | re.ASCII,
)
_DATE = re.compile(
    r"(?<![a-z0-9_.-])([0-9]{4})\s*[-./年]\s*([0-9]{1,2})\s*[-./月]\s*([0-9]{1,2})日?(?![a-z0-9_/-]|\.[0-9])",
    re.I | re.ASCII,
)
_AMBIGUOUS_DATE = re.compile(
    r"[0-9]{8}|[0-9]{4}\s*[-/年.]\s*[0-9]+|[0-9]{1,2}\s*[/月:]\s*[0-9]+"
    r"|[0-9]{1,2}[-.][0-9]{1,2}[-.][0-9]{2,4}"
    r"|\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+[0-9]",
    re.I | re.ASCII,
)
_MULTI = re.compile(
    r"(?:其[它他]|另(?:外)?|别的|不同|全部|所有|多个|多张|两张|两个|上一)(?:一?[笔个张家]|的)?"
    r"(?:工单|案件|案例|交易台|[账帐][簿本]|快照|截面|订单|成交|标的)"
    r"|\b(?:cases|tickets|desks|books|snapshots)\b"
    r"|\b(?:other|another|different|prior|previous|all|both|multiple)\s+"
    r"(?:(?:the|trading)\s+)?(?:case|ticket|desk|book|snapshot|order|trade|security)s?\b",
    re.I | re.ASCII,
)


def _clean(question: str, cutoff: str) -> str | None:
    if type(question) is not str or not any(c.isalnum() for c in question):
        return None
    # Never join a split identifier by silently deleting controls or combining marks.
    if any(
        unicodedata.category(c)[0] in "CM"
        or (c.isalnum() and not (c.isascii() or "\u3400" <= c <= "\u9fff" or c in "Δδ"))
        for c in question
    ):
        return None
    text = unicodedata.normalize("NFKC", question)
    if re.search(r"\\|&#|%[0-9a-fA-F]{2}", text) or _RELATIVE.search(text) or _MULTI.search(text):
        return None
    dates = _DATE.findall(text)
    if dates and (len(dates) != 1 or date(*map(int, dates[0])).isoformat() != cutoff[:10]):
        return None
    text = _DATE.sub(" ", text)
    if _AMBIGUOUS_DATE.search(text):
        return None
    return re.sub(r"""['"“”‘’`*《》「」【】(){}\[\]]""", " ", text)


def _allowed(fact: dict) -> dict[str, list[str]]:
    ids = {k: [fact[k]] for k in ("case_id", "desk", "book", "security_id", "currency", "rule_id")}
    split = fact.get("split")
    trade = fact.get("trade")
    ids["order_id"] = [split["order_id"]] if split else []
    ids["trade_id"] = (
        split["active"] + split["busted"] + split["pending"]
        if split
        else [trade["trade_id"]]
        if trade
        else []
    )
    ids["snapshot_id"] = [fact["current"]["snapshot_id"]] if fact["current"] else []
    return ids


def _looks_named(word: str) -> bool:
    return (
        word[0].isupper()
        or "_" in word
        or any(c.isalpha() for c in word)
        and any(c.isdigit() for c in word)
    )


def _selection(before: str, after: str, allowed: list[str]) -> bool | None:
    """True for a bound selector, False for a conflict, None for a bare role or noun."""
    qualifier = _QUALIFIER.match(after)
    tail = after[qualifier.end() :].lstrip()
    head = before.rstrip()
    for name in allowed:
        if tail.startswith(name):
            rest = tail[len(name) :]
            if re.match(r"[a-zA-Z0-9_/@+-]|\.[a-zA-Z0-9]", rest):
                return False
            # A second name, potentially without a repeated label.
            return not re.match(
                r"\s*(?:、|和|或|及|与|&|/|\+|(?:and|or|vs)\s+)\s*[A-Z0-9]|\s+[A-Z][a-zA-Z0-9_-]*",
                rest,
            )
        if head.endswith(name) and not qualifier.group().strip():
            prefix = head[: -len(name)]
            return not re.search(r"[a-zA-Z0-9_./-]$|[A-Z][A-Za-z0-9_-]*\s+$", prefix)
    if qualifier.group().strip():
        return False
    following = _WORD.match(tail)
    previous = re.search(r"[a-zA-Z0-9_./-]+$", head)
    determiner = {"a", "an", "the", "this", "that", "which", "what", "our", "your", "my"}
    if (following and _looks_named(following.group())) or (
        previous and _looks_named(previous.group()) and previous.group().lower() not in determiner
    ):
        return False
    return None


def text_permits(question: str, fact: dict) -> bool:
    text = _clean(question, fact["cutoff"])
    if not text:
        return False
    allowed = _allowed(fact)
    names = {value for values in allowed.values() for value in values}
    # Unlabelled codes may also be appended to an otherwise valid question.
    for word in _WORD.findall(text):
        if word not in names and (
            (word[0].isalpha() and any(c.isdigit() for c in word))
            or ("-" in word and word.isupper())
        ):
            return False
    named = set()
    for label in _LABEL.finditer(text):
        field = label.lastgroup
        start, end = label.span()
        result = _selection(text[:start], text[end:], allowed[field])
        if (
            result is None
            and field == "snapshot_id"
            and any(
                text[end:].strip().startswith(fact[k]["snapshot_id"]) for k in ("original", "close")
            )
        ):
            return False
        if result is False or (result and field in named):
            return False
        if result:
            named.add(field)
    return True
