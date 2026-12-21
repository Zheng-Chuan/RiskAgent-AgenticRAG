"""Synthetic, non-financial controls for scope-preserving companion selection."""

import pytest
from langchain_core.documents import Document

from riskagent_agenticrag.llm.generate import evidence_windows
from riskagent_agenticrag.rag.companion import CompanionIndex
from riskagent_agenticrag.rag.evidence_plan import EvidencePlanner, plan


def section(n, text, **fields):
    meta = {
        "chunk_id": f"part-{n}",
        "source": "manual",
        "parent_id": "unit",
        "chunk_index": n,
        "page": 1,
        "document_version": "v3",
        "snapshot_id": "issue",
    }
    return Document(page_content=text, metadata={**meta, **fields})


def handbook():
    context = section(
        1, "A specialist checks the area for excessive temperatures. " * 11 + "\nCooling systems"
    )
    heading = section(2, "Cooling systems\nUse the following operating instructions.")
    label = section(
        3, "WCS, Water Cooling System: regulates pump temperature. " + "Precautions. " * 55
    )
    fillers = [section(n, "Unrelated technical guidance. " * 30) for n in range(4, 8)]
    projected = label.model_copy(deep=True)
    projected.metadata.pop("chunk_index")
    return [context, heading, label], [projected, *fillers]


@pytest.mark.parametrize("query", ["Define WCS", "What does WCS mean?", "Could you explain WCS？"])
def test_visible_heading_from_verified_source_even_after_projection(query):
    catalog, docs = handbook()
    old = [*docs[:-1], catalog[0]]
    assert not any("Cooling systems" in t for _, _, t in evidence_windows(old))
    planner = EvidencePlanner(catalog)
    result, inserted = planner.chapter_context(query, docs, 5)
    assert inserted == "part-1"
    assert len(result) == 5 and result[0] is docs[0]
    assert any(d is catalog[0] and t == d.page_content for d, _, t in evidence_windows(result))
    assert planner.chapter_context(query, result, 5) == (result, None)
    assert "chunk_index" not in docs[0].metadata


@pytest.mark.parametrize(
    "changed",
    [
        "body",
        "parent_id",
        "source",
        "chunk_index",
        "snapshot_id",
        "document_version",
        "duplicate",
        "gap",
        "unseen",
        "heading",
    ],
)
def test_untrusted_or_ambiguous_resolution_preserves_existing_results(changed):
    catalog, docs = handbook()
    if changed == "body":
        docs[0].page_content += "!"
    elif changed == "duplicate":
        catalog.append(catalog[-1])
    elif changed == "gap":
        catalog.pop(1)
    elif changed == "unseen":
        docs[0].metadata["expanded_text"] = "Unrelated chapter."
    elif changed == "heading":
        catalog[0].page_content = "Line of descriptive text. " * 50 + "\nCooling systems"
    else:
        docs[0].metadata[changed] = "other"
    assert EvidencePlanner(catalog).chapter_context("Define WCS", docs, 5) == (docs, None)


@pytest.mark.parametrize(
    "q",
    [
        "Compare printed tickets versus digital tickets",
        "How do printed tickets differ from digital tickets?",
        "Please contrast printed tickets with digital tickets.",
    ],
)
def test_compare_paraphrases(q):
    assert plan(q) == ["printed tickets", "digital tickets"]
    assert not plan("Compare print and digital and voice")


@pytest.mark.parametrize("axis", ["column", "row"])
def test_edition_bound_table_axes(axis):
    anchor = section(1, "Annual delivery status for tier 7")
    fallback = section(2, "Other topics.")
    q = "What is the delivery status for tier 7 in 2025 version 3?"
    text = (
        "| Delivery status | FY2025 |\n| Tier 7 | 50 |"
        if axis == "column"
        else "| Delivery status | Tier 7 |\n| FY2025 | 50 |"
    )
    right = section(3, text, chunk_type="table")
    wrong = section(4, text.replace("2025", "2024").replace("50", "2025"), chunk_type="table")
    docs = [anchor, fallback]
    selected = CompanionIndex([wrong, right]).include(q, docs, 2)
    assert selected[1].metadata["chunk_id"] == "part-3"
    assert CompanionIndex([wrong]).include(q, docs, 2) == docs
    mislabeled = section(8, text.replace("Tier 7", "Bucket 7"), chunk_type="table")
    assert CompanionIndex([mislabeled]).include(q, docs, 2) == docs
    assert CompanionIndex([right]).include(q.replace("version 3", "version 4"), docs, 2) == docs
    ambiguous = section(5, text.replace("50", "51"), chunk_type="table")
    assert CompanionIndex([ambiguous, right]).include(q, docs, 2) == docs
    for key in ("source", "parent_id", "page", "document_version", "snapshot_id"):
        stale = right.model_copy(deep=True)
        stale.metadata[key] = "changed"
        assert CompanionIndex([stale]).include(q, docs, 2) == docs
