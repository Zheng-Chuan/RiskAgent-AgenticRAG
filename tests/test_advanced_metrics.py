from __future__ import annotations

import importlib
import unittest

metrics_mod = importlib.import_module("riskagent_agenticrag.evaluation.advanced_metrics")
compute_retrieval_metrics = metrics_mod.compute_retrieval_metrics
compute_gate_metrics = metrics_mod.compute_gate_metrics
compute_reliability_cost_metrics = metrics_mod.compute_reliability_cost_metrics
compare_reports = importlib.import_module("riskagent_agenticrag.evaluation.reporting").compare_reports


class Week14AdvancedMetricsTest(unittest.TestCase):
    def test_retrieval_metrics(self) -> None:
        samples = [
            {
                "tags": ["definition"],
                "qrels": [{"qrel_id": "q1_r1", "chunk_id": "a1", "text": "delta definition", "relevance": 2}],
                "retrieved_docs": [
                    {"source": "corpus/a.md", "chunk_id": "a1", "content": "delta definition and examples", "dense_rank": 1, "rrf_score": 0.2, "rerank_score": 0.9},
                    {"source": "corpus/b.md", "chunk_id": "b1", "content": "other text", "sparse_rank": 1, "rrf_score": 0.9, "rerank_score": 0.1},
                ],
            },
            {
                "tags": ["compare"],
                "qrels": [
                    {"qrel_id": "q2_r1", "text": "gamma sensitivity", "relevance": 2},
                    {"qrel_id": "q2_r2", "text": "delta sensitivity", "relevance": 1},
                ],
                "retrieved_docs": [
                    {"source": "corpus/x.md", "chunk_id": "x1", "content": "unrelated", "dense_rank": 1},
                    {"source": "corpus/c.md", "chunk_id": "c1", "content": "gamma sensitivity and delta sensitivity", "sparse_rank": 1},
                ],
            },
        ]
        retrieval = compute_retrieval_metrics(samples=samples, ks=[1, 2])
        out = retrieval.metrics
        self.assertIn("retrieval_mrr", out)
        self.assertIn("retrieval_recall_at_1", out)
        self.assertIn("retrieval_recall_at_2", out)
        self.assertGreaterEqual(float(out["retrieval_recall_at_2"]), float(out["retrieval_recall_at_1"]))
        self.assertIn("definition", retrieval.slice_metrics)
        self.assertIn("compare", retrieval.slice_metrics)
        self.assertGreater(float(out["retrieval_mrr"]), 0.0)

    def test_retrieval_metrics_prefer_chunk_id_match_over_text_match(self) -> None:
        samples = [
            {
                "tags": ["definition"],
                "qrels": [{"qrel_id": "q1_r1", "chunk_id": "gold-1", "text": "canonical answer", "relevance": 2}],
                "retrieved_docs": [
                    {"source": "corpus/a.md", "chunk_id": "gold-1", "content": "different wording entirely", "dense_rank": 1},
                    {"source": "corpus/b.md", "chunk_id": "other-1", "content": "canonical answer", "dense_rank": 2},
                ],
            }
        ]
        retrieval = compute_retrieval_metrics(samples=samples, ks=[1, 2])
        self.assertEqual(float(retrieval.metrics["retrieval_recall_at_1"]), 1.0)
        self.assertEqual(float(retrieval.metrics["retrieval_mrr"]), 1.0)

    def test_retrieval_metrics_do_not_fallback_to_text_when_structured_locator_exists(self) -> None:
        samples = [
            {
                "tags": ["definition"],
                "qrels": [
                    {
                        "qrel_id": "q1_r1",
                        "source": "corpus/a.md",
                        "section_path": "sec/a",
                        "text": "canonical answer",
                        "relevance": 2,
                    }
                ],
                "retrieved_docs": [
                    {"source": "corpus/a.md", "chunk_id": "wrong-1", "section_path": "sec/b", "content": "canonical answer", "dense_rank": 1},
                    {"source": "corpus/a.md", "chunk_id": "right-1", "section_path": "sec/a", "content": "different wording entirely", "dense_rank": 2},
                ],
            }
        ]
        retrieval = compute_retrieval_metrics(samples=samples, ks=[1, 2])
        self.assertEqual(float(retrieval.metrics["retrieval_recall_at_1"]), 0.0)
        self.assertEqual(float(retrieval.metrics["retrieval_recall_at_2"]), 1.0)
        self.assertEqual(float(retrieval.metrics["retrieval_mrr"]), 0.5)

    def test_retrieval_metrics_allow_chunk_drift_with_same_section_and_text(self) -> None:
        samples = [
            {
                "tags": ["definition"],
                "qrels": [
                    {
                        "qrel_id": "q1_r1",
                        "chunk_id": "old-chunk-id",
                        "source": "corpus/Background.md",
                        "section_path": "Background / 3. Risk sensitivities (Greeks)",
                        "text": "Delta: sensitivity to the underlying price level.",
                        "relevance": 2,
                    }
                ],
                "retrieved_docs": [
                    {
                        "source": "corpus/Background.md",
                        "chunk_id": "new-chunk-id",
                        "section_path": "Background / 3. Risk sensitivities (Greeks)",
                        "content": "Greeks are sensitivities of a derivative value to small changes in risk factors. Delta: sensitivity to the underlying price level.",
                        "dense_rank": 1,
                    }
                ],
            }
        ]
        retrieval = compute_retrieval_metrics(samples=samples, ks=[1])
        self.assertEqual(float(retrieval.metrics["retrieval_recall_at_1"]), 1.0)
        self.assertEqual(float(retrieval.metrics["retrieval_mrr"]), 1.0)

    def test_retrieval_metrics_do_not_allow_chunk_drift_across_other_sections(self) -> None:
        samples = [
            {
                "tags": ["definition"],
                "qrels": [
                    {
                        "qrel_id": "q1_r1",
                        "chunk_id": "old-chunk-id",
                        "source": "corpus/Background.md",
                        "section_path": "Background / 3. Risk sensitivities (Greeks)",
                        "text": "Delta: sensitivity to the underlying price level.",
                        "relevance": 2,
                    }
                ],
                "retrieved_docs": [
                    {
                        "source": "corpus/Background.md",
                        "chunk_id": "new-chunk-id",
                        "section_path": "Background / 4. FRTB overview",
                        "content": "Delta: sensitivity to the underlying price level.",
                        "dense_rank": 1,
                    }
                ],
            }
        ]
        retrieval = compute_retrieval_metrics(samples=samples, ks=[1])
        self.assertEqual(float(retrieval.metrics["retrieval_recall_at_1"]), 0.0)

    def test_retrieval_metrics_keep_text_match_for_text_only_qrels(self) -> None:
        samples = [
            {
                "tags": ["definition"],
                "qrels": [{"qrel_id": "q1_r1", "text": "theta definition", "relevance": 2}],
                "retrieved_docs": [
                    {"source": "corpus/a.md", "chunk_id": "a1", "content": "theta definition and examples", "dense_rank": 1},
                ],
            }
        ]
        retrieval = compute_retrieval_metrics(samples=samples, ks=[1])
        self.assertEqual(float(retrieval.metrics["retrieval_recall_at_1"]), 1.0)

    def test_gate_and_reliability_metrics(self) -> None:
        samples = [
            {
                "status": "ok",
                "failure_reason": None,
                "answer": "a",
                "valid_citation_count": 1,
                "latency_ms": 120.0,
                "gate_label": {"should_block": True},
            },
            {
                "status": "failed",
                "failure_reason": {"code": "E_TIMEOUT"},
                "answer": "",
                "valid_citation_count": 0,
                "latency_ms": 330.0,
                "node_latencies": {"retrieve_and_critique": 200.0},
                "gate_label": {"should_block": False},
            },
        ]
        gate = compute_gate_metrics(samples=samples)
        self.assertIn("gate_block_rate", gate.metrics)
        self.assertIn("failure_reason_distribution", gate.distributions)
        self.assertIn("labeled_counts", gate.distributions)
        self.assertGreater(float(gate.metrics["gate_false_kill_rate"]), 0.0)
        self.assertGreater(float(gate.metrics["gate_miss_rate"]), 0.0)
        rc = compute_reliability_cost_metrics(samples=samples, include_latency=True, include_cost=True)
        self.assertIn("reliability_success_rate", rc.metrics)
        self.assertIn("latency_p95_ms", rc.metrics)
        self.assertIn("cost_estimated_usd", rc.metrics)

    def test_compare_reports_extended_metrics(self) -> None:
        baseline = {
            "metrics": {
                "retrieval_recall_at_5": 0.9,
                "reliability_error_rate": 0.1,
                "hallucination_rate_in_citations": 0.3,
            }
        }
        current = {
            "metrics": {
                "retrieval_recall_at_5": 0.8,
                "reliability_error_rate": 0.2,
                "hallucination_rate_in_citations": 0.4,
            }
        }
        diff = compare_reports(
            current_report=current,
            baseline_report=baseline,
            tolerance=0.01,
            minimum=0.0,
            hallucination_maximum=0.35,
        )
        comparisons = diff["comparisons"]
        self.assertTrue(comparisons["retrieval_recall_at_5"]["baseline_regression"])
        self.assertTrue(comparisons["reliability_error_rate"]["baseline_regression"])
        self.assertTrue(comparisons["hallucination_rate_in_citations"]["threshold_failure"])


