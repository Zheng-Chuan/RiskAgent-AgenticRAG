from dataclasses import replace
from hashlib import sha256
from unittest.mock import Mock

from riskagent_agenticrag.rag.reviewed_sources import Release, citation_current, reviewed_documents


def test_pinned_excerpts_cannot_be_relabelled_or_replayed():
    pin = Release("rule.pdf", "policy", 1, "a" * 64, "r1")
    fragment = {
        "page": 3,
        "start": 30,
        "end": 32,
        "text": "原文",
        "review_id": "r1",
        "span_sha256": sha256("原文".encode()).hexdigest(),
    }
    registry = Mock()
    registry.resolve.return_value = {
        "document_id": pin.source,
        "document_version": 1,
        "publisher": "policy",
        "content_hash": pin.content_hash,
        "effective_from": "2025-01-01",
        "excerpts_only": True,
        "blocks": [fragment],
    }
    (doc,) = reviewed_documents(registry, "a", pin)
    assert citation_current(doc, registry, "a", pin)
    assert doc.metadata["chunk_id"] == "rule.pdf@1:P3:30-32"
    for change in [
        {"publisher": "b"},
        {"review_id": "r2"},
        {"version": 2},
        {"content_hash": "b" * 64},
    ]:
        assert not reviewed_documents(registry, "a", replace(pin, **change))
    doc.metadata["page"] = 4
    assert not citation_current(doc, registry, "a", pin)
    for change in [{"start": 31}, {"page": 0}, {"text": "伪造"}, {"review_id": "r2"}]:
        registry.resolve.return_value["blocks"] = [dict(fragment, **change)]
        assert not reviewed_documents(registry, "a", pin)
    registry.resolve.return_value["blocks"] = [fragment, fragment]
    assert not reviewed_documents(registry, "a", pin)
    registry.resolve.side_effect = PermissionError
    assert not reviewed_documents(registry, "a", pin)


def test_withdraw_while_answering_rejects_exact_answer():
    from riskagent_agenticrag.rag.reviewed_sources import exact_reviewed_answer

    pin = Release("rule.pdf", "policy", 2, "a" * 64, "r1")
    text = "Reference credit spread vega risk factors have risk weight 81%."
    record = {
        "document_id": pin.source,
        "document_version": 2,
        "publisher": "policy",
        "content_hash": pin.content_hash,
        "effective_from": "2025-01-01",
        "excerpts_only": True,
        "blocks": [
            {
                "page": 2,
                "start": 0,
                "end": len(text),
                "text": text,
                "review_id": "r1",
                "span_sha256": sha256(text.encode()).hexdigest(),
            }
        ],
    }
    registry = Mock()
    registry.resolve.return_value = record
    question = "What risk weight applies to reference credit spread vega?"
    assert "81%" in exact_reviewed_answer(question, registry, "a", pin)
    registry.resolve.side_effect = [record, PermissionError()]
    assert exact_reviewed_answer(question, registry, "a", pin) is None
