from __future__ import annotations

import os
import unittest

import pytest

from tests.conftest import HF_AVAILABLE
from tests.corpus_fixture import prepare_retrieval

pytestmark = pytest.mark.skipif(not HF_AVAILABLE, reason="Embedding models not available")

from riskagent_agenticrag.indexing.indexer import incremental_index
from riskagent_agenticrag.rag.retriever_factory import build_retriever


class TestWeek8HybridRerankAcceptance(unittest.TestCase):
    def setUp(self) -> None:
        self.corpus_dir, self.persist_dir = prepare_retrieval(self, wiki=False)
        os.environ.setdefault("RISKAGENT_DENSE_K", "20")
        os.environ.setdefault("RISKAGENT_SPARSE_K", "20")
        os.environ.setdefault("RISKAGENT_CANDIDATE_K", "30")

    def test_hybrid_rerank_uses_sparse_and_dense_and_scores(self) -> None:
        incremental_index(corpus_dir=self.corpus_dir, persist_dir=self.persist_dir, include_paths=None)
        retriever = build_retriever(persist_dir=self.persist_dir, final_k=4)

        docs = retriever.invoke("Basel II.5 framework market risk capital rules")
        self.assertTrue(docs)

        sources: set[str] = set()
        for d in docs:
            meta = d.metadata or {}
            srcs = meta.get("retrieval_sources") or []
            if isinstance(srcs, list):
                for s in srcs:
                    sources.add(str(s))
            self.assertIn("rerank_score", meta)
            self.assertIsInstance(meta.get("rerank_score"), float)

        self.assertIn("dense", sources)
        self.assertIn("sparse", sources)


if __name__ == "__main__":
    unittest.main()