if __name__ == "__main__":
    unittest.main()


# ---------------------------------------------------------------------------
# dense_hit / sparse_hit: 基于最终 top-5 的检索器来源
# ---------------------------------------------------------------------------


def _retrieval_sample(rows):
    return {
        "qrels": [{"qrel_id": "q1", "chunk_id": "c1", "relevance": 2}],
        "retrieved_docs": rows,
    }


def test_dense_and_sparse_hit_use_final_top5_sources():
    from riskagent_agenticrag.evaluation.advanced_metrics import per_sample_retrieval_metrics

    dense_only = _retrieval_sample(
        [
            {"chunk_id": "c1", "dense_rank": 1, "sparse_rank": None},
            {"chunk_id": "c2", "dense_rank": 2, "sparse_rank": None},
        ]
    )
    sparse_only = _retrieval_sample(
        [
            {"chunk_id": "c1", "dense_rank": None, "sparse_rank": 1},
            {"chunk_id": "c2", "dense_rank": None, "sparse_rank": 2},
        ]
    )
    mixed = _retrieval_sample(
        [
            {"chunk_id": "c1", "dense_rank": 1, "sparse_rank": 3},
            {"chunk_id": "c2", "dense_rank": 2, "sparse_rank": None},
        ]
    )
    # 稠密/稀疏来源只出现在 top-5 之外 -> 最终 top-5 两者都没有贡献
    beyond_top5 = _retrieval_sample(
        [{"chunk_id": f"c{i}", "dense_rank": None, "sparse_rank": None} for i in range(1, 6)]
        + [{"chunk_id": "c9", "dense_rank": 6, "sparse_rank": 7}]
    )

    dense_m, sparse_m, mixed_m, beyond_m = per_sample_retrieval_metrics(
        [dense_only, sparse_only, mixed, beyond_top5], ks=[1, 3, 5]
    )

    assert dense_m["retrieval_dense_hit_rate"] == 1.0
    assert dense_m["retrieval_sparse_hit_rate"] == 0.0
    assert sparse_m["retrieval_dense_hit_rate"] == 0.0
    assert sparse_m["retrieval_sparse_hit_rate"] == 1.0
    assert mixed_m["retrieval_dense_hit_rate"] == 1.0
    assert mixed_m["retrieval_sparse_hit_rate"] == 1.0
    assert beyond_m["retrieval_dense_hit_rate"] == 0.0
    assert beyond_m["retrieval_sparse_hit_rate"] == 0.0


