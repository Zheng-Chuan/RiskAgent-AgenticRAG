"""Engineering contracts for visible retrieval windows and local citations."""
from langchain_core.documents import Document

from riskagent_agenticrag.rag.agentic_primitives import (
    _claim_paragraphs, attach_citations_to_each_paragraph,
)
from riskagent_agenticrag.rag.evidence_plan import EvidencePlanner, role_request


def test_flat_list_has_distinct_sources_in_claim_order():
    a = "A borrower pledged 20% of its treasury holdings."
    b = "The lender sold 30% of its treasury holdings."
    refs = [dict(text=text, source="book", chunk_id=key)
            for text, key in [(b, "lender"), (a, "borrower")]]
    out = attach_citations_to_each_paragraph(f"1) TLDR\n- {a}\n- {b}", refs)
    assert out.split("\n\n") == [
        "1) TLDR\n- " + a, "Citations: [source=book chunk_id=borrower]",
        "- " + b, "Citations: [source=book chunk_id=lender]",
    ]
    assert attach_citations_to_each_paragraph(out, refs) == out


def test_never_detach_qualification_or_existing_source():
    for block in (
        "- Alpha must comply.\n- Unless a waiver exists.",
        "- Alpha must comply.\n  - Beta is exempt.",
        "- Alpha | Beta.\n- Beta owes 30%.",
        "- Alpha must comply.\n- It has a waiver.",
        "Rules:\n- Alpha must comply.\n- Beta is exempt.",
    ):
        assert _claim_paragraphs(block) == [block]
    old = "- Alpha must comply.\n- Beta is exempt.\n\nCitations: [source=book chunk_id=rules]"
    assert "\n\n".join(_claim_paragraphs(old)) == old


def doc(key, text):
    return Document(page_content=text, metadata={"source": "manual", "chunk_id": key})


def test_scoped_purpose_requires_joint_statement_and_visible_source():
    q = "What role do haircuts play in margin calculation?"
    assert role_request(q) == ("haircuts", "margin calculation")
    assert role_request("What is the role of collateral and rates in pricing?") is None
    seed = [doc("first", "Margin calculation includes haircuts."), doc("other", "Fees.")]
    useful = doc("use", "In margin calculation, haircuts reflect potential valuation losses.")
    weak = doc("list", "Haircuts reflect potential valuation losses. Margin calculation varies.")
    other = doc("scope", "In lending, haircuts reflect potential valuation losses.")
    planner = EvidencePlanner([*seed, weak, other, useful])
    result, trace = planner.complete_role(q, seed, 2)
    assert result == [seed[0], useful] and trace["inserted"] == ["use"]
    assert planner.complete_role(q, result, 2)[0] == result
    assert planner.complete_role(q, seed, 1)[0] == seed
    assert EvidencePlanner([weak, other]).complete_role(q, seed, 2)[0] == seed
    conflict = doc("new", useful.page_content.replace("valuation", "credit"))
    assert EvidencePlanner([useful, conflict]).complete_role(q, seed, 2)[0] == seed
    useful.metadata["expanded_text"] = "Unrelated parent."
    assert planner.complete_role(q, seed, 2)[0] == seed
