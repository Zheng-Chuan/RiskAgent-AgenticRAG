"""A request-scoped evidence reader. Facts and document ACLs come from the host."""

from __future__ import annotations

import json
import re
from copy import deepcopy
from datetime import datetime
from typing import TYPE_CHECKING

from .exposure import _reference
from .hedge import _matches

if TYPE_CHECKING:
    from collections.abc import Callable

_FIELDS = {
    "fills": {"gross", "voided"},
    "mandate": {"target", "planned_net", "planned_excess"},
    "positions": {"inventory", "valuation"},
}


def _wire(value) -> str:
    return json.dumps(value, allow_nan=False, sort_keys=True, separators=(",", ":"))


def _stamp(value: str) -> datetime:
    instant = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if instant.tzinfo is None:
        raise ValueError("missing_timezone")
    return instant


class EvidenceSession:
    """One fresh session per investigation. Missing, changed and denied are distinct."""

    def __init__(  # noqa: PLR0913 - keyword-only host callback protocol
        self,
        *,
        fact: dict,
        source: Callable[[], dict],
        read: Callable[[str], dict | None],
        publisher: str,
        question: str = "",
        budget: int = 3,
    ):
        if type(budget) is not int or not 1 <= budget <= len(_FIELDS):
            raise ValueError("invalid_evidence_budget")
        if (
            fact["schema"] not in ("risk.hedge.v1", "risk.hedge.v2")
            or fact["current_status"] != "breached"
            or not fact["current"]
            or fact["current"]["breached"] is not True
            or not _reference(fact["ref"])
            or not publisher.strip()
            or publisher == fact["ref"]["publisher"]
            or not _matches(question, fact)
        ):
            raise PermissionError("unbound_inquiry")
        self._source, self._read = source, read
        self._publisher = publisher
        self._budget = budget
        self._basis = deepcopy(fact)
        self._seen: dict[str, dict | None] = {}
        self._closed = False
        self._check()

    def _check(self):
        if self._closed:
            raise PermissionError("investigation_ended")
        self._closed = True
        if _wire(self._source()) != _wire(self._basis):
            raise PermissionError("current_case_or_grant_changed")
        self._closed = False

    def _validate(self, topic: str, item: dict):
        basis = self._basis
        ref = item["ref"]
        if (
            item.keys()
            != {
                "topic",
                "case_id",
                "ledger_hash",
                "snapshot_id",
                "at",
                "published_at",
                "ref",
                "values",
            }
            or item["topic"] != topic
            or item["case_id"] != basis["case_id"]
            or item["ledger_hash"] != basis["ref"]["content_hash"]
            or item["snapshot_id"] != basis["current"]["snapshot_id"]
            or _stamp(item["at"]) != _stamp(basis["current"]["at"])
            or not _stamp(item["at"]) <= _stamp(item["published_at"]) <= _stamp(basis["as_of"])
            or not _reference(ref)
            or ref.keys() != {"source", "publisher", "document_version", "content_hash"}
            or ref["source"] != f"evidence-{basis['case_id']}-{topic}.txt"
            or ref["publisher"] != self._publisher
            or item["values"].keys() != _FIELDS[topic]
            or not all(re.fullmatch(r"-?[0-9]+\.[0-9]{2}", s) for s in item["values"].values())
        ):
            raise PermissionError("misbound_evidence")

    def __call__(self, topic: str) -> dict | None:
        self._check()
        # Fail closed even if a caller catches a denied fetch and tries a different tool.
        self._closed = True
        if topic not in _FIELDS or topic in self._seen or len(self._seen) >= self._budget:
            raise PermissionError("unavailable_evidence_direction")
        item = deepcopy(self._read(topic))
        if item is not None:
            self._validate(topic, item)
        self._seen[topic] = item
        self._closed = False
        self._check()
        return deepcopy(item)

    def verify(self, trace: list[str], cards: dict) -> None:
        """Require the complete sequence and recheck absence as well as presence."""
        self._check()
        self._closed = True
        found = {k: v for k, v in self._seen.items() if v is not None}
        if not trace or trace != list(self._seen) or _wire(cards) != _wire(found):
            raise PermissionError("incomplete_or_changed_evidence_handoff")
        for topic, item in self._seen.items():
            if _wire(self._read(topic)) != _wire(item):
                raise PermissionError("evidence_changed_during_investigation")
        if _wire(self._source()) != _wire(self._basis):
            raise PermissionError("source_changed_before_delivery")