def test_dense_and_sparse_hit_rates_are_aggregated_per_question():
    from riskagent_agenticrag.evaluation.advanced_metrics import compute_retrieval_metrics

    samples = [
        _retrieval_sample([{"chunk_id": "c1", "dense_rank": 1, "sparse_rank": None}]),
        _retrieval_sample([{"chunk_id": "c1", "dense_rank": None, "sparse_rank": 1}]),
    ]
    metrics = compute_retrieval_metrics(samples=samples, ks=[1, 3, 5]).metrics

    assert metrics["retrieval_dense_hit_rate"] == 0.5
    assert metrics["retrieval_sparse_hit_rate"] == 0.5


# ---------------------------------------------------------------------------
# 成本指标: 使用接口返回的真实 token 用量
# ---------------------------------------------------------------------------


def test_cost_metrics_prefer_real_token_usage():
    from riskagent_agenticrag.evaluation.advanced_metrics import compute_reliability_cost_metrics

    samples = [
        {
            "status": "ok",
            "question": "q",
            "answer": "a",
            "contexts": ["ctx"],
            "token_usage": {"prompt_tokens": 120, "completion_tokens": 30},
        },
        {"status": "ok", "question": "q2", "answer": "a2", "contexts": ["ctx2"]},
    ]

    metrics = compute_reliability_cost_metrics(
        samples=samples, include_latency=False, include_cost=True
    ).metrics

    # 样本 2 无真实用量 -> 回退 len/4 估算: prompt=(2+4)/4=1.5, completion=2/4=0.5
    assert metrics["cost_prompt_tokens"] == (120 + 1.5) / 2
    assert metrics["cost_completion_tokens"] == (30 + 0.5) / 2
    assert metrics["cost_total_tokens"] == (150 + 2.0) / 2
    assert metrics["cost_token_usage_real_rate"] == 0.5
    assert metrics["cost_token_usage_estimated_rate"] == 0.5
