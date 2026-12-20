from hashlib import sha256

import pytest
from langchain_core.documents import Document

from riskagent_agenticrag.llm.generate import generate_answer
from riskagent_agenticrag.rag.agentic_primitives import (
    attach_citations_to_each_paragraph,
    build_claims_from_answer,
    build_evidence_set_from_docs,
)
from riskagent_agenticrag.rag.bucket_scope import linked_evidence
from riskagent_agenticrag.rag.companion import CompanionIndex, focus_metric
from riskagent_agenticrag.rag.evidence_plan import EvidencePlanner, _focus_direct_rules
from riskagent_agenticrag.rag.pipeline import extract_citations
from riskagent_agenticrag.validators.gates import evidence_gate


def doc(body, n, page):
    return Document(
        page_content=body,
        metadata={
            "source": "manual",
            "parent_id": f"pg-{page}",
            "page": page,
            "document_version": "2025",
            "snapshot_id": "v3",
            "chunk_index": n,
            "chunk_id": f"source-{n}",
        },
    )


def materials():
    first = "2 IG Banking and insurance companies"
    overlap = "The reference names are shifted simultaneously"
    return [
        doc(
            "2.88 Reference credit spread risk is subject to both delta and vega risk capital requirements. "
            "Buckets for delta and vega risks are set as follows.",
            1,
            8,
        ),
        doc(
            "Buckets for reference credit spread risk Table 14\nBucket number Credit quality Sector\n"
            "1 IG Industrial sectors\n" + first,
            2,
            9,
        ),
        doc(first + "\n3 Government bonds\n4 Transport\n2.89 Other controls", 3, 9),
        doc("2.90 Delta risk weights Table 24", 4, 10),
        doc(
            "Bucket 3 7%\n2.91 Reference credit spread vega risk factors for a given bucket:\n"
            + overlap,
            5,
            11,
        ),
        doc(
            overlap
            + " by an amount determined separately. Risk weights for reference credit spread "
            "volatilities are set to 75%.",
            6,
            11,
        ),
    ]


Q = "Which risk weight applies to reference credit spread vega risk in bucket 3?"


def test_weight_uses_classification_and_rule_only():
    docs = materials()
    selected = focus_metric(Q, CompanionIndex(docs).include(Q, [docs[4]], 5))
    assert len(selected) == 5 and not any("Table 24" in d.page_content for d in selected)
    answer = generate_answer(Q, selected)
    assert "75%" in answer and "bucket 3" in answer and "Table 14" in answer
    evidence = build_evidence_set_from_docs(selected, include_text=True)
    with_citations = attach_citations_to_each_paragraph(answer, evidence)
    claims = build_claims_from_answer(with_citations, evidence_set=evidence)
    assert len(claims) == 1 and len(claims[0]["evidence_ids"]) == 5
    assert evidence_gate(claims, evidence) is None
    wrong = dict(claims[0], statement=claims[0]["statement"].replace("Table 14", "Table 3"))
    assert evidence_gate([wrong], evidence)["category"] == "evidence_numeric_mismatch"
    claims[0]["evidence_ids"].pop()
    assert evidence_gate(claims, evidence)["category"] == "evidence_numeric_mismatch"
    for d, ref in zip(selected, extract_citations(selected), strict=True):
        start, stop = ref["chunk_span"]
        assert ref["quote"] == d.page_content[start:stop]
        assert ref["chunk_sha256"] == sha256(d.page_content.encode()).hexdigest()


@pytest.mark.parametrize(
    "key,value",
    [
        ("page", 7),
        ("parent_id", "different"),
        ("snapshot_id", "v2"),
        ("source", "other"),
        ("chunk_index", 55),
        ("document_version", "2026"),
        ("text", "3 Government bonds\n4 Transport"),
    ],
)
def test_classification_cannot_cross_designations_or_gaps(key, value):
    docs = materials()
    selected = CompanionIndex(docs).include(Q, [docs[4]], 5)
    evidence = build_evidence_set_from_docs(selected, include_text=True)
    assert linked_evidence("3", evidence)
    assert not linked_evidence("1", evidence + [evidence[1]])
    assert not linked_evidence("20", evidence)
    evidence[-1][key] = value
    assert not linked_evidence("3", evidence)


