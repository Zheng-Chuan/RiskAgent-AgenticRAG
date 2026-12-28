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
    "snapshot_id": ("快照|截面|报告", "snapshot|report"),
    "currency": ("币种", "currency"),
    "rule_id": ("规则", "rule"),
}
_LABEL = re.compile(
    "|".join(rf"(?P<{key}>{zh}|\b(?:{en})(?![a-z0-9]))" for key, (zh, en) in _NAMES.items()),
    re.I | re.ASCII,
)
_QUALIFIER = re.compile(
    r"\s*(?:[_-]?(?:id|name|code|no\.?|number)(?![a-z])|编号|代码|名称|号)?"
    r"\s*(?:[:=#]|[为是](?!\s*(?:否|不是|什么|谁|哪|何)))?\s*",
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
    r"(?:其[它他]|另(?:外)?|别的|不同|全部(?!成交(?:了|吗|[?.!]|$))|所有|多个|多张|两张|两个|上一)(?:一?[笔个张家]|的)?"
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


# A bare role may be the subject of a clause. A label followed by an
# unfamiliar word is ambiguous, even if it has no capital letters or digits.
_PREDICATE = re.compile(
    r"(?:is|are|was|were|has|had|does|did|can|will|should|still|in|on|for|to|and|or|"
    r"now|with|from|about|says?|shows?|states?|issued|published|open|closed|after|before|please)\b"
    r"|[的了吗呢在已是否仍还都该能需请把被有未说里]|中[有的]|(?:和|与|及|或)(?=[\u3400-\u9fff])"
    r"|为何|为什么|怎么|如何|对冲|可[以否信]|状态|版本|详情|明细|内容"
    r"|(?:一直|刚刚|已经|目前|仍然)?(?:显示|反馈|报告|出[了来])",
    re.ASCII,
)
_PREFIX = re.compile(
    r"(?:[此这该本张笔的]|(?:[看查]|核对|查询|解释|确认|请问)(?:一下|下)?|当前|最新)$"
    r"|\b(?:a|an|the|this|that|which|what|our|your|my|work|trading|original|latest|current)$",
    re.I | re.ASCII,
)


def _ends_name(rest: str) -> bool:
    """Reject partial names and an extra unlabelled name after a match."""
    if re.match(r"[a-zA-Z0-9_/@+-]|\.[a-zA-Z0-9]", rest):
        return False
    extra = re.match(r"\s*(?:、|和|或|及|与|&|/|\+|(?:and|or|vs)\s+)\s*", rest)
    if extra:
        candidate = rest[extra.end() :]
        return bool(_LABEL.match(candidate))
    if re.match(r"[\u3400-\u9fff]", rest) and not _PREDICATE.match(rest):
        return False
    return not re.match(r"\s+[A-Z][a-zA-Z0-9_-]*", rest)


def _selection(label: re.Match, allowed: list[str]) -> tuple[bool, int]:
    """Return validity and the end of a selected name (zero for a bare noun)."""
    text, field = label.string, label.lastgroup
    qualifier = _QUALIFIER.match(text, label.end())
    start = qualifier.end()
    # Identifiers may share a prefix. Prefer the longest exact bound value.
    size = max((len(v) for v in allowed if text.startswith(v, start)), default=0)
    if size:
        end = start + size
        return _ends_name(text[end:]), end

    tail = text[start:]
    strict = field in ("case_id", "desk", "book", "security_id", "snapshot_id")
    word = re.match(r"[a-zA-Z0-9_\u3400-\u9fff]" if strict else r"[a-zA-Z0-9_]", tail)
    if qualifier.group().strip() or (word and not _PREDICATE.match(tail)):
        return False, 0

    head = text[: label.start()].rstrip()
    size = max((len(v) for v in allowed if head.endswith(v)), default=0)
    if size:
        prefix = head[:-size]
        partial = re.search(r"[a-zA-Z0-9_./-]$|[A-Z][A-Za-z0-9_-]*\s+$", prefix)
        if (
            prefix
            and not prefix[-1].isascii()
            and prefix[-1].isalnum()
            and not _PREFIX.search(prefix)
        ):
            return False, 0
        return not partial, label.end()
    if not _PREFIX.search(head) and (
        re.search(r"[A-Z0-9_][a-zA-Z0-9_./-]*$", head)
        or (strict and re.search(r"[a-z]+$", head))
        or (field in ("case_id", "desk") and re.search(r"[\u3400-\u9fff]$", head))
    ):
        return False, 0
    return True, 0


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
    consumed = 0
    for label in _LABEL.finditer(text):
        # A multiword value (e.g. a desk name) may itself contain a field label.
        if label.start() < consumed:
            continue
        field = label.lastgroup
        valid, end = _selection(label, allowed[field])
        if not valid or (end and field in named):
            return False
        # A known superseded report cannot pass as an ordinary predicate.
        if (
            not end
            and field == "snapshot_id"
            and any(
                fact.get(k) and text[label.end() :].strip().startswith(fact[k]["snapshot_id"])
                for k in ("original", "close")
            )
        ):
            return False
        if end:
            # Check date-like text outside explicit selectors. An exact assigned
            # numeric ticket can legitimately have eight or more digits.
            if _AMBIGUOUS_DATE.search(text, consumed, label.start()):
                return False
            consumed = end
            named.add(field)
    return not _AMBIGUOUS_DATE.search(text, consumed)
