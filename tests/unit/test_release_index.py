from unittest.mock import Mock

import pytest

from riskagent_agenticrag.rag.release_index import index_source, retrieve

rows = [
    {"text": "Rates desk limit 20", "locations": [{"row": 2}]},
    {"text": "FX desk limit 10", "locations": [{"row": 3}]},
]


def embed(texts):
    return [[int("FX" in t), int("FX" not in t)] for t in texts]


def test_combined_ranking_and_withdrawal():
    view = Mock()
    view.read.return_value = {
        "index": index_source("p", rows, embed=embed),
        "version": 4,
        "content_hash": "v",
        "publisher": "risk",
        "effective": "2025-01-01",
    }
    docs = retrieve(view, "p", "FX", embed=embed, k=1)
    assert docs[0].metadata["chunk_id"] == "p@4:R1"
    assert docs[0].metadata["locations"] == [{"row": 3}]
    view.current.return_value = False
    assert not retrieve(view, "p", "FX", embed=embed)


@pytest.mark.parametrize("vectors", [[], [[1], [1, 2]], [[1], [float("nan")]], [[1], [0]]])
def test_bad_vectors(vectors):
    with pytest.raises(ValueError):
        index_source("p", rows, embed=lambda _: vectors)
