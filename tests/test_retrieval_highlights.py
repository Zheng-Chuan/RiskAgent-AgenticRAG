from __future__ import annotations

import collections
import os
import unittest

import pytest

from tests.conftest import HF_AVAILABLE
from tests.corpus_fixture import prepare_retrieval

pytestmark = pytest.mark.skipif(not HF_AVAILABLE, reason="Embedding models not available")

from riskagent_agenticrag.indexing.indexer import incremental_index
from riskagent_agenticrag.rag.retriever_factory import build_retriever


class TestWeek8RetrievalHighlightsAcceptance(unittest.TestCase):
    def setUp(self) -> None:
        self.corpus_dir, self.persist_dir = prepare_retrieval(self)
        os.environ.setdefault("RISKAGENT_DENSE_K", "30")
        os.environ.setdefault("RISKAGENT_SPARSE_K", "30")
        os.environ.setdefault("RISKAGENT_CANDIDATE_K", "60")
        os.environ.setdefault("RISKAGENT_RERANK_K", "40")
        os.environ.setdefault("RISKAGENT_MIN_CHUNK_CHARS", "80")
        os.environ.setdefault("RISKAGENT_MAX_PER_SOURCE", "2")
        os.environ.setdefault("RISKAGENT_MAX_PER_SECTION", "1")

    def test_hybrid_has_coarse_and_rerank_and_diversity_constraints(self) -> None:
        incremental_index(corpus_dir=self.corpus_dir, persist_dir=self.persist_dir, include_paths=None)
        retriever = build_retriever(persist_dir=self.persist_dir, final_k=4)

        q = "FRTB Basel Committee January 2016 minimum capital requirements market risk Basel II.5"
        docs = retriever.invoke(q)
        self.assertEqual(len(docs), 4)

        sources: list[str] = []
        for d in docs:
            text = (d.page_content or "").strip()
            self.assertGreaterEqual(len(text), 80)

            meta = d.metadata or {}
            self.assertIn("rrf_score", meta)
            self.assertIn("coarse_score", meta)
            self.assertIn("rerank_score", meta)
            self.assertIsInstance(meta.get("rrf_score"), float)
            self.assertIsInstance(meta.get("coarse_score"), float)
            self.assertIsInstance(meta.get("rerank_score"), float)

            srcs = meta.get("retrieval_sources") or []
            self.assertIsInstance(srcs, list)
            self.assertTrue(any(s in ("dense", "sparse") for s in srcs))

            sources.append(str(meta.get("source", "")))

        unique_sources = {s for s in sources if s}
        self.assertGreaterEqual(len(unique_sources), 2)

        counter = collections.Counter([s for s in sources if s])
        self.assertLessEqual(max(counter.values(), default=0), 2)


if __name__ == "__main__":
    unittest.main()
