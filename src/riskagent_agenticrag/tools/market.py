"""One scoped read-only investigation. The host supplies RiskData's reader."""

from __future__ import annotations

import re
from copy import deepcopy
from typing import TYPE_CHECKING

from .exposure import _reference
from .inquiry import _stamp, _wire

if TYPE_CHECKING:
    from collections.abc import Callable

_SCOPE = {"case_id", "desk", "trade_id", "as_of", "currency", "kind", "synthetic"}
_TOPICS = {
    "market": {"report", "positions", "quote", "peer", "fx"},
    "valuation": {"report", "front", "risk", "terms"},
    "margin": {"report", "agreement", "portfolio", "collateral", "ledger"},
}


def _text(value: str) -> bool:
    return type(value) is str and value.isprintable() and value.strip() == value and bool(value)


class MarketSession:
    """Pin a single scope, then revalidate every read, including absences, once before delivery."""

    def __init__(
        self, *, scope: dict, read: Callable[[str], dict | None], publishers: dict[str, str]
    ):
        if (
            scope.keys() != _SCOPE
            or not all(_text(scope[k]) for k in _SCOPE - {"synthetic"})
            or type(scope["synthetic"]) is not bool
            or not all(re.fullmatch(r"[\w.-]{1,80}", scope[k]) for k in ("case_id", "trade_id"))
            or scope["currency"] != "USD"
            or scope["kind"] not in _TOPICS
            or (scope["kind"] == "margin" and not scope["synthetic"])
        ):
            raise PermissionError("invalid_market_scope")
        _stamp(scope["as_of"])
        independent = {
            "market": ("quote", "peer"),
            "valuation": ("front", "risk"),
            "margin": _TOPICS["margin"],
        }[scope["kind"]]
        if (
            publishers.keys() != _TOPICS[scope["kind"]]
            or not all(map(_text, publishers.values()))
            or len({publishers[t] for t in independent}) != len(independent)
        ):
            raise PermissionError("invalid_market_publishers")
        self._scope = deepcopy(scope)
        self._publishers = publishers.copy()
        self._read = read
        self._seen: dict[str, dict | None] = {}
        self._closed = False

    def _read_card(self, topic: str) -> dict | None:
        card = self._read(topic)
        if card is None:
            return None
        if (
            type(card) is not dict
            or card.keys() != {"scope", "topic", "ref", "values"}
            or card["topic"] != topic
            or _wire(card["scope"]) != _wire(self._scope)
            or type(card["values"]) is not dict
            or not _reference(card["ref"])
            or card["ref"].keys() != {"source", "publisher", "content_hash", "document_version"}
            or card["ref"]["source"] != f"market-{self._scope['case_id']}-{topic}.txt"
            or card["ref"]["publisher"] != self._publishers[topic]
        ):
            raise PermissionError("misbound_market_evidence")
        return card

    def fetch(self, topic: str) -> dict | None:
        """Only an unpublished observation returns None. Denials poison the session."""
        if self._closed:
            raise PermissionError("market_session_ended")
        self._closed = True
        if (
            topic not in self._publishers
            or topic in self._seen
            or (topic != "report" and self._seen.get("report") is None)
        ):
            raise PermissionError("unavailable_market_topic")
        card = deepcopy(self._read_card(topic))
        self._seen[topic] = card
        self._closed = False
        return deepcopy(card)

    def recheck(self) -> None:
        if self._closed:
            raise PermissionError("market_session_ended")
        self._closed = True
        if not self._seen:
            raise PermissionError("market_session_not_ready")
        for topic, snapshot in self._seen.items():
            if _wire(self._read_card(topic)) != _wire(snapshot):
                raise PermissionError("market_evidence_changed")
