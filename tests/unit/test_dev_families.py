"""Read-only census and version pin for the exposed development questions."""

import hashlib
import json

import pytest

from scripts.analysis import dev_families as dev


def test_development_export_is_minimal_and_keeps_related_questions_together():
    cases = dev.inventory()
    originals = json.loads((dev.DATA / "questions.json").read_bytes())
    assert len(cases) == 58
    assert len({row["family_id"] for row in cases}) == 12
    for row, question in zip(cases, originals, strict=True):
        assert row.keys() == {"case_id", "family_id", "prompt_sha256"}
        assert row["case_id"] == "agentic:" + question["id"]
        assert row["prompt_sha256"] == hashlib.sha256(question["question"].encode()).hexdigest()
    groups = {row["case_id"]: row["family_id"] for row in cases}
    assert groups["agentic:q05"] == groups["agentic:q08"]
    assert groups["agentic:q51"] == groups["agentic:q57"]


def test_review_does_not_change_source_labels_or_the_denominator():
    rows = dev.inventory(audit=True)
    additions = {
        row["case_id"]: set(row["reviewed_tags"]) - set(row["original_tags"])
        for row in rows
        if row["reviewed_tags"] != row["original_tags"]
    }
    assert additions == {
        "agentic:q02": {"definition"},
        "agentic:q51": {"compare"},
        "agentic:q58": {"numeric"},
    }
    assert sum(row["reused_qrel_ids"] > 0 for row in rows) == 33
    assert sum(row["reused_qrel_ids"] for row in rows) == 53


@pytest.mark.parametrize("name", dev.DIGESTS)
def test_changed_archive_cannot_be_exported(monkeypatch, name):
    monkeypatch.setitem(dev.DIGESTS, name, "0" * 64)
    with pytest.raises(ValueError, match="Historical input changed"):
        dev.inventory()


def test_same_primary_evidence_cannot_cross_families(monkeypatch):
    monkeypatch.setitem(dev.FAMILIES, "maturity-weight", (51,))
    monkeypatch.setitem(dev.FAMILIES, "different", (57,))
    with pytest.raises(ValueError, match="Primary evidence split"):
        dev.inventory()
