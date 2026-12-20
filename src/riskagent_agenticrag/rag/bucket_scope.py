"""Bind a general weight to an eligible bucket using a published classification table."""

from __future__ import annotations

import json
import re
from hashlib import sha1, sha256
from pathlib import Path

from langchain_core.documents import Document

from riskagent_agenticrag.tenor_matrix import _vega_weights

ROLES = ("weight_heading", "weight_rule", "bucket_scope", "bucket_caption", "bucket_members")
VERSION = ("source", "document_version", "snapshot_id")
HEADING = re.compile(
    r"(?im)^\s*(\d+\.\d+)\s+reference credit spread vega risk factors? for a given bucket"
)
SCOPE = re.compile(
    r"(?i)Reference credit spread risk is subject to both delta and vega risk capital requirements\.\s+"
    r"Buckets\s+for delta and vega risks are set as follows"
)
CAPTION = re.compile(
    r"(?i)Buckets for reference credit spread risk Table (\d+)\s+Bucket number Credit quality Sector"
)
EXCEPTION = re.compile(r"\b(?:except|unless|excluding|override|instead|other than)\b", re.I)


def requested_bucket(text: str) -> str | None:
    if not re.search(r"\breference credit spread vega\b", text, re.I) or not re.search(
        r"\bweight\b", text, re.I
    ):
        return None
    ids = re.findall(r"\bbucket\s+(\d+)\b", text, re.I)
    return ids[0] if len(ids) == 1 else None


def legacy_snapshot(folder: Path, source: str, passages: list[Document]) -> str | None:
    """Bind unversioned chunks to the persisted index and its actual source bytes."""
    try:
        path = Path(source).resolve()
        if not path.is_relative_to(Path("corpus").resolve()) or not path.is_file():
            return None
        manifest = json.loads((folder / "index_manifest.json").read_bytes())
        entry = manifest["sources"][source]
        data = path.read_bytes()
        # The legacy indexer uses SHA-1 as its change detector. Commit the
        # full source and index to an independent SHA-256 snapshot below.
        if sha1(data, usedforsecurity=False).hexdigest() != entry["sha1"]:
            return None
        payload = (folder / "sparse_corpus.jsonl").read_bytes()
        rows = [
            r
            for line in payload.splitlines()
            if line.strip() and (r := json.loads(line))["metadata"]["source"] == source
        ]
        if len(rows) != entry["chunks"] or not rows:
            return None
        keys = ("chunk_id", "page", "parent_id", "chunk_index", "document_version", "snapshot_id")
        expected = {
            tuple(row["metadata"].get(k) for k in keys): row["page_content"] for row in rows
        }
        if len(expected) != len(rows) or any(
            expected.get(tuple(d.metadata.get(k) for k in keys)) != d.page_content
            for d in passages
            if d.metadata.get("source") == source
        ):
            return None
        return "sha256:" + sha256(data).hexdigest() + ":" + sha256(payload).hexdigest()
    except (KeyError, OSError, TypeError, ValueError, RuntimeError):
        return None


def _same_edition(group: list[dict]) -> bool:
    lead, weight, scope, caption, members = group
    if not lead.get("document_version") and not lead.get("snapshot_id"):
        return False
    if not lead.get("source") or len({r.get("chunk_id") for r in group}) != len(group):
        return False
    if not all(
        r.get("chunk_id")
        and r.get("parent_id")
        and r.get("text")
        and all(r.get(key) == lead.get(key) for key in VERSION)
        and all(type(r.get(key)) is int for key in ("page", "chunk_index"))
        for r in group
    ):
        return False
    return (
        all(
            a["page"] == b["page"]
            and a["parent_id"] == b["parent_id"]
            and a["chunk_index"] + 1 == b["chunk_index"]
            for a, b in ((lead, weight), (caption, members))
        )
        and 0 <= caption["page"] - scope["page"] <= 1
        and caption["page"] < lead["page"]
        and scope["chunk_index"]
        < caption["chunk_index"]
        < members["chunk_index"]
        < lead["chunk_index"]
    )


def _listed(bucket: str, caption: str, members: str) -> bool:
    """Read row-start ordinals only after a verifiable overlap in the two chunks."""
    header = CAPTION.search(caption)
    if not header:
        return False
    left, right = caption[header.end() :].strip(), members.strip()
    for size in range(min(len(left), len(right)), 15, -1):
        if left.endswith(right[:size]):
            right = right[size:]
            break
    else:
        return False
    table = re.split(r"(?m)^\s*\d+\.\d+\s+", left + right, maxsplit=1)[0]
    ids = re.findall(r"(?m)^\s*([1-9]\d*)\s+(?=[A-Za-z(])", table)
    return ids == [str(i) for i in range(1, len(ids) + 1)] and bucket in ids