def test_incomplete_or_conflicting_source_blocks_an_answer():
    docs = materials()
    for candidate in [docs[1:], docs + [docs[0]], docs[:3] + docs[4:]]:
        selected = CompanionIndex(candidate).include(Q, [docs[4]], 5)
        assert "Missing evidence" in generate_answer(Q, selected)
    docs[3].page_content += " Except for a special category."
    selected = CompanionIndex(docs).include(Q, [docs[4]], 5)
    assert "Missing evidence" in generate_answer(Q, selected)


def test_focus_and_positions_require_an_exact_nonambiguous_quote():
    rule = "Assets that do not meet the requirements for the cash eligibility test are deemed excluded."
    original = doc("A preceding definition. " + rule + " Other terms.", 5, 1)
    focused = _focus_direct_rules(["cash eligibility"], [original])
    (ref,) = extract_citations(focused)
    assert ref["quote"] == rule
    assert ref["chunk_span"][0] == original.page_content.index(rule)
    original.page_content += " Except if explicitly authorized."
    assert _focus_direct_rules(["cash eligibility"], [original]) == [original]
    original.metadata["expanded_text"] = "Absent passage"
    assert "chunk_span" not in extract_citations([original])[0]
    original.page_content = "Repeated. Repeated."
    original.metadata["expanded_text"] = "Repeated."
    assert "quote" not in extract_citations([original])[0]


def test_background_already_ranked_is_kept_once():
    title = doc("A summary of investments", 1, 2)
    related = doc("The investment rate on a trading portfolio includes dividends.", 2, 2)
    entry = doc(
        "The InvAC (Investment Asset Cost) is the annual rate on a trading portfolio.", 5, 3
    )
    entry.metadata.update(title="InvAC", content_hash="abc", kinds=["definition"])
    docs = [title, doc("Unrelated", 3, 7), doc("Overview", 4, 9), related]
    answer, trace = EvidencePlanner(docs).complete(["InvAC"], docs, 4, lambda: [entry])
    assert trace["promoted"] == ["source-2"]
    assert trace["inserted"] == ["source-5"]
    assert [d.metadata["chunk_id"] for d in answer].count("source-2") == 1


def test_unversioned_cross_page_chain_requires_source_and_index_snapshot(tmp_path, monkeypatch):
    import json
    from hashlib import sha1

    monkeypatch.chdir(tmp_path)
    path = tmp_path / "corpus" / "terms.txt"
    path.parent.mkdir()
    path.write_text("Published manual")
    source = "corpus/terms.txt"
    docs = materials()
    for d in docs:
        d.metadata.pop("document_version")
        d.metadata.pop("snapshot_id")
        d.metadata["source"] = source
    manifest = {
        "sources": {
            source: {
                "sha1": sha1(path.read_bytes(), usedforsecurity=False).hexdigest(),
                "chunks": len(docs),
            }
        }
    }
    (tmp_path / "index_manifest.json").write_text(json.dumps(manifest))
    rows = [{"metadata": d.metadata, "page_content": d.page_content} for d in docs]
    (tmp_path / "sparse_corpus.jsonl").write_text("\n".join(json.dumps(row) for row in rows))

    def chain(folder):
        selected = CompanionIndex(docs, persist_dir=folder).include(Q, [docs[4]], 5)
        return linked_evidence("3", build_evidence_set_from_docs(selected, include_text=True))

    assert not chain(None)
    assert len({r["snapshot_id"] for r in chain(tmp_path)}) == 1
    docs[2].page_content += " Edited."
    assert not chain(tmp_path)
    docs[2].page_content = rows[2]["page_content"]
    path.write_text("Replaced document")
    assert not chain(tmp_path)
