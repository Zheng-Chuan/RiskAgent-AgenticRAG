from langchain_core.documents import Document
from riskagent_agenticrag.rag.source_answers import maturity_weights, eligibility_test, scoped_input
from riskagent_agenticrag.rag.evidence_plan import _related_glossary


def test_maturity_columns_and_conflicting_weights():
    q = "What risk weight applies at a coupon of less than 5% for maturity 1 to 2 years versus 2 to 3 years?"
    table = (
        "| Coupon less than 5% | Risk weight |\n| 1 to 2 years | 1.20% |\n| 2 to 3 years | 3.10% |"
    )
    assert "higher" in maturity_weights(q, [table])
    assert maturity_weights(q, [table.replace("5%", "4%")]) is None
    assert maturity_weights(q, [table, table.replace("1.20%", "9.10%")]) is None
    assert maturity_weights(q, [table.replace("2 to 3", "3 to 4")]) is None


def test_complete_criterion_with_consequence():
    criteria = (
        "The fund eligibility test (FET). This test requires audited statements for the past year."
    )
    effect = "Funds that do not meet the requirements for the fund eligibility test are deemed ineligible."
    assert eligibility_test("What is fund eligibility?", [criteria]) is None
    assert "audited" in eligibility_test("What is fund eligibility?", [criteria, effect])


def test_scoped_input_requires_agreeing_terms():
    definition = "Annual loss (AL) is the loss over the last twelve months."
    scope = "The ABC must be calculated by banks. These are sets of inputs: (a) estimated annual loss (AL); (b) price."
    question = "What is annual loss in ABC?"
    assert scoped_input(question, [definition, scope])
    assert not scoped_input(question, [definition, scope.replace("(AL)", "(XX)")])


def test_neighbor_must_share_parent_and_subject():
    anchor = Document(
        page_content="BAC , Basic Asset Charge: a charge for assets.",
        metadata=dict(source="s", chunk_id="a", chunk_index=3, parent_id="p"),
    )
    related = Document(
        page_content="SAC , Special Asset Charge, unlike the basic charge.",
        metadata=dict(source="s", chunk_id="b", chunk_index=4, parent_id="p"),
    )
    assert _related_glossary(anchor, [anchor, related], "BAC") == related
    related.metadata["parent_id"] = "other"
    assert _related_glossary(anchor, [anchor, related], "BAC") is None
