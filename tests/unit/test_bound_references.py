"""Keep genuine amounts and scope while binding references to the retrieved passage."""
import pytest

from riskagent_agenticrag.rag.agentic_primitives import build_claims_from_answer
from riskagent_agenticrag.validators.gates import evidence_gate, numeric_consistency_gate

BODY = "The total margin on collateral for overnight settlement is 14%."
SOURCE = "book/archive 2028/notice9.pdf"
CHUNK = "notice9.pdf:23cba4190d"
EV = dict(evidence_id="a", source=SOURCE, chunk_id=CHUNK, start_index=0,
          text="Paragraph 7.15 " + BODY, snippet=BODY)
REF = f"(source: {SOURCE} chunk_id={CHUNK})"


def parse(text, evidence=None):
    return build_claims_from_answer(text, evidence_set=evidence or [EV])


@pytest.mark.parametrize("ref", [REF, f"（来源：{SOURCE}，chunk_id：{CHUNK}）",
    f"[source={SOURCE} chunk_id={CHUNK}]", "(Source: notice9.pdf, chunk 23cba4190d, para 7.15)"])
def test_metadata_never_becomes_a_margin_amount(ref):
    answer = BODY + " " + ref
    claims = parse(answer)
    assert claims[0]["statement"] == BODY
    assert claims[0]["evidence_ids"] == ["a"]
    assert evidence_gate(claims, [EV]) is None
    assert numeric_consistency_gate(answer, claims, [{"output": {"total": 0.14}}], [EV]) is None


@pytest.mark.parametrize("ref", [REF.replace("book", "other"), REF.replace("4190", "4191"),
    REF + " (来源：book/other chunk_id=missing)", "(Source: notice9.pdf, chunk 23cba4190d, para 7.1)",
    f"[source=other chunk_id={CHUNK}]", REF.replace(")", " guarantee 999%)")])
def test_bad_reference_never_falls_back_to_similar_text(ref):
    assert evidence_gate(parse(BODY + " " + ref), [EV])["category"] == "evidence_missing"


def test_long_fact_and_trailing_number_cannot_escape():
    for anchor in [REF, ""]:
        claims = parse(BODY * 9 + " " + anchor + " but the amount is 200%.")
        assert evidence_gate(claims, [EV])["category"] == "evidence_numeric_mismatch"


def test_locator_cannot_choose_one_of_two_releases():
    ev = [EV, dict(EV, evidence_id="b", source="other/notice9.pdf")]
    text = BODY + " (Source: notice9.pdf, chunk 23cba4190d, para 7.15)"
    assert evidence_gate(parse(text, ev), ev)["category"] == "evidence_missing"
