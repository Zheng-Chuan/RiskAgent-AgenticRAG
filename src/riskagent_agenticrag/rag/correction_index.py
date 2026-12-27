"""An approved correction is one row. The projection alone authorizes its vector."""

from __future__ import annotations

import hashlib
import json
import math
import re
import struct
from copy import deepcopy

from milvus_lite import CollectionSchema, DataType, FieldSchema, MilvusLiteError

from .release_index import _unit, hybrid_scores, index_source

_TABLE = "reviewed_corrections_v1"
_SCOPE = ("case_id", "desk", "book", "business_date", "security_id", "currency", "snapshot_id")
_FIELDS = (*_SCOPE, "subject", "relation", "object", "evidence_hash")
_PIN = {"source", "document_version", "content_hash", "publisher", "reader", "row"}
_UNAVAILABLE = "current correction unavailable"


def _check(condition):
    if not condition:
        raise PermissionError(_UNAVAILABLE)


def _key(doc, cells, vector):
    """Address immutable content, including the bytes Milvus actually stores."""
    payload = json.dumps([doc, cells], sort_keys=True).encode()
    return hashlib.sha256(payload + struct.pack(f"<{len(vector)}f", *vector)).hexdigest()


def _validate(doc, passages):
    _check(re.fullmatch(r"correction-[0-9a-f]{64}\.csv", doc) and len(passages) == 1)
    row = passages[0]
    cells = row["cells"]
    _check(
        cells.keys() == set(_FIELDS)
        and all(type(v) is str and v.strip() == v and v for v in cells.values())
        and cells["case_id"] == cells["subject"]
        and cells["relation"] == "adverse_driver"
        and cells["object"] in ("inventory", "valuation")
        and re.fullmatch(r"[0-9a-f]{64}", cells["evidence_hash"])
        and row["text"] == " | ".join(f"{k}: {cells[k]}" for k in _FIELDS)
    )
    return cells


def build_vector(doc, passages, *, embed, db):
    """Stage one immutable Milvus row before RiskData commits its current pointer."""
    cells = _validate(doc, passages)
    data = index_source(doc, passages, embed=embed)
    (vector,) = data.pop("vectors")
    key = _key(doc, cells, vector)
    if not db.has_collection(_TABLE):
        schema = CollectionSchema(
            fields=[
                FieldSchema(name="id", dtype=DataType.VARCHAR, is_primary=True),
                FieldSchema(name="source", dtype=DataType.VARCHAR),
                FieldSchema(name="vector", dtype=DataType.FLOAT_VECTOR, dim=len(vector)),
            ]
        )
        db.create_collection(_TABLE, schema)
    table = db.get_collection(_TABLE)
    table.upsert([{"id": key, "source": doc, "vector": vector}])
    table.flush()
    return {**data, "vector_id": key, "dimension": len(vector)}


def _search(db, data, doc, row, embed):
    key = data["vector_id"]
    _check(re.fullmatch(r"[0-9a-f]{64}", key))
    # The question never includes the expected driver or the evidence digest.
    question = " ".join(row[name] for name in (*_SCOPE, "relation"))
    (vector,) = embed([question])
    _check(len(vector) == data["dimension"])
    (hits,) = db.get_collection(_TABLE).search(
        [_unit(vector)],
        top_k=1,
        expr=f'id == "{key}"',
        metric_type="COSINE",
        output_fields=["source", "vector"],
    )
    _check(len(hits) == 1)
    hit = hits[0]
    entity = hit["entity"]
    _check(
        hit["id"] == key
        and entity["source"] == doc
        and _key(doc, row, entity["vector"]) == key
        and math.isfinite(hit["distance"])
        and hybrid_scores(data, question, [hit["distance"]]).get(0)
    )


def _verified_vector(view, pin, *, embed, db):
    """Fail closed on a lagging projection, wrong reader, failed lookup or mid-read revision."""
    try:
        pin = deepcopy(pin)
        _check(
            pin.keys() == _PIN
            and pin["reader"] == view.reader
            and pin["publisher"] == "control-review"
            and type(pin["document_version"]) is int
            and pin["document_version"] > 0
            and re.fullmatch(r"[0-9a-f]{64}", pin["content_hash"])
        )
        doc = pin["source"]
        record = view.read(doc)
        data = record["index"]
        _check(
            doc == record["source"]
            and type(record["version"]) is int
            and record["version"] == pin["document_version"]
            and record["content_hash"] == pin["content_hash"]
            and record["publisher"] == pin["publisher"]
        )
        cells = _validate(doc, data["passages"]).copy()
        _check(cells == pin["row"])
        _search(db, data, doc, cells, embed)
        _check(view.current(record) is True and view.reader == pin["reader"])
    except (KeyError, AttributeError, TypeError, IndexError, MilvusLiteError) as exc:
        raise PermissionError(_UNAVAILABLE) from exc
    return {**pin, "kind": "vector"}, cells


def read_vector(view, pin, *, embed, db):
    claim, _ = _verified_vector(view, pin, embed=embed, db=db)
    return claim


def read_vector_evidence(view, pin, *, embed, db):
    """One scoped lookup. The cited row and its parent release travel together."""
    claim, cells = _verified_vector(view, pin, embed=embed, db=db)
    evidence = {
        "chunk_id": claim["source"] + "::row_0",
        "evidence_hash": cells["evidence_hash"],
        "driver": cells["object"],
    }
    return {**claim, "evidence": evidence}


def prune_vectors(view, *, db, source=None):
    """Single-writer maintenance for this reader/pipeline after sync. Never an access gate."""
    if not db.has_collection(_TABLE):
        return 0
    table = db.get_collection(_TABLE)
    stale = []
    if source is not None:
        _check(re.fullmatch(r"correction-[0-9a-f]{64}\.csv", source))
    expr = f'source == "{source}"' if source else None
    for entry in table.query(expr=expr, output_fields=["source", "id"]):
        doc = entry["source"]
        try:
            active = view.read(doc)["index"]["vector_id"]
        except PermissionError:
            try:
                view.registry.resolve(doc, view.reader)
            except PermissionError:
                stale.append(entry["id"])
            # A newer authorized projection may be staging. Keep it until its commit.
        else:
            if entry["id"] != active:
                stale.append(entry["id"])
    if stale:
        table.delete(stale)
        table.flush()
    return len(stale)
