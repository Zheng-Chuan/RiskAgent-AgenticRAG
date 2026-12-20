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


def test_definition_by_function_beats_duplicate_abbreviation():
    board = passage(
        "registry", "The Banking Board develops supervisory guidance for licensed institutions."
    )
    board.metadata.update(document_version="v2", content_hash="hash", title="supervisory guidance")
    docs = [
        passage("top", "BB Banking Board"),
        passage("list", "BB Banking Board"),
        passage("terms", "Annual report"),
    ]
    docs[-1].metadata["indexing_sources"] = ["overview_phrase"]
    result, trace = EvidencePlanner([]).complete(["Banking Board"], docs, 3, lambda: [board])
    assert trace["inserted"] == ["registry"]
    assert result[0] == docs[0]
    # Only an original mention is kept over a non-matching overview.
    assert result[2] == docs[1]


def test_eligibility_prefers_consequence_over_heading():
    docs = [passage("intro", "Testing requirements")]
    heading = passage("title", "See the market eligibility test.")
    rule = passage(
        "rule", "Instruments not passing the market eligibility test are deemed non-tradable."
    )
    _, trace = EvidencePlanner([heading, rule]).complete(["market eligibility"], docs, 3, None)
    assert trace["inserted"] == ["rule"]


def test_only_verified_row_labels_and_metric_sections():
    from riskagent_agenticrag.rag.companion import focus_metric
    from riskagent_agenticrag.tenor_matrix import exact_answer

    q = "What liquidity horizon bucket boundaries follow 0<=t<1?"
    a = "|0≤t<1|1≤t<∞|"
    b = "|0≤t<1|1≤t<3|3≤t<∞|"
    labels = "(X) 0≤t<1 1≤t<∞\n(Y) 0≤t<1 1≤t<4 4≤t<∞"
    answer = exact_answer(q, [a, b, labels])
    assert "Row (X) has 2 buckets" in answer and "Row (Y)" not in answer
    text = "bucket 3 75%\n41.5 Reference credit spread vega risk factors for a given bucket\nRisk weights for reference credit spread volatilities are set to 85%."
    source = passage("paper", text)
    question = "Which reference credit spread vega risk weight applies?"
    item = focus_metric(question, [source])[0]
    context = item.metadata["expanded_text"]
    assert "75%" not in context and item.page_content == source.page_content
    assert "section 41.5" in exact_answer(question, [context])
    assert focus_metric(question + " and delta", [source]) == [source]


def test_versioned_term_must_be_explicit_and_unambiguous():
    from riskagent_agenticrag.llm.generate import _versioned_term

    original = "The Financial Disclosure Rules (FDR II) govern annual disclosures."
    query = "What is FDR II?"
    assert original in _versioned_term(query, [original, original.replace("II", "III")])
    assert _versioned_term(query, [original.replace("II", "III")]) is None
    assert _versioned_term(query, [original, original.replace("annual", "monthly")]) is None


def test_comparison_retrieves_a_joint_explanation():
    doc = passage(
        "definition",
        "The boundary between spot trades and forward trades concerns immediate delivery as opposed to delivery at a future date.",
    )
    docs = [passage("generic", "Spot trades are a class of financial transactions.")]
    result, trace = EvidencePlanner([doc]).complete(
        ["spot trades", "forward trades"], docs, 3, None
    )
    assert result[1].page_content == doc.page_content
    assert trace["contrast"] == "definition"


def test_exact_concept_rejects_different_acronym_and_conflict():
    from riskagent_agenticrag.llm.generate import _exact_concept

    line = "The BalAD (Balance Adjustment) is a change based on the daily balance."
    name = "What is BalAD?"
    assert line in _exact_concept(name, [line])
    assert _exact_concept(name, [line.replace("BalAD", "BallAD")]) is None
    assert _exact_concept(name, [line, line.replace("daily", "monthly")]) is None
    assert _exact_concept(
        "What is adverse risk?",
        ["- Adverse risk: occurs when credit improves but the portfolio loses value."],
    )


def test_formula_is_supporting_material_only():
    term = passage("terms", "Annual cash flow is the net sum of transactions in the last year.")
    term.metadata.update(title="Annual cash flow", document_version="v1", content_hash="cash")
    application = passage(
        "formula", "The ratio is calculated from annual cash flow and liabilities."
    )
    result, trace = EvidencePlanner([application]).complete(
        ["annual cash flow (ACF)"], [passage("intro", "Overview")], 5, lambda: [term]
    )
    assert trace["inserted"] == ["terms", "formula"]
    assert result[2].metadata["evidence_origin"] == "application"
