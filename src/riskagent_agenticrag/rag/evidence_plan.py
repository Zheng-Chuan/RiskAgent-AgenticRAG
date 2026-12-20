"""Bounded second pass over original passages and a caller-authorized catalog."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable

from langchain_core.documents import Document

Provider = Callable[[], list[Document]]


def plan(question: str) -> list[str]:
    q = question.strip().rstrip("?.")
    comparison = re.fullmatch(
        r"(?:what (?:is|are) the differences? between|compare) (.+?) (?:and|with|vs\.?) (.+)",
        q,
        re.I,
    )
    if comparison:
        a, b = comparison.groups()
        # Shared noun in e.g. 'short and long positions'.
        if " and " in q.lower() and " " not in a and a.islower() and len(b.split()) == 2 and b.islower():
            a += " " + b.split()[-1]
        return [a, b]
    definition = re.fullmatch(
        r"(?:what (?:is|are)|define|explain) (?:the |an? )?([\w .()-]{2,90})", q, re.I
    )
    if not definition or re.search(
        r"\b(?:amount|weight|percentage|value of|number of|rate of|correlation between|how|when|and|under|role of|difference)\b",
        q,
        re.I,
    ):
        return []
    return [definition[1]]


def _normalize(s: str) -> str:
    return (
        " ".join(re.sub(r"[-‐‑–—]", " ", s.casefold()).split())
        .strip(".,:;")
        .replace("historical ", "historic ")
    )


def _names(term: str) -> set[str]:
    short = re.search(r"\s*\(([\w.-]+)\)$", term)
    if short:
        return {_normalize(term[: short.start()]), _normalize(short[1])}
    core = _normalize(re.split(" in ", term, flags=re.I)[0])
    names = {_normalize(term), core}
    if core.endswith(" probability"):
        names.add("probability of " + core.removesuffix(" probability"))
    return names


def snapshot(docs: list[Document]) -> str:
    values = []
    for d in docs:
        meta = d.metadata
        if not all(meta.get(k) for k in ("source", "chunk_id", "document_version", "content_hash")):
            raise ValueError("Unversioned evidence")
        values.append(json.dumps([meta, d.page_content], sort_keys=True, ensure_ascii=False))
    return hashlib.sha256(json.dumps(sorted(values)).encode()).hexdigest()


def _definition(text: str, names: set[str]) -> bool:
    body = _normalize(text)
    return any(
        re.search(
            r"(?<!\w)"
            + re.escape(name)
            + r"(?: \([^)]{1,50}\))?\s*(?:[:–—]| (?:is|are|refers to|means|measures|describes|compares) )[^.\n]{20,}",
            body,
        )
        for name in names
        if name in body
    )


def _catalog_match(doc: Document, names: set[str]) -> bool:
    m = doc.metadata
    titles = {_normalize(t) for t in [m.get("title", ""), *m.get("aliases", [])] if t}
    titles.update(re.sub(r"\s*\([\w.-]+\)$", "", t) for t in tuple(titles))
    return (bool(names & titles) or _definition(doc.page_content[:900], names)) and len(
        doc.page_content.split()
    ) >= 5


class EvidencePlanner:
    def __init__(self, docs: list[Document]):
        self.passages = [
            d
            for d in docs
            if d.metadata.get("chunk_type") != "table"
            and d.metadata.get("source")
            and d.metadata.get("chunk_id")
        ]

    def complete(self, terms: list[str], docs: list[Document], k: int, provider: Provider | None):
        from riskagent_agenticrag.llm.generate import evidence_windows

        windows = evidence_windows(docs)
        needed = [
            term for term in terms if not any(_definition(t, _names(term)) for _, _, t in windows)
        ]
        trace = {
            "subjects": terms,
            "missing_before": needed,
            "inserted": [],
            "catalog_enabled": provider is not None,
        }
        if not needed or k < 2:
            return docs, trace
        catalog = provider() if provider else []
        if provider:
            trace["snapshot"] = snapshot(catalog)
        chosen = []
        existing = {d.metadata.get("chunk_id") for d in docs}
        for term in needed:
            names = _names(term)
            # Recover evidence buried by parent expansion or by truncation.
            for i, doc in enumerate(docs):
                body = doc.page_content
                if not _definition(body, names):
                    continue
                offsets = [body.lower().find(n) for n in names if n in body.lower()]
                if not offsets:
                    continue
                start = max(0, min(offsets) - 240)
                excerpt = body[start : start + 900]
                if not _definition(excerpt, names):
                    continue
                docs = list(docs)
                docs[i] = Document(
                    page_content=body,
                    metadata={
                        **doc.metadata,
                        "expanded_text": excerpt,
                        "excerpt_start": start,
                        "evidence_origin": "refocused",
                        "evidence_subject": term,
                    },
                )
                trace.setdefault("refocused", []).append(doc.metadata["chunk_id"])
                break
            if any(_definition(t, names) for _, _, t in evidence_windows(docs)):
                continue
            matches = [d for d in catalog if _catalog_match(d, names)]
            matches.sort(
                key=lambda d: (
                    not any(_normalize(d.page_content).startswith(name + " ") for name in names),
                    "definition" not in d.metadata.get("kinds", []),
                    not _definition(d.page_content[:900], names),
                    d.metadata.get("start_line", 0),
                )
            )
            if (
                len(
                    {
                        d.metadata["content_hash"]
                        for d in matches
                        if "definition" in d.metadata.get("kinds", [])
                    }
                )
                > 1
            ):
                trace.setdefault("ambiguous", []).append(term)
                direct = [
                    d
                    for d in matches
                    if any(_normalize(d.page_content).startswith(name + " ") for name in names)
                ]
                if len({_normalize(d.page_content) for d in direct}) == 1:
                    matches = direct
                elif len({d.metadata["content_hash"] for d in direct}) == 1:
                    matches = direct
                else:
                    matches = []
            local = [
                d
                for d in self.passages
                if d.metadata["chunk_id"] not in existing
                and (
                    _definition(d.page_content[:900], names)
                    or any(
                        len(name) > 8
                        and re.search(
                            r"(?<!\w)" + re.escape(name) + r" (?:test|t est|\(ie|framework)\b",
                            _normalize(d.page_content[:900]),
                        )
                        for name in names
                    )
                )
            ]
            sources = {d.metadata.get("source") for d in docs}
            local.sort(
                key=lambda d: (
                    not _definition(d.page_content[:900], names),
                    d.metadata["source"] not in sources,
                )
            )
            for d in matches[:1] or local:
                cid = d.metadata["chunk_id"]
                if cid in existing:
                    continue
                external = bool(matches)
                chosen.append(
                    Document(
                        page_content=d.page_content,
                        metadata={
                            **d.metadata,
                            "evidence_subject": term,
                            "evidence_origin": "catalog" if external else "corpus",
                        },
                    )
                )
                existing.add(cid)
                trace["inserted"].append(cid)
                break

        # Keep rank 1 and prioritize the new evidence.
        # Retain a source companion deliberately added to the tail by the first pass.
        rest = docs[1:]
        if rest and rest[-1].metadata.get("indexing_sources") and len(docs) + len(chosen) > k:
            rest = rest[: max(0, k - len(chosen) - 2)] + rest[-1:]
        merged = (docs[:1] + chosen + rest)[:k]
        windows = evidence_windows(merged)
        trace["visible_ids"] = [d.metadata["chunk_id"] for d, _, _ in windows]
        trace["inserted"] = [cid for cid in trace["inserted"] if cid in trace["visible_ids"]]
        trace["missing_explicit_definition"] = [
            term
            for term in terms
            if not any(_definition(text, _names(term)) for _, _, text in windows)
        ]

        return merged, trace
