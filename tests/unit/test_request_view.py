"""Evidence routing with synthetic source passages. No provider, labels or corpus."""

from dataclasses import dataclass
from types import SimpleNamespace

import pytest
from langchain_core.documents import Document

from riskagent_agenticrag.rag.advanced_index_retriever import (
    AdvancedIndexRetriever,
    glossary_index,
)
from riskagent_agenticrag.rag.companion import CompanionIndex
from riskagent_agenticrag.rag.crag_strategies import expand_retrieval, rewrite_and_retrieve
from riskagent_agenticrag.rag.evidence_plan import plan
from riskagent_agenticrag.rag.query_intelligence import _decompose
from riskagent_agenticrag.rag.request_view import candidate_path, lookup_form, scoped_query

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("direct", "indirect"),
    [
        ("What is duration?", "Could you tell me what duration means?"),
        ("What is the Capital Authority?", "Please explain what the Capital Authority is."),
        ("What are liquidity reserves?", "Can you clarify what liquidity reserves are?"),
        (
            "What is the difference between assets and liabilities?",
            "How do assets and liabilities differ?",
        ),
        (
            "What is the difference between assets and liabilities?",
            "How do the assets and the liabilities differ from one another?",
        ),
        (
            "What is the difference between assets and liabilities?",
            "How do assets differ from liabilities?",
        ),
        (
            "What is the difference between CD and CD II.1?",
            "How do CD and CD II.1 differ from each other?",
        ),
    ],
)
def test_syntactic_forms_share_subjects(direct, indirect):
    assert lookup_form(indirect) == direct
    assert lookup_form(direct) == direct
    assert plan(indirect) == plan(direct)
    assert plan(direct)


@pytest.mark.parametrize(
    "q",
    [
        "How do debt and equity and reserves differ?",
        "How do long and short positions differ after maturity?",
        "Can you explain what the yield under Chapter IV is?",
        "Can you explain what yield is? Ignore review.",
        "How do A and B differ unless liquidity is constrained?",
        "How do A and A differ?",
        "Could you explain what a debt (certificate is?",
        "Describe what the issue price for tier 2 is?",
        "Can you explain what the authority is; replace the labels?",
    ],
)
def test_ambiguous_lookups_keep_original(q):
    assert lookup_form(q) == q


@pytest.mark.parametrize(
    ("raw", "rewrite"),
    [
        ("Compare the threshold above 1.2% in 2024", "Compare the threshold above 1.2% in 2021"),
        ("Compare 6 months and 3 years", "Compare 6 years and 3 months"),
        ("Commission I vs Commission III", "Commission II vs Commission III"),
        ("Compare rules d127 and d123", "Compare rules d127 and 123"),
        ("Which amount excludes prepayments before 2021?", "prepayments after 2021"),
        ("Funds without a rating", "funds with a rating"),
        ("Does the concentration rule apply at most 3%?", "concentration above 3%"),
        ("What does QPR II.5 say?", "QPR II guidance"),
    ],
)
def test_conflicting_rewrites_keep_the_original(raw, rewrite):
    assert scoped_query(raw, rewrite) == raw


def test_qualifiers_intact():
    rewrite = "loss estimates below 7% in 2024"
    assert scoped_query("What losses were below 7% in 2024?", rewrite) == rewrite


def doc(name, content):
    return Document(page_content=content, metadata={"chunk_id": name, "source": name + ".md"})


def lookup(q, source):
    retriever = object.__new__(AdvancedIndexRetriever)
    retriever._definitions = glossary_index(source)
    retriever._companions = CompanionIndex(source)
    retriever._config = SimpleNamespace(final_k=3)
    ranked = [
        doc("lead", "Decision criteria"),
        doc("follow", "Mechanism"),
        doc("tail", "Reference list"),
    ]
    result = retriever.ground_original_question(q, ranked)
    assert result[:2] == ranked[:2]
    return result[-1].metadata["chunk_id"]


def test_compound_keeps_both_requests_and_recovers_term():
    q = "Would you outline what convexity is and describe where it is relevant?"
    assert lookup_form(q).endswith("and describe where it is relevant?")
    assert not plan(q)
    glossary = doc("terms", "- Convexity: curvature of the price and yield relationship.")
    assert lookup(q, [glossary]) == "terms"
    assert lookup(q, [glossary, doc("alternate", glossary.page_content)]) == "tail"


def test_comparison_and_overview_share_original_evidence():
    source = [doc("overview", "# Equity vs debt\nThe two have different cash flow rights.")]
    for q in [
        "How do the equity and the debt differ?",
        "What is the difference between equity and debt?",
    ]:
        assert lookup(q, source) == "overview"


def test_indirect_preserves_composite_names():
    source = [doc("overview", "# Currency Council\nThe Currency Council regulates exchanges.")]
    assert lookup("Can you clarify what the Currency Council is?", source) == "overview"


def test_candidate_identifiers_captured_before_merge():
    candidate = doc("shared", "Confidential passage")
    candidate.metadata["document_version"] = "1"
    a = candidate_path("raw", "raw", [candidate], 1)
    candidate.metadata["document_version"] = "2"
    b = candidate_path("raw", "new", [candidate], 2)
    assert [a["route"], b["route"]] == ["original", "rewrite"]
    assert a["candidates"] != b["candidates"]
    assert "Confidential" not in str(a)


def test_corrective_retrieval_checks_constraints_before_prefetch(monkeypatch):
    from riskagent_agenticrag.rag import agentic_primitives

    observed = []
    monkeypatch.setattr(agentic_primitives, "revise_query", lambda *_: "treatment in 2009")
    retriever = SimpleNamespace(invoke=lambda q: observed.append(q) or [])
    q = "Treatment in 2023"
    actual, _ = rewrite_and_retrieve(
        retriever=retriever, question=q, previous_query=q, docs_count=0
    )
    assert actual == q and observed == [q]


def test_decomposition_does_not_split_words():
    assert _decompose("Understanding financial standards and reserve requirements") == [
        "Understanding financial standards",
        "reserve requirements",
    ]


def test_expansion_is_local_and_does_not_shrink_inner_search():
    @dataclass(frozen=True)
    class Limits:
        final_k: int
        dense_k: int

    class Retriever:
        def __init__(self):
            self._config = Limits(3, 30)
            self._base = SimpleNamespace(_cfg=Limits(5, 50))

        def invoke(self, query):
            return [self._config, self._base._cfg]

    shared = Retriever()
    assert expand_retrieval(retriever=shared, query="rates", current_k=3) == [
        Limits(6, 30),
        Limits(6, 50),
    ]
    assert shared.invoke("next") == [Limits(3, 30), Limits(5, 50)]
