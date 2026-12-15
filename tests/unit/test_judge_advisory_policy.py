from __future__ import annotations

import ast
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest


def test_agentic_calibration_script_marks_llm_judge_non_gating() -> None:
    script = (
        Path(__file__).resolve().parents[2]
        / "scripts"
        / "run_agentic_ab_and_calibration.py"
    )
    source = script.read_text(encoding="utf-8")
    ast.parse(source, filename=str(script))
    assert '"gating_eligible": False' in source
    assert '"diagnostic_only_not_for_gating"' in source


def test_moderate_query_uses_full_retriever_when_skip_fanout_for_moderate_disabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from riskagent_agenticrag.orchestration.nodes import node_retrieve_and_critique

    monkeypatch.setenv("RISKAGENT_SKIP_FANOUT_FOR_MODERATE", "false")
    hybrid = MagicMock()
    hybrid.invoke.return_value = []
    query_intel = MagicMock(_base=hybrid)
    retriever = MagicMock(_base=query_intel)
    retriever.invoke.return_value = []

    state = {
        "question": "What is CVA?",
        "current_query": "Credit Valuation Adjustment",
        "query_complexity": {"level": "moderate"},
        "skip_fanout": True,
        "current_round": 0,
        "max_rounds": 1,
        "retriever": retriever,
        "request_id": "req_b5",
        "run_id": "run_b5",
    }

    with patch("riskagent_agenticrag.orchestration.nodes.extract_structured_request", return_value=None):
        node_retrieve_and_critique(state)  # type: ignore[arg-type]

    assert retriever.invoke.call_count == 1
    assert hybrid.invoke.call_count == 0


def test_fast_synthesis_routes_non_complex_only_when_enabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from langchain_core.documents import Document
    from riskagent_agenticrag.orchestration.nodes import node_synthesize_answer

    monkeypatch.setenv("RISKAGENT_FAST_SYNTHESIS_FOR_NON_COMPLEX", "true")
    docs = [Document(page_content="CVA measures counterparty risk.", metadata={"source": "cva.md", "chunk_id": "c1"})]

    with (
        patch("riskagent_agenticrag.orchestration.nodes.agentic_primitives.synthesize_answer", return_value="ok") as mock_synth,
        patch("riskagent_agenticrag.orchestration.nodes.extract_citations", return_value=[]),
        patch("riskagent_agenticrag.orchestration.nodes.agentic_primitives.attach_citations_to_each_paragraph", side_effect=lambda ans, _c: ans),
    ):
        node_synthesize_answer(
            {
                "question": "What is CVA?",
                "docs": docs,
                "query_complexity": {"level": "moderate"},
                "request_id": "req_r6_mod",
                "run_id": "run_r6_mod",
            }  # type: ignore[arg-type]
        )
        assert mock_synth.call_args.kwargs.get("use_fast_model") is True

        node_synthesize_answer(
            {
                "question": "Compare FRTB SA vs IMA across CVA capital.",
                "docs": docs,
                "query_complexity": {"level": "complex"},
                "request_id": "req_r6_cmp",
                "run_id": "run_r6_cmp",
            }  # type: ignore[arg-type]
        )
        assert "use_fast_model" not in mock_synth.call_args.kwargs


def test_split_claim_statements_skips_structural_headers_but_keeps_gates() -> None:
    from riskagent_agenticrag.rag.agentic_primitives import _split_claim_statements, build_claims_from_answer
    from riskagent_agenticrag.validators.gates import evidence_gate

    assert _split_claim_statements("1) TLDR") == []
    assert _split_claim_statements("### 1) TLDR") == []
    assert _split_claim_statements("**2) Key Facts**") == []
    assert _split_claim_statements("TLDR:") == []
    assert _split_claim_statements("---") == []

    answer = (
        "1) TLDR\n\n"
        "- CVA adjusts derivatives value for counterparty credit risk.\n"
        "Citations: [source=cva.md chunk_id=c1 start_index=0]\n\n"
        "**2) Key Facts**\n\n"
        "- CVA equals 15% flat fee across all desks.\n"
        "Citations: [source=cva.md chunk_id=c1 start_index=0]"
    )
    ev = [
        {
            "evidence_id": "ev_1",
            "source": "cva.md",
            "chunk_id": "c1",
            "start_index": 0,
            "snippet": "CVA adjusts derivatives value for counterparty credit risk.",
            "text": "CVA adjusts derivatives value for counterparty credit risk.",
        }
    ]
    claims = build_claims_from_answer(answer, evidence_set=ev)
    assert len(claims) == 2
    assert claims[0]["statement"].startswith("CVA adjusts")
    gate_err = evidence_gate(claims, ev)
    assert gate_err is not None
    assert gate_err["category"] in {"evidence_numeric_mismatch", "evidence_not_supporting"}
