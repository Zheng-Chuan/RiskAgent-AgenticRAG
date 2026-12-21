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


def test_scoped_operations_require_unique_visible_and_version_matched_prose():
    question = "What is reconciliation in treasury?"
    seed = [doc("anchor", "Treasury policy."), doc("other", "Notes.")]
    step = doc("evidence", "Treasury. Reconciliation: the process of matching two independent cash ledgers.")
    wrong = doc("another", step.page_content.replace("Treasury", "Logistics"))
    planner = EvidencePlanner([step, wrong])
    assert planner.complete_operation(question, seed, 2) == ([seed[0], step], "evidence")
    assert planner.complete_operation(question, seed, 1) == (seed, None)
    assert EvidencePlanner([step, step]).complete_operation(question, seed, 2) == (seed, None)
    step.metadata["document_version"] = "retired"
    assert planner.complete_operation(question, seed, 2) == (seed, None)
    step.metadata = {**step.metadata, "document_version": None, "expanded_text": "Treasury."}
    assert planner.complete_operation(question, seed, 2) == (seed, None)


def test_scoped_operation_requires_operand_and_scope_in_same_sentence():
    q = "What is the role of scaling factors in sizing?"
    seed = [doc("anchor", "Sizing includes scaling factors."), doc("other", "Notes.")]
    missing = doc("apart", "Sizing is important. The process is scaling volume.")
    source = doc("adjacent", "Sizing is performed by scaling volume to a common unit.")
    planner = EvidencePlanner([missing, source])
    assert planner.complete_operation(q, seed, 2) == ([seed[0], source], "adjacent")


def test_chapter_context_respects_parent_edition_and_continuity():
    def section(n,body):
        return Document(page_content=body, metadata=dict(chunk_index=n,parent_id="guide",
            chunk_id=str(n),source="handbook",document_version="2"))
    root = section(5,"The guide explains when to adjust a bid and why the desk may charge a fee.\n\nPrice adjustments")
    heading = section(6,"Price adjustments\n\nExamples")
    entry = section(7,"BPA, Bid Price Adjustment: reflects transaction costs.")
    other = section(9,"Unrelated risks.")
    seed = [entry,other]
    q = "Define BPA"
    planner = EvidencePlanner([root,heading,entry,other])
    assert planner.chapter_context(q,seed,3)[1]=="5"
    assert EvidencePlanner([root,entry]).chapter_context(q,seed,3)[1] is None
    root.metadata["document_version"]="1"
    assert planner.chapter_context(q,seed,3)[1] is None


def test_unique_topic_overview_survives_scoped_retrieval():
    step = doc("op","Treasury. Reconciliation: the process of matching two independent cash ledgers.")
    intro=doc("intro","Overview of reconciliation and treasury workflows.")
    intro.metadata["indexing_sources"]=["overview_phrase"]
    docs=[doc("anchor","Ledgers."),doc("dup","Summary."),intro]
    proposal,cid=EvidencePlanner([step]).complete_operation("What is reconciliation in treasury?",docs,3)
    assert cid=="op" and proposal == [docs[0],step,intro]
