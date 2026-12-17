"""Unit tests for Wave-E1 Held-out dataset split and BinaryRubricJudge."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from riskagent_agenticrag.evaluation.binary_judge import (
    BinaryRubricJudge,
    parse_binary_rubric_json,
)
from riskagent_agenticrag.evaluation.dataset import load_dataset
from riskagent_agenticrag.evaluation.reporting import find_latest_report, write_report


REPO_ROOT = Path(__file__).resolve().parents[2]


def test_heldout_dataset_non_overlap_and_integrity() -> None:
    dev_path = REPO_ROOT / "tests" / "data" / "questions.json"
    heldout_path = REPO_ROOT / "tests" / "data" / "questions_heldout.json"
    qrels_heldout_path = REPO_ROOT / "tests" / "data" / "qrels_heldout.json"

    dev_raw = json.loads(dev_path.read_text(encoding="utf-8"))
    heldout_raw = json.loads(heldout_path.read_text(encoding="utf-8"))
    qrels_heldout_raw = json.loads(qrels_heldout_path.read_text(encoding="utf-8"))

    assert len(dev_raw) == 58
    assert len(heldout_raw) == 24
    assert len(qrels_heldout_raw) == 24

    dev_ids = {str(x["id"]) for x in dev_raw}
    heldout_ids = {str(x["id"]) for x in heldout_raw}
    assert dev_ids.isdisjoint(heldout_ids)

    dev_questions = {" ".join(str(x["question"]).lower().split()) for x in dev_raw}
    heldout_questions = {" ".join(str(x["question"]).lower().split()) for x in heldout_raw}
    assert dev_questions.isdisjoint(heldout_questions)

    refusal_items = [x for x in heldout_raw if "refusal" in (x.get("tags") or [])]
    in_scope_items = [x for x in heldout_raw if "refusal" not in (x.get("tags") or [])]
    assert len(refusal_items) == 4
    assert len(in_scope_items) == 20

    items = load_dataset(heldout_path)
    assert len(items) == 24
    by_id = {it.item_id: it for it in items}
    for row in in_scope_items:
        it = by_id[str(row["id"])]
        assert len(it.qrels) >= 1, f"In-scope heldout item {it.item_id} missing qrels"
        assert all(q.chunk_id for q in it.qrels), f"In-scope item {it.item_id} missing chunk_id"
    for row in refusal_items:
        it = by_id[str(row["id"])]
        assert it.qrels == []


def test_judge_calibration_gold_schema_45_items() -> None:
    gold_path = REPO_ROOT / "tests" / "data" / "judge_calibration_gold.jsonl"
    rows = [json.loads(line) for line in gold_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(rows) == 45

    traps = [r for r in rows if r.get("is_trap") is True]
    paraphrases = [r for r in rows if r.get("item_type") == "faithful_paraphrase"]
    reals = [r for r in rows if r.get("item_type") == "real_phase5"]
    assert len(reals) == 30
    assert len(traps) == 10
    assert len(paraphrases) == 5

    required_keys = {
        "id",
        "item_type",
        "is_trap",
        "provenance",
        "question",
        "contexts",
        "answer",
        "human_pass",
        "failure_category",
        "adjudication_note",
    }
    ids_seen: set[str] = set()
    for row in rows:
        assert required_keys.issubset(row.keys())
        assert row["id"] not in ids_seen
        ids_seen.add(row["id"])
        assert row["human_pass"] in (0, 1)
        assert isinstance(row["contexts"], list) and len(row["contexts"]) >= 1
        assert str(row["adjudication_note"]).strip()
    assert all(t["human_pass"] == 0 for t in traps)
    assert all(p["human_pass"] == 1 for p in paraphrases)


def test_binary_rubric_judge_deterministic_and_and_fallback() -> None:
    # Even if LLM output tries to sneak in an extra overall_pass=true, Python enforces AND(...)
    raw_true = json.dumps(
        {
            "reason": "All checks hold.",
            "no_semantic_contradiction": True,
            "claims_supported_by_context": True,
            "answers_user_question": True,
        }
    )
    res_true = parse_binary_rubric_json(raw_true)
    assert res_true.parse_ok is True
    assert res_true.overall_pass is True

    raw_false = json.dumps(
        {
            "reason": "Polarity flipped.",
            "no_semantic_contradiction": False,
            "claims_supported_by_context": True,
            "answers_user_question": True,
            "overall_pass": True,  # ignored by deterministic Python AND
        }
    )
    res_false = parse_binary_rubric_json(raw_false)
    assert res_false.parse_ok is True
    assert res_false.overall_pass is False

    # Malformed non-JSON output fails closed
    res_bad = parse_binary_rubric_json("not valid json at all")
    assert res_bad.parse_ok is False
    assert res_bad.overall_pass is False

    # LLM exception fails closed after retries
    mock_llm = MagicMock()
    mock_llm.invoke.side_effect = RuntimeError("transient outage")
    judge = BinaryRubricJudge(llm=mock_llm, max_retries=1)
    res_err = judge.evaluate(question="What is CVA?", answer="CVA is ...", contexts=["CVA stands for..."])
    assert res_err.parse_ok is False
    assert res_err.overall_pass is False
    assert "transient outage" in (res_err.error or "")


def test_evaluation_run_split_heldout_selection_and_baseline_isolation(tmp_path: Path) -> None:
    from riskagent_agenticrag.evaluation import run as eval_run

    # Put a dev report in artifacts_dir; heldout split must NOT pick dev report as baseline
    write_report({"split": "dev", "metrics": {"gate_pass_rate": 0.9}}, artifacts_dir=str(tmp_path), label="dev")
    assert find_latest_report(artifacts_dir=str(tmp_path), split="dev") is not None
    assert find_latest_report(artifacts_dir=str(tmp_path), split="heldout") is None

    captured: dict[str, object] = {}

    def _fake_run_evaluation(**kwargs):
        captured.update(kwargs)
        return {
            "generated_at": "2026-12-17T00:00:00Z",
            "split": kwargs.get("split"),
            "inputs": {"split": kwargs.get("split")},
            "metrics": {"gate_pass_rate": 1.0},
            "samples": [],
        }

    argv = [
        "evaluation.run",
        "--split",
        "heldout",
        "--artifacts-dir",
        str(tmp_path),
        "--label",
        "test_heldout",
    ]
    with (
        patch.object(sys, "argv", argv),
        patch.object(eval_run, "run_evaluation", side_effect=_fake_run_evaluation),
        patch.object(eval_run, "generate_markdown_report"),
    ):
        eval_run.main()

    assert Path(str(captured["dataset_path"])).name == "questions_heldout.json"
    assert Path(str(captured["qrels_path"])).name == "qrels_heldout.json"
    assert captured["split"] == "heldout"
