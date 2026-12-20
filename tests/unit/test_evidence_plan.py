import json

from langchain_core.documents import Document

from riskagent_agenticrag.evaluation import citation_precision as cp
from riskagent_agenticrag.evaluation.domain_consistency import _compute_numeric_consistency
from riskagent_agenticrag.rag.evidence_plan import EvidencePlanner, plan, snapshot


def passage(key, text):
    return Document(page_content=text, metadata=dict(source=key, chunk_id=key))


def test_missing_definition_and_deduplicated_sources():
    docs = [
        passage("book", "The report mentions gross profit."),
        passage("cash", "Cash is an immediately available asset."),
    ]
    evidence = passage(
        "terms", "Gross profit is the difference between sales and cost of goods sold."
    )
    evidence.metadata.update(
        title="Gross profit (GP)",
        aliases=["GP"],
        document_version="v1",
        content_hash="same",
        kinds=["definition"],
    )
    same = Document(
        page_content=evidence.page_content,
        metadata={**evidence.metadata, "source": "alias", "chunk_id": "alias"},
    )
    result, trace = EvidencePlanner([]).complete(
        plan("Compare cash with gross profit"), docs, 4, lambda: [evidence, same]
    )
    assert trace["missing_before"] == ["gross profit"]
    assert trace["inserted"] == ["terms"]
    assert trace["missing_explicit_definition"] == []
    assert result[1].metadata["document_version"] == "v1"
    assert snapshot([same]) != trace["snapshot"]
    assert not evidence.metadata.get("evidence_origin")


def test_refocus_and_plan():
    assert plan("What is the difference between net and gross income?") == [
        "net income",
        "gross income",
    ]
    assert not plan("What weight applies to bonds?")
    doc = passage("a", "Cash is the most liquid financial asset.")
    doc.metadata["expanded_text"] = "x" * 1000
    result, trace = EvidencePlanner([]).complete(["cash"], [doc], 5, None)
    assert result[0].metadata["expanded_text"] == doc.page_content
    assert trace["refocused"] == ["a"]


def test_fact_positions_and_legacy(monkeypatch):
    monkeypatch.setenv("EVAL_CITATION_PROTOCOL", "positions")
    text = "1) TLDR\n- Loss is -2.3%. [ctx 7] Ask for a date.\n\nCitations: [source=a chunk_id=b]\n2) Key Facts\nAsk for a date."
    spans = cp.fact_spans(text)
    assert [s["text"] for s in spans] == ["Loss is -2.3%", "Ask for a date", "Ask for a date"]
    assert all(text[s["start"] : s["end"]] == s["text"] for s in spans)
    assert (
        _compute_numeric_consistency(answer=text, contexts=[], tolerance=0.01)["total_numbers"] == 1
    )
    monkeypatch.setenv("EVAL_CITATION_PROTOCOL", "legacy")
    assert (
        _compute_numeric_consistency(answer=text, contexts=[], tolerance=0.01)["total_numbers"] == 2
    )


def test_invalid_judge_indices_fail_closed(monkeypatch):
    monkeypatch.setenv("EVAL_CITATION_PROTOCOL", "positions")

    class Judge:
        def invoke(self, text):
            assert len(json.loads(text)["facts"]) == 2
            return '{"supported_ids":[0,0]}'

    monkeypatch.setattr(cp, "_thread_local_judge_llm", Judge)
    result = cp._judge_one_sample(
        index=1, sample={"answer": "One. Two.", "contexts": ["Two."]}, used_mode="llm"
    )
    assert result.errored and not result.judged
