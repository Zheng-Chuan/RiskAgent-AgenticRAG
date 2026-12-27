"""Exercise physical Milvus Lite writes and filtered queries. No network or models."""

from copy import deepcopy
from unittest.mock import Mock

import pytest
from milvus_lite import MilvusLite

from riskagent_agenticrag.rag.correction_index import (
    build_vector,
    prune_vectors,
    read_vector,
    read_vector_evidence,
)

SOURCE = "correction-" + "a" * 64 + ".csv"
ROW = {
    "case_id": "Z2",
    "desk": "Rates",
    "book": "B1",
    "business_date": "2025-04-09",
    "security_id": "JP",
    "currency": "JPY",
    "snapshot_id": "X3",
    "subject": "Z2",
    "relation": "adverse_driver",
    "object": "valuation",
    "evidence_hash": "1" * 64,
}


def embed(texts):
    # Identical vectors are intentional. Similarity cannot be an authorization check.
    return [[1, 2, 3] for _ in texts]


def passage(row):
    return {"cells": row, "text": " | ".join(f"{k}: {v}" for k, v in row.items())}


def install(view, db, version=1, row=ROW):
    data = build_vector(SOURCE, [passage(row)], embed=embed, db=db)
    pin = {
        "source": SOURCE,
        "publisher": "control-review",
        "reader": "ops",
        "row": row,
        "document_version": version,
        "content_hash": row["evidence_hash"],
    }
    view.read.return_value = {
        "index": data,
        "version": version,
        "source": SOURCE,
        "content_hash": pin["content_hash"],
        "publisher": pin["publisher"],
    }
    return pin


@pytest.fixture
def view():
    client = Mock(reader="ops")
    client.current.return_value = True
    return client


@pytest.fixture
def db(tmp_path):
    with MilvusLite(str(tmp_path / "vectors")) as result:
        yield result


def test_reopen_database_and_reissue_identical_content_with_new_version(view, tmp_path):
    path = str(tmp_path / "vectors")
    with MilvusLite(path) as first:
        old = install(view, first)
    with MilvusLite(path) as current:
        probe = Mock(side_effect=embed)
        assert read_vector(view, old, embed=probe, db=current) == {**old, "kind": "vector"}
        question = probe.call_args.args[0][0]
        assert ROW["object"] not in question and ROW["evidence_hash"] not in question
        changed = install(
            view, current, 2, {**ROW, "object": "inventory", "evidence_hash": "2" * 64}
        )
        with pytest.raises(PermissionError):
            read_vector(view, old, embed=embed, db=current)
        assert read_vector(view, changed, embed=embed, db=current)["row"]["object"] == "inventory"
        restored = install(view, current, 3)
        assert restored["content_hash"] == old["content_hash"]
        for pin in (changed, old):
            with pytest.raises(PermissionError):
                read_vector(view, pin, embed=embed, db=current)
        assert prune_vectors(view, db=current) == 1
        assert read_vector(view, restored, embed=embed, db=current)["document_version"] == 3


def test_changed_or_unauthorized_scope_stops_before_embedding(view, db):
    pin = install(view, db)
    probe = Mock(side_effect=AssertionError)
    mutations = [
        {"reader": "someone"},
        {"publisher": "reviewer"},
        {"source": "other.csv"},
        {"content_hash": "3" * 64},
        {"document_version": True},
        {"response": "close"},
        *[{"row": {**ROW, name: "different"}} for name in ROW],
    ]
    for mutation in mutations:
        with pytest.raises(PermissionError):
            read_vector(view, {**pin, **mutation}, embed=probe, db=db)
    probe.assert_not_called()


def test_real_vector_loss_or_corruption_cannot_fall_back_to_lexical_only(view, db):
    pin = install(view, db)
    key = view.read.return_value["index"]["vector_id"]
    table = db.get_collection(db.list_collections()[0])
    table.delete([key])
    with pytest.raises(PermissionError):
        read_vector(view, pin, embed=embed, db=db)
    table.upsert([{"id": key, "source": SOURCE, "vector": [1, 0, 0]}])
    with pytest.raises(PermissionError):
        read_vector(view, pin, embed=embed, db=db)


