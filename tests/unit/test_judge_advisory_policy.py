from __future__ import annotations

import ast
from pathlib import Path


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