def linked_evidence(bucket: str, items: list[dict], statement: str = "") -> list[dict]:
    """Recheck the visible windows after sanitization, truncation and citation binding."""
    marked = [item for item in items if item.get("evidence_kind") in ROLES]
    by_role = {r["evidence_kind"]: r for r in marked}
    if len(marked) != len(ROLES) or set(by_role) != set(ROLES):
        return []
    group = [by_role[key] for key in ROLES]
    if not _same_edition(group) or any(EXCEPTION.search(r["text"]) for r in group):
        return []
    lead, weight, scope, caption, members = (row["text"] for row in group)
    if not SCOPE.search(scope) or not _listed(bucket, caption, members):
        return []
    heading = HEADING.match(lead)
    if not heading or len(_vega_weights([lead, weight])) != 1:
        return []
    if statement:
        table = CAPTION.search(caption)[1]
        if any(i != table for i in re.findall(r"\bTable (\d+)", statement, re.I)) or any(
            i != heading[1] for i in re.findall(r"\bsection (\d+\.\d+)", statement, re.I)
        ):
            return []
    return group


def scoped_weight_docs(
    bucket: str, continuation: Document, passages: list[Document], folder: Path | None = None
) -> list[Document]:
    """Use one ordered source revision. Never substitute a delta or correlation table."""
    m = continuation.metadata
    pos = m.get("chunk_index")
    if type(pos) is not int:
        return []
    nearby = [
        d
        for d in passages
        if all(d.metadata.get(k) == m.get(k) for k in VERSION)
        and type(d.metadata.get("chunk_index")) is int
        and pos - 16 <= d.metadata["chunk_index"] <= pos
    ]
    revision = {}
    if not m.get("document_version") and not m.get("snapshot_id"):
        fingerprint = legacy_snapshot(folder, m["source"], nearby) if folder else None
        if not fingerprint:
            return []
        revision["snapshot_id"] = fingerprint
    ordered = {d.metadata["chunk_index"]: d for d in nearby}
    scopes = [n for n, d in ordered.items() if SCOPE.search(d.page_content)]
    captions = [n for n, d in ordered.items() if CAPTION.search(d.page_content)]
    if (
        len(ordered) != len(nearby)
        or pos - 1 not in ordered
        or pos not in ordered
        or len(scopes) != 1
        or len(captions) != 1
        or captions[0] + 1 not in ordered
    ):
        return []
    start, title = scopes[0], captions[0]
    if any(
        n not in ordered or EXCEPTION.search(ordered[n].page_content) for n in range(start, pos + 1)
    ):
        return []
    result = []
    for role, n in zip(ROLES, (pos - 1, pos, start, title, title + 1), strict=True):
        doc = ordered[n]
        text = doc.page_content
        match = {"weight_heading": HEADING, "bucket_scope": SCOPE, "bucket_caption": CAPTION}.get(
            role
        )
        if match:
            found = match.search(text)
            if not found:
                return []
            text = text[found.start() :]
        result.append(
            Document(
                page_content=doc.page_content,
                metadata={
                    **doc.metadata,
                    **revision,
                    "evidence_kind": role,
                    "expanded_text": text.strip(),
                },
            )
        )
    records = [{**d.metadata, "text": d.metadata["expanded_text"]} for d in result]
    return result if linked_evidence(bucket, records) else []


def weight_answer(question: str, records: list[dict]) -> str | None:
    """Specific weight requests require the scope even if the rate is uniform."""
    bucket = requested_bucket(question)
    if not bucket or re.search(
        r"\b(?:and|compare|why|how|or|except|delta|shock|sensitivity)\b", question, re.I
    ):
        return None
    group = linked_evidence(bucket, records)
    if not group:
        return "1) TLDR\n- Missing evidence: Cannot verify bucket membership and the applicable weight in one document."
    section = HEADING.match(group[0]["text"])[1]
    (value,) = _vega_weights([row["text"] for row in group[:2]])
    table = CAPTION.search(group[3]["text"])[1]
    return (
        f"1) TLDR\n- For bucket {bucket} in Table {table}, the reference credit spread vega risk "
        f"weight is {value}% under section {section}, which sets the weight for a given bucket."
    )
