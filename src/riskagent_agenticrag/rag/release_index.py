"""Version-bound hybrid search for per-source RiskData projections."""

from __future__ import annotations

import math
import re
from collections import Counter

from langchain_core.documents import Document


def _tokens(text):
    return re.findall(r"[a-z0-9]+|[\u4e00-\u9fff]", text.lower())


def _unit(vector):
    values = [float(v) for v in vector]
    norm = math.hypot(*values)
    if not norm or not math.isfinite(norm):
        message = "unusable embedding"
        raise ValueError(message)
    return [v / norm for v in values]


def index_source(doc, passages, *, embed):
    """Caller binds model and chunker version to the consumer pipeline ID."""
    if not passages:
        message = "empty source"
        raise ValueError(message)
    vectors = [_unit(v) for v in embed([p["text"] for p in passages])]
    if len(vectors) != len(passages) or len({len(v) for v in vectors}) != 1:
        message = "incomplete or inconsistent embeddings"
        raise ValueError(message)
    postings = {}
    lengths = []
    for i, p in enumerate(passages):
        counts = Counter(_tokens(p["text"]))
        lengths.append(sum(counts.values()))
        for word, count in counts.items():
            postings.setdefault(word, []).append([i, count])
    return {"passages": passages, "vectors": vectors, "lengths": lengths, "postings": postings}


def hybrid_scores(data, question, dense):
    """Fuse BM25 terms with cosine scores in the same passage order."""
    n = len(dense)
    avg = sum(data["lengths"]) / n or 1
    sparse = Counter()
    for term in sorted(set(_tokens(question))):
        matches = data["postings"].get(term, [])
        idf = math.log(1 + (n - len(matches) + 0.5) / (len(matches) + 0.5))
        for i, tf in matches:
            sparse[i] += idf * tf * 2.5 / (tf + 1.5 * (0.25 + 0.75 * data["lengths"][i] / avg))
    scores = Counter()
    for order in (
        sorted(sparse, key=lambda i: (-sparse[i], i)),
        sorted((i for i, v in enumerate(dense) if v > 0), key=lambda i: (-dense[i], i)),
    ):
        for rank, i in enumerate(order, 1):
            scores[i] += 1 / (60 + rank)
    return scores


def retrieve(view, source, question, *, embed, k=5):
    """Fuse BM25 and exact cosine neighbors within the selected, authorized document."""
    if k <= 0 or not question.strip():
        return []
    record = view.read(source)
    data = record["index"]
    (vector,) = embed([question])
    query = _unit(vector)
    dense = [sum(x * y for x, y in zip(query, v, strict=True)) for v in data["vectors"]]
    scores = hybrid_scores(data, question, dense)
    docs = []
    for i in sorted(scores, key=lambda i: (-scores[i], i))[:k]:
        row = data["passages"][i]
        meta = {
            "source": source,
            "document_version": record["version"],
            "content_hash": record["content_hash"],
            "publisher": record["publisher"],
            "effective_from": record["effective"],
            "chunk_id": f"{source}@{record['version']}:R{i}",
            "chunk_index": i,
            "locations": row["locations"],
            "indexing_sources": ["riskdata_hybrid"],
        }
        docs.append(Document(page_content=row["text"], metadata=meta))
    return docs if view.current(record) else []
