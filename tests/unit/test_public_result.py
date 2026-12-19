import json
import time

import pytest

from riskagent_agenticrag.app import public_result
from riskagent_agenticrag.api.server import _error_from_exc, _make_response, _record_metrics


@pytest.mark.parametrize("status", ["failed", "error", "ok", None])
def test_unverified_draft_not_exposed(status, capsys):
    marker = "rejected-draft"
    row = {
        "status": status,
        "answer": marker,
        "debug": {"run_id": marker},
        "claims": [{"statement": marker}],
        "failure_reason": {"category": "evidence_numeric_mismatch", "message": marker},
        "decision_log": [{"rationale": marker}],
        "runner": "langgraph",
    }
    result = public_result(row)
    assert marker not in json.dumps(result)
    assert result["status"] != "ok" and public_result(result) == result
    assert marker not in _make_response(request_id="test", out=row).model_dump_json()
    _record_metrics("/v1/ask", "POST", 200, time.time() * 1000, "test", row)
    assert marker not in capsys.readouterr().out
    assert marker not in _error_from_exc(ValueError(marker)).message
    assert row["answer"] == marker


def test_verified_answer_preserved():
    out = {"status": "ok", "answer": "verified", "citations": [{"chunk_id": "a"}]}
    assert public_result(out) == out
    assert _make_response(request_id="test", out=out).answer == "verified"


def test_explicit_missing_core_blocks_tangential_values_even_when_runner_says_ok():
    row = {"status": "ok", "answer": "1) TLDR\n- Missing evidence: net price\nOther data: 22%"}
    result = public_result(row)
    assert result["status"] == "failed" and result["failure_reason"]["category"] == "no_evidence"
    assert "22%" not in str(result)
    assert _make_response(request_id="test", out=row).status == "failed"


def test_partial_qualification_is_not_a_core_refusal():
    row = {"status": "ok", "answer": "1) TLDR\n- Net price was 10.\nMissing evidence: later years."}
    assert public_result(row) == row
