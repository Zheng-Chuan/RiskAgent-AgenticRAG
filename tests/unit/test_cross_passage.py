from langchain_core.documents import Document
from riskagent_agenticrag.rag.companion import CompanionIndex
from riskagent_agenticrag.rag.evidence_plan import _explanatory_neighbor
from riskagent_agenticrag.rag.source_answers import event_date, sensitivity_use
from riskagent_agenticrag.tenor_matrix import exact_answer


def doc(text, key, **meta):
    return Document(
        page_content=text,
        metadata={"source": "manual", "chunk_id": key, "parent_id": "chapter", **meta},
    )


def test_date_requires_unique_matching_milestone():
    q = "When was FMA finalized?"
    sentence = "Financial Market Act (FMA) is a new framework. Finalised in March 2015. Revised in May 2018."
    assert "March 2015" in event_date(q, [sentence])
    assert not event_date(q, [sentence.replace("FMA", "ABC")])
    assert not event_date(q, [sentence, "FMA was finalized in July 2016."])


def test_glossary_requires_definition_and_use():
    q = "What is Beta and when is it relevant?"
    glossary = "- Beta: sensitivity to volatility."
    example = "Beta, b, is defined as the change in the market value of the option X as a result of a small amount of change to the implied volatility."
    assert not sensitivity_use(q, [glossary])
    assert "option" in sensitivity_use(q, [glossary, example])
    assert not sensitivity_use(q, [glossary, example.replace("Beta", "Gamma")])


def test_cross_document_expansion_is_bound_to_parent_and_acronym():
    anchor = doc("More details", "a")
    official = doc(
        "The InvAC (Investment Asset Cost) is the annual rate on a trading portfolio.", "b"
    )
    adjacent = doc("The investment rate on a trading portfolio includes dividends.", "c")
    assert _explanatory_neighbor(anchor, official, "InvAC", [adjacent]) == adjacent
    assert not _explanatory_neighbor(anchor, official, "InAC", [adjacent])
    adjacent.metadata["parent_id"] = "other"
    assert not _explanatory_neighbor(anchor, official, "InvAC", [adjacent])


def test_cross_page_weight_verifies_unique_header_and_version():
    q = "What risk weight applies to reference credit spread vega in bucket 5?"
    overlap = "the proportional shift to all reference names"
    lead = doc(
        "Bucket 4 5 6\n12.34 Reference credit spread vega risk factors for a given bucket "
        + overlap,
        "a",
        page=4,
        chunk_index=1,
    )
    following = doc(
        overlap + " Risk weights for reference credit spread volatilities are set to 80%.",
        "b",
        page=4,
        chunk_index=2,
    )
    table = doc("| 4 | 5 | 6 |\n| 1% | 2% | 3% |", "c", page=4, chunk_type="table")
    title = doc("Risk weights for reference credit spread delta risk Table 2", "d", page=3)

    def result():
        return CompanionIndex([lead, following, table, title]).include(q, [lead], 4)

    assert len(result()) == 4
    title.metadata["document_version"] = "future"
    assert len(result()) < 4


def test_column_range_only_with_verified_header():
    q = "Liquidity horizon bucket boundaries beginning 0<=t<2?"
    rows = ["|0≤t<2|2≤t<3|3≤t<∞|", "|0≤t<2|2≤t<∞|"]
    source = "Row Bucket\n1 2 3\n(X) 0≤t<2 2≤t<3 3≤t<∞"
    assert "columns 1 to 3" in exact_answer(q, rows + [source])
    assert "columns" not in exact_answer(q, rows + [source.replace("1 2 3", "1 3 4")])


def test_navigation_heading_cannot_satisfy_definition():
    from riskagent_agenticrag.rag.evidence_plan import _definition

    assert not _definition(
        "Further information:\nFramework III: Finalising new standards", {"framework iii"}
    )
    assert _definition("- Framework III: international transmission standards.", {"framework iii"})


def test_explicit_term_beats_longer_spelling_and_has_one_citation():
    from riskagent_agenticrag.llm.generate import _exact_concept
    from riskagent_agenticrag.rag.agentic_primitives import attach_citations_to_each_paragraph

    exact = (
        "The BalTR (Balance Transfer Rule) is the rule for mark -to-market changes in the account."
    )
    other = "BallTR is the rule for changes to the account when trading abroad."
    answer = _exact_concept("What is BalTR?", [other, exact])
    assert "mark-to-market" in answer
    citations = [
        dict(source="manual", chunk_id=str(i), text=t) for i, t in enumerate([other, exact])
    ]
    final = attach_citations_to_each_paragraph(answer, citations)
    assert "chunk_id=1" in final and "chunk_id=0" not in final


def test_applicability_requires_both_rows_and_exact_header():
    table = "|0≤t<1|1≤t<∞|\n|0≤t<1|1≤t<3|3≤t<∞|"
    labels = "Table 3\nRow Bucket\n1 2 3\n(A) 0≤t<1 1≤t<∞\n(B) 0≤t<1 1≤t<3 3≤t<∞"
    scope = "For financial risk factors with {} maturity dimension{} (excluding implied volatilities) (t, where t is measured in years), the buckets in row ({}) below must be used."
    question = "What liquidity horizon bucket boundaries follow 0<=t<1?"
    a = scope.format("one", "", "A")
    b = scope.format("several", "s", "B")
    assert "specify" in exact_answer(question, [table, labels, a])
    answer = exact_answer(question, [table, labels, a, b])
    assert "use row (A)" in answer and "use row (B)" in answer and "specify" not in answer


