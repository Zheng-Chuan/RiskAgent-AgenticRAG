from riskagent_agenticrag.evaluation.advanced_metrics import (
    compute_gate_metrics,
    compute_retrieval_metrics,
)
from riskagent_agenticrag.evaluation.resume import run_key
from riskagent_agenticrag.evaluation.thresholds import evaluate_threshold_gate


def test_denominators():
    samples = [{"status": "ok", "gate_label": {"should_block": False}}] * 4
    assert "gate_miss_rate" not in compute_gate_metrics(samples).metrics
    samples.extend(
        [
            {"status": "blocked", "gate_label": {"should_block": False}},
            {"status": "ok", "gate_label": {"should_block": True}},
        ]
    )
    metrics = compute_gate_metrics(samples).metrics
    assert metrics["gate_false_kill_rate"] == 0.2
    assert metrics["gate_miss_rate"] == 1


def test_source_presence_is_not_relevance():
    row = {
        "qrels": [{"chunk_id": "a", "relevance": 2}],
        "retrieved_docs": [{"chunk_id": "b", "dense_rank": 1}],
    }
    metrics = compute_retrieval_metrics([row], ks=[5]).metrics
    assert metrics["retrieval_dense_hit_rate"] == 0
    assert metrics["retrieval_dense_presence_at_5"] == 1
    assert "retrieval_hybrid_gain_rate" not in metrics


def test_required_measurement():
    cfg = {"metrics": {"rate": {"required": True, "maximum": 0.2}}}
    for metrics in ({}, {"rate": None}, {"rate": float("nan")}):
        assert (
            evaluate_threshold_gate(report={"metrics": metrics}, baseline_diff=None, config=cfg)[
                "verdict"
            ]
            == "fail"
        )


def test_index_and_settings_invalidate_checkpoint(tmp_path, monkeypatch):
    def key():
        return run_key([], "dev", 5, persist_dir=tmp_path)

    original = key()
    (tmp_path / "index_manifest.json").write_text("{}")
    updated = key()
    monkeypatch.setenv("RISKAGENT_MAX_PER_SOURCE", "17")
    assert len({original, updated, key()}) == 3


def test_citation_rate_is_read_from_graded_details():
    report = {
        "metrics": {},
        "samples": [{"id": "q1"}],
        "citation_precision": {
            "ok": True,
            "details": [{"id": "q1", "mode": "llm"}],
            "metrics": {"judged": 1, "hallucination_rate_in_citations": 0.5},
        },
    }
    config = {"metrics": {"hallucination_rate_in_citations": {"maximum": 0.2, "required": True}}}

    def reason():
        return evaluate_threshold_gate(report=report, baseline_diff=None, config=config)[
            "failures"
        ][0]["reason"]

    assert reason() == "above_maximum"
    report["citation_precision"]["details"][0]["mode"] = "heuristic_fallback"
    assert reason() == "missing_metric"


def test_missing_relevance_labels_do_not_count_as_misses():
    row = {"qrels": [{"chunk_id": "a", "relevance": 2}], "retrieved_docs": [{"chunk_id": "a"}]}
    assert compute_retrieval_metrics([row, {}], ks=[5]).metrics["retrieval_recall_at_5"] == 1
    assert not compute_retrieval_metrics([{}], ks=[5]).metrics