def test_no_earlier_answer_if_correction_is_withdrawn_during_lookup(view, db):
    pin = install(view, db)

    def withdraw(texts):
        view.current.return_value = False
        return embed(texts)

    with pytest.raises(PermissionError):
        read_vector(view, pin, embed=withdraw, db=db)
    view.read.side_effect = PermissionError
    assert prune_vectors(view, db=db) == 0  # authorized but not yet projected
    view.registry.resolve.side_effect = PermissionError
    assert prune_vectors(view, db=db) == 1
    assert prune_vectors(view, db=db) == 0
    with pytest.raises(PermissionError):
        read_vector(view, pin, embed=embed, db=db)


def test_overscoped_and_conflicting_csv_never_reaches_milvus(db):
    first = passage(deepcopy(ROW))
    for rows in [
        [first, first],
        [{**first, "text": "unapproved"}],
        [passage({**ROW, "subject": "another"})],
        [passage({**ROW, "object": "other"})],
        [passage({**ROW, "injection": "dispatch"})],
        [passage({**ROW, "evidence_hash": "missing"})],
    ]:
        with pytest.raises(PermissionError):
            build_vector(SOURCE, rows, embed=embed, db=db)
    assert not db.list_collections()


def test_prune_only_changed_source_and_keep_other_desks(view, db):
    install(view, db)
    other = "correction-" + "b" * 64 + ".csv"
    related = build_vector(other, [passage({**ROW, "desk": "Other"})], embed=embed, db=db)
    view.read.side_effect = PermissionError
    view.registry.resolve.side_effect = PermissionError
    assert prune_vectors(view, db=db, source=SOURCE) == 1
    table = db.get_collection(db.list_collections()[0])
    assert table.query(output_fields=["id"]) == [{"id": related["vector_id"]}]
    with pytest.raises(PermissionError):
        prune_vectors(view, db=db, source="*")


def test_citation_is_bound_to_one_physical_lookup(view, db):
    pin = install(view, db)
    query = Mock(side_effect=embed)
    claim = read_vector_evidence(view, pin, embed=query, db=db)
    assert claim == {
        **pin,
        "kind": "vector",
        "evidence": {
            "chunk_id": SOURCE + "::row_0",
            "evidence_hash": ROW["evidence_hash"],
            "driver": "valuation",
        },
    }
    query.assert_called_once()
    view.read.assert_called_once_with(SOURCE)
    view.current.assert_called_once()
    claim["evidence"]["driver"] = "inventory"
    assert view.read.return_value["index"]["passages"][0]["cells"]["object"] == "valuation"


def test_changed_release_and_unrelated_rows_never_trigger_query(view, db):
    pin = install(view, db)
    query = Mock(side_effect=AssertionError)
    view.read.return_value["version"] = True
    with pytest.raises(PermissionError):
        read_vector_evidence(view, pin, embed=query, db=db)
    install(view, db, row={**ROW, "desk": "another"})
    with pytest.raises(PermissionError):
        read_vector_evidence(view, pin, embed=query, db=db)
    query.assert_not_called()


def test_evidence_cannot_outlive_revocation_or_missing_index(view, db):
    pin = install(view, db)
    view.current.return_value = False
    with pytest.raises(PermissionError):
        read_vector_evidence(view, pin, embed=embed, db=db)
    view.current.return_value = True
    db.get_collection(db.list_collections()[0]).delete([view.read.return_value["index"]["vector_id"]])
    with pytest.raises(PermissionError):
        read_vector_evidence(view, pin, embed=embed, db=db)


def test_identity_swap_during_postcheck_rejects_even_a_valid_hit(view, db):
    pin = install(view, db)

    def reassigned(_):
        view.reader = "new-reader"
        return True

    view.current.side_effect = reassigned
    with pytest.raises(PermissionError):
        read_vector_evidence(view, pin, embed=embed, db=db)
