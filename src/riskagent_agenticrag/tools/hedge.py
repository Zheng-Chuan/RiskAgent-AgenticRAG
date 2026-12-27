"""Read-only investigation of exactly one host-bound RiskData hedge case."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from copy import deepcopy
from time import time
from typing import Any

from ._review_fact import reviewed_breach
from ._review_scope import text_permits
from .exposure import _reference, unavailable

HedgeSource = Callable[[], dict[str, Any]]

_HEDGE = re.compile(r"对冲(?!基金)|套保|套期保值|\bhedg(?:e[ds]?|ing)\b(?!\s+funds?\b)", re.I)
_CHECK = re.compile(
    r"交易员|成交|入账|漏录|收盘|超限|预警|警报|告警|销警|工单|已[做经]|做了|仍|还在|核[查对]"
    r"|拆单|撤销|重复投递|委托(?:编号|号)"
    r"|\b(?:trader?|fills?|bust|booking|breach|limit|alert|still|ticket|case|desk)\b",
    re.I,
)
# Explicit identifiers can veto a mismatch. They never select another case.
_IDS = (
    (r"工单(?:编号|号)?|案号|\b(?:case|ticket)(?:\s+id)?\b", "case_id"),
    (r"账簿|\bbook\b", "book"),
    (r"标的(?:代码)?|\bsecurity(?:\s+id)?\b", "security_id"),
)
_TRADE = ((r"成交(?:编号|号)|\btrade\s+id\b", "trade_id"),)
_LOTS = (
    (r"成交(?:编号|号|ID|(?=\s+[a-z]))|\b(?:trade|fill)\s+id\b", "trade_id"),
    (r"(?:委托|订单)(?:编号|号|ID)?|\border(?:\s+id)?\b", "order_id"),
)
_SPLIT = {
    "no_events": "尚无成交或撤销记录，请核对交易回报。",
    "missing_fill": "撤销已到，所指的原成交尚未到，请补查原始成交。",
    "sequence_gap": "回报序号不连续，请补查缺失的回报。",
    "no_report": "尚无后续正式报告，请索取更新。",
    "report_ahead": "报告覆盖的回报序号领先，请补齐上游回报。",
    "stale_report": "报告尚未覆盖最新变动，请等待新报告。",
    "mismatch": "报告持仓与对账结果不符，请逐行核对。",
    "matched": "报告已与有效持仓核对一致。",
}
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


def question_matches(question: str, *, fact: dict) -> bool:
    """Veto conflicting text for a host-reviewed current breach. Never select or grant a case."""
    try:
        return (
            reviewed_breach(fact)
            and ("split" in fact or fact["cause"] in _CAUSE)
            and text_permits(question, fact)
        )
    except (AttributeError, KeyError, OverflowError, TypeError, ValueError):
        return False


def _matches(question: str, fact: dict) -> bool:
    days = [
        f"{year}-{int(month):02}-{int(day):02}"
        for year, month, day in re.findall(r"(\d{4})[-/年](\d{1,2})[-/月](\d{1,2})", question)
    ]
    if days and days != [fact["cutoff"][:10]]:
        return False
    if re.search(r"今天|昨天|昨日|明天|\b(today|yesterday|tomorrow)\b", question, re.I):
        return False
    split = fact.get("split", {})
    allowed = {key: [fact[key]] for key in ("case_id", "book", "security_id")}
    allowed["order_id"] = [split.get("order_id")]
    allowed["trade_id"] = (
        split["active"] + split["busted"] + split["pending"]
        if split
        else [(fact["trade"] or {}).get("trade_id")]
    )
    for tag, key in _IDS + (_LOTS if split else _TRADE):
        values = re.findall(rf'(?:{tag})\s*[:：#=为是]?\s*["“]?([a-z0-9_./-]+)', question, re.I)
        if values and (len(values) != 1 or values[0] not in allowed[key]):
            return False
    if re.search(r"(?:或|和|、|与|\b(?:and|or|vs)\b)\s*[a-z][a-z_-]*\d", question, re.I):
        return False
    if re.search(r"\bdesk\b|交易台", question, re.I):
        desk = re.escape(fact["desk"])
        named = (
            rf'(?:\bdesk\b|交易台)\s*[：:=]?\s*["“]?{desk}(?![a-z0-9_/-])'
            rf"|(?<![a-z0-9_/-]){desk}\s*交易台"
        )
        # Joint subjects name two roles, not a desk identifier. No prefix,
        # second desk reference, arbitrary name or explicit selector is allowed.
        roles = re.search(
            r"(?:^|[。！？；，])\s*交易台\s*(?:和|与|及|、)\s*"
            r"(?:中台|后台|风控|清算|运营|合规)(?:人员|部门|岗)?(?:各|均|都|同时|分别|双方)",
            question,
        )
        if len(re.findall(r"\bdesk\b|交易台", question, re.I)) != 1 or not (
            roles or re.search(named, question, re.I)
        ):
            return False
    return True


def _summary(label: str, row: dict) -> str:
    return (
        f"{label} {row['snapshot_id']}（{row['at']}），净 Delta {row['net_delta']}，"
        f"绝对敞口 {row['exposure']}，超限量 {row['breach_amount']}。[case]"
    )


def _split_lines(fact: dict) -> list[str]:
    """Never substitute a provisional calculation for an independent risk report."""
    split, current = fact["split"], fact["current"]
    state, net = split["state"], split["expected_net"]
    if (
        (state == "matched") != (current is not None)
        or (net is None) != (state in {"no_events", "missing_fill", "sequence_gap"})
        or fact["close_status"] != "original"
        or fact["close"] != fact["original"]
    ):
        raise ValueError("inconsistent_observation")

    def lots(key: str) -> str:
        return (",".join(split[key]) or "无") if net is not None else "待核"

    lines = [
        f"委托 {split['order_id']}，有效成交 {lots('active')}，已撤销 {lots('busted')}。"
        f"重复投递 {split['duplicates']} 次，不重复计入。[case]",
        f"对账预期净 Delta {net or '待核'}，仅按初报和可见回报核算。[case]",
        f"核对状态 {state}。{_SPLIT[state]}[case]",
    ]
    if split["pending"]:
        lines.append(f"待补原成交 {','.join(split['pending'])}。[case]")
    if current is None:
        lines.append("当前风险待核实。保留原收盘结论。[case]")
    else:
        status = "breached" if current["breached"] else "within_limit"
        if (
            current["snapshot_id"] != split["report_id"]
            or current["net_delta"] != net
            or fact["current_status"] != status
        ):
            raise ValueError("conflicting_report")
        lines.append(
            f"后续报告 {current['snapshot_id']}（{current['at']}），"
            f"报告净 Delta {current['net_delta']}，超限量 {current['breach_amount']}。[case]"
        )
        verdict = "最新截面超限，请继续跟进。" if current["breached"] else _CURRENT[status]
        lines.append(verdict + "[case]")
    return lines


def _answer(fact: dict) -> str:
    label = "模拟" if fact["synthetic"] else "业务"
    lines = [
        f"【{label}数据】工单 {fact['case_id']}，交易台 {fact['desk']}，账簿 {fact['book']}，"
        f"{fact['security_id']}，{fact['currency']}，单位 {fact['unit']}。[case]",
        f"核查时点 {fact['as_of']}，收盘截止 {fact['cutoff']}，规则 {fact['rule_id']}，"
        f"限额 {fact['limit']}。[case]",
        _summary("初报", fact["original"]),
    ]
    if fact["schema"] == "risk.hedge.v2":
        lines.extend(_split_lines(fact))
    else:
        lines.append(_CAUSE[fact["cause"]] + "[case]")
        if fact["close_status"] == "restated":
            lines.append(_summary("收盘更正", fact["close"]))
        else:
            lines.append(_CLOSE[fact["close_status"]] + "[case]")
        if fact["current"] is not None:
            lines.append(_summary("当前", fact["current"]))
        lines.append(_CURRENT[fact["current_status"]] + "[case]")
    lines.append("仅核查已发布的记录，未销警、改限额或提交审批。")
    return "\n".join(lines)


def resume_source(
    *,
    resolve: Callable[[], dict | None],
    read: Callable[[], dict],
    subject: str,
    session_id: str,
    tracking_id: str,
) -> Callable[[], dict]:
    """Bind a fresh host session to one durable split-order observation per request."""
    identity = {"subject": subject, "session_id": session_id, "tracking_id": tracking_id}
    pinned: dict | None = None

    def authorize() -> dict:
        nonlocal pinned
        # A host can reuse and mutate its grant in place while an answer is drafted.
        grant = deepcopy(resolve())
        labels = ("case_id", "order_id", "as_of", "revision")
        if (
            type(grant) is not dict
            or grant.keys() != {*identity, *labels, "expires", "synthetic", "ref"}
            or any(grant[key] != value for key, value in identity.items())
            or not all(type(grant[k]) is str and grant[k].strip() for k in (*identity, *labels))
            or type(grant["expires"]) is not int
            or grant["expires"] <= time()
            or type(grant["synthetic"]) is not bool
            or (pinned is not None and grant != pinned)
        ):
            raise PermissionError("invalid_resume_grant")
        ref = grant["ref"]
        if (
            type(ref) is not dict
            or ref.keys() != {"source", "publisher", "document_version", "content_hash"}
            or ref["source"] != f"hedge-{grant['case_id']}.txt"
            or not _reference(ref)
        ):
            raise PermissionError("invalid_release_binding")
        pinned = grant
        return grant

    def guarded() -> dict:
        grant = authorize()
        fact = deepcopy(read())
        authorize()
        # A saved answer or a dispatch receipt cannot travel as a source attribute.
        fields = (
            "schema case_id desk book security_id currency unit synthetic cutoff as_of "
            "limit rule_id close_status current_status original close current ref split"
        )
        if (
            type(fact) is not dict
            or fact.keys() != set(fields.split())
            or fact["schema"] != "risk.hedge.v2"
            or fact["case_id"] != grant["case_id"]
            or fact["split"]["order_id"] != grant["order_id"]
            or fact["synthetic"] is not grant["synthetic"]
            or fact["as_of"] != grant["as_of"]
            or type(fact["ref"]["document_version"]) is not int
            or fact["ref"] != grant["ref"]
        ):
            raise PermissionError("unbound_observation")
        return fact

    return guarded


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
            fact["schema"] not in {"risk.hedge.v1", "risk.hedge.v2"}
            or fact["unit"] != "raw_position_delta"
            or type(fact["synthetic"]) is not bool
            or not _reference(fact["ref"])
            or fact["ref"]["source"] != f"hedge-{fact['case_id']}.txt"
            or (fact["current"] is None) != (fact["current_status"] == "unknown")
            or (fact["schema"] == "risk.hedge.v2") != ("split" in fact)
            or ("split" not in fact and (fact["trade"] is None) != (fact["cause"] == "unverified"))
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
