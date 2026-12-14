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
