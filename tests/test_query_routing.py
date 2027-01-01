from __future__ import annotations

import os
import unittest

import pytest

from tests.conftest import HF_AVAILABLE
from tests.corpus_fixture import prepare_retrieval

pytestmark = pytest.mark.skipif(not HF_AVAILABLE, reason="Embedding models not available")

from riskagent_agenticrag.indexing.indexer import incremental_index
from riskagent_agenticrag.rag.retriever_factory import build_retriever


class TestWeek9QueryRoutingAcceptance(unittest.TestCase):
    def setUp(self) -> None:
        self.corpus_dir, self.persist_dir = prepare_retrieval(self)
        os.environ.setdefault("RISKAGENT_DENSE_K", "24")
        os.environ.setdefault("RISKAGENT_SPARSE_K", "24")
        os.environ.setdefault("RISKAGENT_CANDIDATE_K", "50")
        os.environ.setdefault("RISKAGENT_RERANK_K", "30")
        os.environ.setdefault("RISKAGENT_QUERY_EXPANSION_N", "3")
        os.environ.setdefault("RISKAGENT_ENABLE_STEP_BACK", "true")
        os.environ.setdefault("RISKAGENT_ENABLE_DECOMPOSITION", "true")
        os.environ.setdefault("RISKAGENT_PER_QUERY_K", "8")
        os.environ.setdefault("RISKAGENT_QUERY_RRF_K", "60")
        os.environ.setdefault("RISKAGENT_QUERY_MAX_VARIANTS", "6")

    def test_query_intelligence_adds_variant_fusion_scores(self) -> None:
        incremental_index(corpus_dir=self.corpus_dir, persist_dir=self.persist_dir, include_paths=None)
        retriever = build_retriever(persist_dir=self.persist_dir, final_k=4)

        q = "Explain FRTB and Basel II.5 differences and how market risk capital is computed"
        docs = retriever.invoke(q)
        self.assertEqual(len(docs), 4)

        saw_multi_variant = False
        for d in docs:
            meta = d.metadata or {}
            self.assertIn("query_intel_score", meta)
            self.assertIsInstance(meta.get("query_intel_score"), float)
            self.assertIn("query_variants", meta)
            self.assertIsInstance(meta.get("query_variants"), list)
            if len(meta.get("query_variants") or []) >= 2:
                saw_multi_variant = True

            self.assertIn("rrf_score", meta)
            self.assertIn("coarse_score", meta)
            self.assertIn("rerank_score", meta)
            self.assertIsInstance(meta.get("rrf_score"), float)
            self.assertIsInstance(meta.get("coarse_score"), float)
            self.assertIsInstance(meta.get("rerank_score"), float)

        self.assertTrue(saw_multi_variant)


if __name__ == "__main__":
    unittest.main()
