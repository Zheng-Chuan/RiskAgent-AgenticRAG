"""Read-only investigation of exactly one host-bound RiskData hedge case."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from typing import Any

from .exposure import _reference, unavailable

HedgeSource = Callable[[], dict[str, Any]]

_HEDGE = re.compile(r"对冲(?!基金)|套保|套期保值|\bhedg(?:e[ds]?|ing)\b(?!\s+funds?\b)", re.I)
_CHECK = re.compile(
    r"交易员|成交|入账|漏录|收盘|超限|预警|警报|告警|销警|工单|已[做经]|做了|仍|还在|核[查对]"
    r"|\b(?:trader?|fill|booking|breach|limit|alert|still|ticket|case|desk)\b",
    re.I,
)
# Explicit identifiers can veto a mismatch. They never select another case.
_IDS = (
    (r"工单(?:编号|号)?|案号|\b(?:case|ticket)(?:\s+id)?\b", "case_id"),
    (r"账簿|\bbook\b", "book"),
    (r"标的(?:代码)?|\bsecurity(?:\s+id)?\b", "security_id"),
    (r"成交(?:编号|号)|\btrade\s+id\b", "trade_id"),
)
_CAUSE = {
    "unverified": "未见确认成交。请提供成交编号，由中台核对确认记录和账簿。",
    "post_cutoff": "截止后成交。该笔不能改写原收盘报告。",
    "already_included": "初报已包含该笔。不得再次抵扣口述的对冲量。",
    "missing_booking": "尚未观察到入账。请中台核对入账凭证与撤改记录。",
    "late_booking": "截止后入账。请核对入账批次和收盘更正依据。",
    "late_arrival": "入账证据晚到。请核对传输记录和初报取数时间。",
    "snapshot_omission": "截止时已入账，初报未包含该笔。请核对持仓映射与取数范围。",
}
_CLOSE = {"pending": "收盘待复核，初报留存。", "original": "保留原收盘结论。"}
_CURRENT = {
    "unknown": "当前风险待核实，请补充后续正式风险截面。",
    "breached": "最新截面仍超限，请继续跟进。",
    "within_limit": "最新截面未超限，请保留调查记录。",
}


def is_hedge_check(question: str) -> bool:
    if re.match(r"\s*(?:什么是|请解释什么是|定义|define\b|what (?:is|are)\b)", question, re.I):
        if not re.search(r"交易台|工单|成交编号|\d|\b(?:case|ticket|desk)\b", question, re.I):
            return False
    return bool(_HEDGE.search(question) and _CHECK.search(question))


def _matches(question: str, fact: dict) -> bool:
    days = [
        f"{year}-{int(month):02}-{int(day):02}"
        for year, month, day in re.findall(r"(\d{4})[-/年](\d{1,2})[-/月](\d{1,2})", question)
    ]
    if days and days != [fact["cutoff"][:10]]:
        return False
    if re.search(r"今天|昨天|昨日|明天|\b(today|yesterday|tomorrow)\b", question, re.I):
        return False
    for tag, key in _IDS:
        values = re.findall(rf'(?:{tag})\s*[:：#=]?\s*["“]?([a-z0-9_./-]+)', question, re.I)
        value = (fact["trade"] or {}).get(key) if key == "trade_id" else fact[key]
        if values and values != [value]:
            return False
    if re.search(r"(?:或|和|、|与|\b(?:and|or|vs)\b)\s*[a-z][a-z_-]*\d", question, re.I):
        return False
    if re.search(r"\bdesk\b|交易台", question, re.I):
        desk = re.escape(fact["desk"])
        named = (
            rf'(?:\bdesk\b|交易台)\s*[：:=]?\s*["“]?{desk}(?![a-z0-9_/-])'
            rf"|(?<![a-z0-9_/-]){desk}\s*交易台"
        )
        if len(re.findall(r"\bdesk\b|交易台", question, re.I)) != 1 or not re.search(
            named, question, re.I
        ):
            return False
    return True


def _summary(label: str, row: dict) -> str:
    return (
        f"{label} {row['snapshot_id']}（{row['at']}），净 Delta {row['net_delta']}，"
        f"绝对敞口 {row['exposure']}，超限量 {row['breach_amount']}。[case]"
    )


def _answer(fact: dict) -> str:
    label = "模拟" if fact["synthetic"] else "业务"
    lines = [
        f"【{label}数据】工单 {fact['case_id']}，交易台 {fact['desk']}，账簿 {fact['book']}，"
        f"{fact['security_id']}，{fact['currency']}，单位 {fact['unit']}。[case]",
        f"核查时点 {fact['as_of']}，收盘截止 {fact['cutoff']}，规则 {fact['rule_id']}，"
        f"限额 {fact['limit']}。[case]",
        _summary("初报", fact["original"]),
        _CAUSE[fact["cause"]] + "[case]",
    ]
    if fact["close_status"] == "restated":
        lines.append(_summary("收盘更正", fact["close"]))
    else:
        lines.append(_CLOSE[fact["close_status"]] + "[case]")
    if fact["current"] is not None:
        lines.append(_summary("当前", fact["current"]))
    lines.append(_CURRENT[fact["current_status"]] + "[case]")
    lines.append("仅核查已发布的记录，未销警、改限额或提交审批。")
    return "\n".join(lines)


def query_hedge(question: str, *, source: HedgeSource | None) -> dict[str, Any]:
    """RiskData owns attribution and aggregation. History and tool arguments are not evidence."""
    failed = unavailable()
    failed.update(
        read_only=True, answer="请绑定一笔有权读取的对冲工单，核对交易台、收盘日和成交编号。"
    )
    if source is None:
        return failed
    try:
        # A reader may reuse a mutable object. Capture the first observation by value.
        raw = json.dumps(source(), sort_keys=True, allow_nan=False)
        fact = json.loads(raw)
        if (
            fact["schema"] != "risk.hedge.v1"
            or fact["unit"] != "raw_position_delta"
            or type(fact["synthetic"]) is not bool
            or not _reference(fact["ref"])
            or fact["ref"]["source"] != f"hedge-{fact['case_id']}.txt"
            or (fact["current"] is None) != (fact["current_status"] == "unknown")
            or (fact["trade"] is None) != (fact["cause"] == "unverified")
            or not _matches(question, fact)
        ):
            return failed
        answer = _answer(fact)
        if raw != json.dumps(source(), sort_keys=True, allow_nan=False):
            return failed
        return {
            "status": "ok",
            "answer": answer,
            "fact": fact,
            "read_only": True,
            "citations": [dict(**fact["ref"], evidence_id="case")],
        }
    except Exception:
        # Never fall through to a simulated lookup or an answer from unrelated documents.
        return failed