def test_numbered_glossary_restores_child_over_a_parent_index():
    from riskagent_agenticrag.rag.evidence_plan import EvidencePlanner
    from riskagent_agenticrag.llm.generate import evidence_windows

    child = doc(
        "8.4 Trading loss (TL): a measure of portfolio losses\nover a specified period.", "child"
    )
    child.metadata["expanded_text"] = "Trading loss: Reporting requirements and procedures"
    mention = doc("When used for reporting, TL measures are required by management.", "report")
    result, trace = EvidencePlanner([child, mention]).complete(
        ["trading loss (TL)"], [child, mention], 4, None
    )
    assert trace["refocused"] == ["child"]
    assert "specified period" in evidence_windows(result)[0][2]


def test_formula_can_be_recovered_from_a_source_already_in_the_list():
    from riskagent_agenticrag.rag.evidence_plan import EvidencePlanner

    unrelated = doc("Preliminary notes", "intro")
    formula = doc("The formula for the income ratio uses monthly cash flow and taxes.", "formula")
    definition = doc("Monthly cash flow is the net transaction value for a month.", "terms")
    definition.metadata.update(
        source="dictionary", title="monthly cash flow", document_version="v1", content_hash="a"
    )
    result, _ = EvidencePlanner([unrelated, formula]).complete(
        ["monthly cash flow (MCF)"], [unrelated], 5, lambda: [definition]
    )
    assert [d.metadata["chunk_id"] for d in result] == ["intro", "terms", "formula"]


def test_mandate_retains_implementation_constraints():
    from riskagent_agenticrag.llm.generate import _exact_concept

    source = "The Local Board sets reporting standards (see policy) subject to approval by members."
    assert "subject to approval" in _exact_concept("What is the Local Board?", [source])


def test_interval_evidence_requires_unambiguous_caption_and_version():
    from riskagent_agenticrag.tenor_matrix import interval_evidence

    records = [
        dict(source="rules", page=4, parent_id="leaf", document_version="v1",
             snapshot_id="cut", evidence_kind=kind, text=text)
        for kind, text in [
            ("interval_table", "| 0≤t<2 | 2≤t<∞ |"),
            ("labelled_rows", "Table 12\nRow Bucket\n1 2\n(A) 0≤t<2 2≤t<∞"),
            ("row_conditions", "The buckets as set out in Table 12 apply."),
        ]
    ]
    assert interval_evidence(records[::-1]) == records
    for change in (dict(page=5), dict(document_version="v2"), dict(snapshot_id="wrong"),
                   dict(parent_id="other"), dict(source="another"),
                   dict(text="as set out in Table 120")):
        assert not interval_evidence(records[:2] + [{**records[2], **change}])
    assert not interval_evidence(records + [records[0]])
    assert not interval_evidence(records[:2])


def test_scoped_input_cites_definition_and_rule_separately():
    from riskagent_agenticrag.rag.source_answers import scoped_input
    from riskagent_agenticrag.rag.agentic_primitives import attach_citations_to_each_paragraph

    definition = "Probability of default (PD) is the likelihood of default over a specified horizon."
    scope = (
        "Regulatory XYZ must be calculated from losses resulting from default of the counterparty. "
        "These are sets of inputs: (a) term structure of market-implied probability of default (PD);"
    )
    texts = [definition, scope, "Regulatory XYZ is a framework for default of the counterparty."]
    a = scoped_input("What is probability of default in XYZ?", texts)
    rows = [dict(source="doc", chunk_id=str(i), text=t) for i,t in enumerate(texts)]
    linked = attach_citations_to_each_paragraph(a, rows)
    assert linked.index("chunk_id=0") < linked.index("chunk_id=1")
    assert "chunk_id=2" not in linked


def test_general_weight_names_user_bucket_and_rejects_exception():
    heading = "21.12 Reference credit spread vega risk factors for a given bucket"
    scope = "Risk weights for reference credit spread volatilities RW k are set to 81%."
    q = "What risk weight applies to reference credit spread vega in bucket 6?"
    unrelated = "Risk weights for reference credit spread delta risk Table 3\n|6|7|\n|4%|5%|"
    statement = exact_answer(q, [heading + " " + scope, unrelated])
    assert "bucket 6" in statement and "81%" in statement and "4%" not in statement
    assert not exact_answer(q, [heading + " " + scope + " Except for bond exposures.", unrelated])
    assert not exact_answer(q, [heading + " " + scope, unrelated.replace("|6|7|", "|7|8|")])
    assert not exact_answer(q, [heading + " " + scope, unrelated, unrelated])


def test_definition_scope_keeps_counterparty_and_leaves_out_optional_method():
    from riskagent_agenticrag.rag.source_answers import scoped_input

    materials = [
        "Probability of default (PD) is the likelihood of a default over a given time horizon.",
        "Regulatory ABC must be calculated for losses resulting from default of the counterparty. "
        "These are sets of inputs: (a) term structure of market-implied probability of default (PD); "
        "The term structure of market-implied PD must be estimated from credit spreads observed in the markets. "
        "For counterparties whose credit is not actively traded (ie illiquid counterparties), "
        "the market-implied PD must be estimated from proxy credit spreads.",
    ]
    q = "What is probability of default in ABC?"
    direct = scoped_input(q, materials, include_estimation=False)
    assert "counterparty" in direct and "market-implied" in direct
    assert "proxy" not in direct and "proxy" in scoped_input(q, materials)
