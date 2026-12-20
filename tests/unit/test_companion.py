from langchain_core.documents import Document
from riskagent_agenticrag.rag.companion import CompanionIndex


def document(cid, text, page=1, source="a", kind="text"):
    return Document(
        page_content=text, metadata=dict(source=source, page=page, chunk_id=cid, chunk_type=kind)
    )


def test_page_link_and_immutable_rankings():
    anchor = document("a1", "Reform adoption status under clearing requirements")
    unrelated = document("b1", "Clearing requirements by country", source="b", kind="table")
    other_page = document("a2", "Clearing requirements by country", page=2, kind="table")
    related = document("a3", "Clearing requirements by country", kind="table")
    docs = [anchor, document("c", "other", source="c")]
    query = "What was the status of clearing requirements?"
    assert CompanionIndex([other_page, unrelated]).include(query, docs, 2) == docs
    index = CompanionIndex([related, unrelated])
    assert index.include(query, docs, 1) == docs
    result = index.include(query, docs, 2)
    assert result[0] is anchor and result[1].metadata["chunk_id"] == "a3"
    assert index.include(query, result, 2) == result
    assert "indexing_sources" not in related.metadata
    assert index.include("What was the status of delta clearing requirements?", docs, 2) == docs


def test_unique_original_subject():
    term = document("1", "# Risk guide\n- Settlement exposure")
    docs = [document("2", "Settlement"), document("3", "exposure")]
    question = "What is settlement exposure?"
    assert CompanionIndex([term]).include(question, docs, 2)[1].metadata["chunk_id"] == "1"
    assert (
        CompanionIndex([term, document("4", term.page_content)]).include(question, docs, 2) == docs
    )
    assert CompanionIndex([term]).include("Explain counterparty risk", docs, 2) == docs


def test_compound_term_from_independent_source():
    docs = [document("a", "Collateral"), document("b", "margin")]
    phrase = document("d", "Initial margin (IM) secures obligations.", source="z")
    acronym = document("c", "IM means something else", source="b")
    index = CompanionIndex([phrase, acronym])
    result = index.include("What is initial margin (IM)?", docs, 2)
    assert result[0] is docs[0] and result[1].metadata["chunk_id"] == "d"
    assert index.include("What is variation margin (VM)?", docs, 2) == docs


def test_weight_companion_stays_with_parent():
    meta = {"source": "paper", "page": 2, "parent_id": "p"}
    anchor = Document(
        page_content="Reference credit spread vega risk for the current credit exposure bucket",
        metadata=dict(meta, chunk_id="a", chunk_index=4),
    )
    rule = Document(
        page_content="for the current credit exposure bucket Risk weights for reference credit spread volatilities are set to 60%.",
        metadata=dict(meta, chunk_id="b", chunk_index=5),
    )
    question = "Reference credit spread vega risk weight?"
    assert (
        CompanionIndex([anchor, rule]).include(question, [anchor], 2)[1].metadata["chunk_id"] == "b"
    )
    rule.metadata["parent_id"] = "other"
    assert CompanionIndex([anchor, rule]).include(question, [anchor], 2) == [anchor]


def test_legacy_projection_requires_an_unambiguous_exact_anchor_and_sibling():
    meta = {"source": "paper", "page": 2, "parent_id": "p", "document_version": "v1"}
    anchor = Document(
        page_content="Reference credit spread vega risk for the current credit exposure bucket",
        metadata=dict(meta, chunk_id="a", chunk_index=0),
    )
    rule = Document(
        page_content="for the current credit exposure bucket Risk weights for reference credit spread volatilities are set to 60%.",
        metadata=dict(meta, chunk_id="b", chunk_index=1),
    )
    legacy = Document(page_content=anchor.page_content, metadata=dict(meta, chunk_id="a"))
    question = "Reference credit spread vega risk weight?"
    idx = CompanionIndex([anchor, rule])
    assert idx.include(question, [legacy], 2)[1].metadata["chunk_id"] == "b"
    assert "chunk_index" not in legacy.metadata
    for key in (*meta, "chunk_id", "chunk_index"):
        wrong = Document(page_content=legacy.page_content, metadata={**legacy.metadata, key: "other"})
        assert idx._weight_rule(question, [wrong]) is None
    for extra in (rule, anchor):
        assert CompanionIndex([anchor, rule, extra])._weight_rule(question, [legacy]) is None
    legacy.page_content += " changed"
    assert idx._weight_rule(question, [legacy]) is None


def test_reapplying_phrase_selection_does_not_evict_the_best_source():
    anchor = document("a1", "An unrelated ranked seed")
    a = document("b", "Initial margin. Initial margin.", source="B")
    b = document("c", "Initial margin example. Initial margin example.", source="C")
    index = CompanionIndex([a, b])
    question = "What is initial margin?"
    first = index.include(question, [anchor], 2)
    assert first[-1].metadata["chunk_id"] == "b"
    # Simulate a persisted projection with no indexing_sources metadata.
    assert index.include(question, [anchor, a], 2) == [anchor, a]
    assert index.include(question, first, 2) == first
