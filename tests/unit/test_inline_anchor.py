"""Metadata must not be scored as a financial figure or authorize a different source."""
import pytest

from riskagent_agenticrag.rag.agentic_primitives import build_claims_from_answer
from riskagent_agenticrag.validators.gates import evidence_gate

TEXT = "The threshold for changes in implied volatility is 12%."
REF = "(source: docs/policy7.pdf, chunk_id=policy7.pdf:512ab)"
EVIDENCE = [
    dict(evidence_id="ev_a", source="docs/policy7.pdf", chunk_id="policy7.pdf:512ab",
         start_index=0, snippet=TEXT, text=TEXT),
    dict(evidence_id="ev_b", source="docs/policy8.pdf", chunk_id="policy8.pdf:631bc",
         start_index=0, snippet=TEXT.replace("12", "99"), text=TEXT.replace("12", "99")),
]


def test_resolve_each_line_independently():
    other = REF.replace("policy7", "policy8").replace("512ab", "631bc")
    report = f"- {TEXT} {REF}\n- {TEXT.replace('12', '99')} {other}"
    claims = build_claims_from_answer(report, evidence_set=EVIDENCE)
    assert claims[0]["statement"] == TEXT
    assert [claim["evidence_ids"] for claim in claims] == [["ev_a"], ["ev_b"]]
    assert evidence_gate(claims, EVIDENCE) is None


@pytest.mark.parametrize("citation", [
    REF.replace("docs/policy7", "docs/policy8"), REF.replace("512ab", "unknown"), REF + " (source: x, chunk_id=y)",
])
def test_unknown_or_mixed_identity_cannot_fall_back_to_similarity(citation):
    claims = build_claims_from_answer(f"{TEXT} {citation}", evidence_set=EVIDENCE)
    assert evidence_gate(claims, EVIDENCE)["category"] == "evidence_missing"


@pytest.mark.parametrize("statement", [TEXT.replace("12", "99") + " " + REF, TEXT + " " + REF + " 99%",
                                       TEXT * 8 + " " + REF + " 99%"])
def test_identifiers_do_not_exempt_real_numbers(statement):
    claims = build_claims_from_answer(statement, evidence_set=EVIDENCE)
    assert evidence_gate(claims, EVIDENCE)["category"] == "evidence_numeric_mismatch"


@pytest.mark.parametrize("ref", [
    "(来源: policy7.pdf:512ab)", "（来源：policy7.pdf:512ab）", "(source: policy7.pdf:512ab)",
])
def test_short_ref_must_match_exactly_one_chunk(ref):
    claims = build_claims_from_answer(f"{TEXT} {ref}", evidence_set=EVIDENCE)
    assert claims[0]["evidence_ids"] == ["ev_a"]
    assert claims[0]["statement"] == TEXT
    assert evidence_gate(claims, EVIDENCE) is None
    ambiguous = [*EVIDENCE, dict(EVIDENCE[0], source="other", evidence_id="ev_c")]
    claims = build_claims_from_answer(f"{TEXT} {ref}", evidence_set=ambiguous)
    assert evidence_gate(claims, ambiguous)["category"] == "evidence_missing"


def test_missing_doc_does_not_authorize_removing_a_number():
    claims = build_claims_from_answer(f"{TEXT} (来源: 987.22%)", evidence_set=EVIDENCE)
    assert evidence_gate(claims, EVIDENCE)["category"] == "evidence_missing"
