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


def test_numbered_definition_binds_inline_alias_and_ignores_unasked_rules():
    from riskagent_agenticrag.rag.source_answers import numbered_definition

    text = "8.1 Profit and loss (P&L) margin (PM): a measure of net revenues.\n8.2 Further rules."
    assert "net revenues" in numbered_definition("Define PnL margin", [text])
    assert not numbered_definition("Define PnL", [text])
    assert not numbered_definition("Define PM", [text, text.replace("net", "gross")])
    assert not numbered_definition("Define PM", [text.replace("8.2", "Except under")])


def test_scoped_definition_preserves_counterparty_and_proxy_rule():
    definition = "Probability of default (PD) is the likelihood of default over a specified horizon."
    scope = (
        "Regulatory ABC must be calculated from losses resulting from default of the counterparty. "
        "These are sets of inputs: (a) term structure of market-implied probability of default (PD); "
        "The term structure of market-implied PD must be estimated from credit spreads observed in the markets. "
        "For counterparties whose credit is not actively traded (ie illiquid counterparties), "
        "the market-implied PD must be estimated from proxy credit spreads."
    )
    q = "What is probability of default in ABC?"
    answer = scoped_input(q, [scope, definition])
    assert "for the counterparty" in answer and "proxy credit spreads" in answer
    assert not scoped_input(q, [scope.replace("counterparty", "bank"), definition])


def test_definition_keeps_qualifier_and_excludes_separate_procedure():
    from riskagent_agenticrag.rag.source_answers import explicit_definition

    question = "What is gross cash flow (GCF)?"
    sentence = "GCF for a branch is defined as the gross cash flow before taxes."
    assert explicit_definition(question, [sentence + " Report it weekly."]) == "1) TLDR\n- " + sentence
    for doc in ("Sometimes " + sentence, sentence[:-1], sentence + " Except when insolvent.",
                "GCF is defined as the guaranteed collateral fund."):
        assert explicit_definition(question, [doc]) is None


def test_explicit_definition_defers_on_scope_conflict_or_multipart():
    from riskagent_agenticrag.rag.source_answers import explicit_definition

    q = "Define gross cash flow (GCF)"
    a = "GCF is defined as gross cash flow after fees."
    b = a.replace("after", "before")
    assert explicit_definition(q, [a, b]) is None
    assert explicit_definition(q, [a, "Green climate fund (GCF)"]) is None
    assert explicit_definition(q + " and explain the assumptions", [a]) is None
    assert explicit_definition(q.replace("gross", "net"), [a]) is None
