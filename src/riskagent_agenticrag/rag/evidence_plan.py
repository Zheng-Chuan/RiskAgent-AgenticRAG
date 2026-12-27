"""Bounded second pass over original passages and a caller-authorized catalog."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable

from langchain_core.documents import Document

from riskagent_agenticrag.rag.passage_scope import same_scope, source_position
from riskagent_agenticrag.rag.request_view import lookup_form

Provider = Callable[[], list[Document]]


def plan(question: str) -> list[str]:
    q = " ".join(lookup_form(question).split()).rstrip("?.？")
    q = re.sub(r"^(?:please |could you |can you )(?=compare |contrast |define |explain )", "", q, flags=re.I)
    q = re.sub(r"^how (?:does|do) (.+?) differ from (.+)$", r"compare \1 with \2", q, flags=re.I)
    q = re.sub(r"^what (?:does|do) (.+?) mean$", r"define \1", q, flags=re.I)
    comparison = re.fullmatch(
        r"(?:what (?:is|are) the differences? between|compare|contrast) (.+?) (?:and|with|versus|vs\.?) (.+)",
        q,
        re.I,
    )
    if comparison:
        a, b = comparison.groups()
        if re.search(r"\b(?:and|or|versus|vs)\b", b, re.I):
            return []  # An ambiguous multi-way request needs the full retrieval path.
        # Shared noun in e.g. 'short and long positions'.
        if (
            " and " in q.lower()
            and " " not in a
            and a.islower()
            and len(b.split()) == 2
            and b.islower()
        ):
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
    # Decimal versions of Roman-numbered framework revisions occur in regulatory prose.
    revision = re.fullmatch(r"(.+) (i{1,3}|iv|v)(\.\d+)", core)
    if revision:
        major = ("i", "ii", "iii", "iv", "v").index(revision[2]) + 1
        names.add(f"{revision[1]} {major}{revision[3]}")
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
    # Regulatory glossaries have section numbers and definitions spanning
    # multiple physical lines. Require the expanded name or its exact alias.
    for number in re.finditer(
        r"(?m)^\s*\d+(?:\.\d+)+[ \t]+([^:\n]{2,85}):[ \t]+", text
    ):
        label = _normalize(number[1])
        base = re.sub(r"\s*\([a-z]{2,10}\)$", "", label)
        if base not in names:
            continue
        tail = re.split(r"(?m)^\s*\d+(?:\.\d+)+\s+", text[number.end():], maxsplit=1)[0]
        if re.match(r"(?i)(?:a |an |the |any )[^.]{18,460}\.", " ".join(tail.split())):
            return True
    # A colon inside navigation text or a cross-reference is not a glossary entry.
    for line in text.splitlines():
        entry = re.fullmatch(r"\s*(?:[-*•]\s+)?([^:]{2,70}):\s+([^:]{20,})", line)
        if entry and _normalize(entry[1]) in names and (line.strip().startswith(("-","*","•")) or line.rstrip().endswith(".")) and not re.search(r"https?://|§",entry[2]):
            return True
    body = _normalize(text)
    return any(
        re.search(
            r"(?<!\w)"
            + re.escape(name)
            + r"(?: \([^)]{1,50}\))?\s*(?: (?:is|are|refers to|means|measures|describes|compares|formulates|develops|establishes|provides|represents|sets|requires|protects|consists of) )[^.\n]{20,}",
            body,
        )
        for name in names
        if name in body
        # "ABC measures and reports" uses measures as a noun. A short
        # abbreviation followed by that word is not a definition by itself.
        and not (len(name) <= 5 and name + " measures " in body and
                 any(len(n) > len(name) for n in names))
    )


def _catalog_match(doc: Document, names: set[str]) -> bool:
    m = doc.metadata
    titles = {_normalize(t) for t in [m.get("title", ""), *m.get("aliases", [])] if t}
    titles.update(re.sub(r"\s*\([\w.-]+\)$", "", t) for t in tuple(titles))
    text = doc.page_content[:900]
    # A term label is a locator. Only use a window containing the concept itself.
    visible = any(re.search(r"(?<!\w)" + re.escape(n) + r"(?!\w)", _normalize(text)) for n in names)
    return len(text.split()) >= 5 and (bool(names & titles) and visible or _definition(text, names))


def _role(doc: Document, names: set[str]) -> int:
    """Rank explanatory content ahead of headings, citations and abbreviation lists."""
    text = _normalize(doc.page_content[:900])
    if re.search(r"\bisbn\b|\bbibliography\b|https?://", text):
        return 0
    if _definition(text, names):
        return 4
    for name in names:
        if len(name) < 5:
            continue
        if re.search(
            r"(?<!\w)" + re.escape(name) + r" (?:t\s*est|framework|requirement|approach)\b.{0,60}?"
            r"\b(?:requires?|must|determines?|deemed|based on|defined)\b",
            text,
        ):
            return 3
        if re.search(r"(?<!\w)" + re.escape(name) + r" \(i\.?e\.?\s", text):
            return 2
    return 0


def _contrast(doc: Document, terms: list[str]) -> int:
    """Look for an explicit relationship between both subjects in one passage."""
    text = _normalize(doc.page_content[:900])
    if not all(
        any(re.search(r"(?<!\w)" + re.escape(n) + r"(?!\w)", text) for n in _names(t))
        for t in terms
    ):
        return 0
    if re.search(
        r"\b(as opposed to|whereas|unlike|in contrast|remained unaddressed|replaced by)\b", text
    ):
        return 3
    if re.search(r"\b(consists of|boundary between|compared with|differences between)\b", text):
        return 2
    return 0


def _application(d: Document, names: set[str]) -> int:
    """Locate an independent prose description of where a defined parameter enters a calculation."""
    text = _normalize(d.page_content[:900])
    if not re.search(r"\b(?:formula|calculation|equation|computed|calculated|used for)\b", text):
        return 0
    # Regulatory PDFs often append a footnote number directly to a noun.
    for n in sorted(names, key=len, reverse=True):
        if " " not in n:
            continue
        if re.search(r"(?<!\w)" + re.escape(n) + r"\d{0,2}\s*\([a-z]{2,8}\)", text):
            return 2
        if re.search(r"(?<!\w)" + re.escape(n) + r"(?!\w)", text):
            return 1
    return 0


def _related_glossary(anchor: Document, passages: list[Document], subject: str) -> Document | None:
    """Find the immediate continuation of a glossary, keeping similar entries distinct."""
    if not re.fullmatch(r"[A-Z]{3,7}", subject):
        return None
    meta = anchor.metadata
    if not meta.get("parent_id") or not meta.get("source"):
        return None
    pattern = r"\b" + subject + r"\s*,\s*([A-Z][a-z]+(?: [A-Z][a-z]+){2,5})[:,]"
    hit = re.search(pattern, " ".join(anchor.page_content.split()))
    if not hit:
        return None
    candidates = [
        d
        for d in passages
        if all(
            d.metadata.get(k) == meta.get(k)
            for k in ("source", "parent_id", "document_version", "snapshot_id")
        )
    ]
    exact = [
        d
        for d in candidates
        if d.metadata["chunk_id"] == meta.get("chunk_id") and d.page_content == anchor.page_content
    ]
    if len(exact) != 1 or type(pos := exact[0].metadata.get("chunk_index")) is not int:
        return None
    family = " ".join(hit[1].split()[-2:])
    # Require a substantive connection beyond the shared suffix.
    qualifier = hit[1].split()[0].lower()
    continuation = [
        d
        for d in candidates
        if d.metadata.get("chunk_index") == pos + 1
        and re.search(r"\b" + re.escape(qualifier) + r"\b", d.page_content, re.I)
        and re.match(
            r"[A-Z]{2,7}\s*,\s*[A-Z][a-z]+ " + re.escape(family) + r"[:,]",
            " ".join(d.page_content.split()),
        )
    ]
    return continuation[0] if len(continuation) == 1 else None


def _concept_words(text: str) -> set[str]:
    """Shared stems for spelling variants, including collateralised/collateralized."""
    return {
        re.sub(r"(?:i[sz](?:ed|ation)|s)$", "", w)
        for w in re.findall(r"[a-z]{4,}", text.lower())
        if w
        not in {
            "this",
            "that",
            "from",
            "their",
            "which",
            "based",
            "adjustment",
            "valuation",
            "these",
            "with",
            "they",
            "under",
            "also",
            "such",
            "more",
            "than",
            "have",
            "when",
        }
    }


def _explanatory_neighbor(
    anchor: Document, definition: Document, subject: str, passages: list[Document]
) -> Document | None:
    """Search the anchored chapter using a validated long form, not a fuzzy acronym."""
    meta = anchor.metadata
    if not meta.get("parent_id") or not re.fullmatch(r"[A-Z][A-Za-z]{2,8}", subject):
        return None
    body = " ".join(definition.page_content.split())
    label = re.search(
        r"\b" + re.escape(subject) + r" \(([A-Z][a-z]+(?: [A-Z][a-z]+){1,5})\) is ", body
    )
    if not label:
        return None
    heads = _concept_words(label[1])
    words = _concept_words(body)
    candidates = []
    for doc in passages:
        if not all(
            meta.get(key) == doc.metadata.get(key)
            for key in ("source", "parent_id", "document_version", "snapshot_id")
        ):
            continue
        content = _concept_words(doc.page_content[:900])
        if not heads & content or len(content & words) < 3 or "ISBN" in doc.page_content:
            continue
        candidates.append((len(heads & content), len(words & content) / max(1, len(content)), doc))
    return max(candidates, key=lambda item: item[:2])[2] if candidates else None


def _focus_direct_rules(terms: list[str], docs: list[Document]) -> list[Document]:
    """Show the complete source sentence for a named decision or scoped definition."""
    if len(terms) != 1:
        return docs
    subject = terms[0]
    if subject.casefold().endswith(" eligibility"):
        name = re.escape(subject)
        pattern = re.compile(
            r"(?:^|(?<=\.)\s+)([A-Za-z][^.!?]{0,65}do not meet the requirements for the "
            + name + r" test are deemed [^.!?]{3,85}\.)", re.I,
        )
    elif re.search(r" in [A-Z]{2,8}$", subject):
        names = "|".join(re.escape(n) for n in sorted(_names(subject)))
        pattern = re.compile(
            r"^((?:" + names + r") \([A-Z]{2,6}\) is [^.!?]{20,180}\.)", re.I
        )
    else:
        return docs
    focused = []
    for d in docs:
        body = d.page_content
        matches = list(pattern.finditer(body))
        if len(matches) == 1:
            hit = matches[0]
            # Do not hide an exception or a second interpretation.
            if not re.search(r"\b(?:except|unless|however|instead|but|subject to)\b", body, re.I):
                d = Document(page_content=body, metadata={
                    **d.metadata, "expanded_text": hit[1], "excerpt_start": hit.start(1),
                    "evidence_kind": "direct_rule",
                })
        focused.append(d)
    return focused


def role_request(question: str) -> tuple[str, str] | None:
    """Keep the named calculation separate from the input or instrument."""
    question = lookup_form(question)
    match = re.fullmatch(
        r"(?i:what is the role of|what role (?:does|do)) ([\w -]{2,65}?)"
        r"(?i:(?: play)? in) ([\w -]{2,50})[?.]?", question.strip(),
    )
    if not match or re.search(r"\b(?:and|or|under|between|vs|compare|when)\b", question, re.I):
        return None
    return _normalize(match[1]), _normalize(match[2])


def _role_clause(text: str, subject: str, scope: str) -> bool:
    """A formula listing the term is not an explanation of its purpose."""
    for clause in re.split(r"[.!?;\n]", text):
        body = _normalize(clause)
        if (re.search(r"(?<!\w)" + re.escape(scope) + r"(?!\w)", body)
                and re.search(
                    r"(?<!\w)" + re.escape(subject)
                    + r" (?:is used to|are used to|serves? to|converts?|transforms?|"
                    r"measures?|determines?|represents?|captures?|accounts? for|reflects?) .{8,}",
                    body,
                )):
            return True
    return False


def _scoped_operation(text: str, term: str, scope: str, purpose: bool) -> bool:
    """Require an explicit operation in a scoped prose passage, not a formula inventory."""
    body = _normalize(text) + ("." if text.rstrip().endswith(".") else "")
    if not re.search(r"(?<!\w)" + re.escape(scope) + r"(?!\w)", body):
        return False
    if purpose:
        # A named factor may be expressed in the source as a verb. Require
        # the same grammatical root and a scoped operand in one statement.
        root = re.fullmatch(r"([a-z]{5,}) factors?", term)
        if not root:
            return False
        stem = re.sub(r"ing$", "", root[1])
        if len(stem) < 4:
            return False
        return any(
            re.search(r"(?<!\w)" + re.escape(scope) + r"(?!\w)", clause)
            and re.search(r"\b(?:is|are|equals?|represents?)\b.{0,95}\b"
                          + re.escape(stem) + r"(?:ed|ing) [a-z]{3,}\b", clause)
            for clause in re.split(r"[.!?;]", body)
        )
    return bool(re.search(
        r"(?<!\w)" + re.escape(term)
        + r"(?:\s*\([^)]{1,40}\))?(?::| is| means| refers to) [^.!?;]{0,70}"
          r"\b(?:process|method|procedure|practice|test) (?:of|for|that|to) [a-z]{3,} [^.!?;]{12,}[.]",
        body,
    ))


class EvidencePlanner:
    def __init__(self, docs: list[Document]):
        self.passages = [
            d
            for d in docs
            if d.metadata.get("chunk_type") != "table"
            and d.metadata.get("source")
            and d.metadata.get("chunk_id")
        ]

    def chapter_context(self, question: str, docs: list[Document], k: int):
        """A glossary list can depend on a shared setup immediately preceding its section."""
        subjects = plan(question)
        if len(subjects) != 1 or not re.fullmatch(r"[A-Z]{3,7}", subjects[0]):
            return docs, None
        if len(docs) < 2 or len(docs) > k or k < 3:
            return docs, None
        subject = subjects[0]
        anchor = docs[0]
        pos = source_position(anchor, self.passages)
        if pos is None:
            return docs, None
        label = re.compile(
            rf"\b{re.escape(subject)}\s*,\s*([A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+){{2,6}}):"
        )
        labels = {" ".join(hit.split()) for hit in label.findall(anchor.page_content[:900])}
        if len(labels) != 1:
            return docs, None
        name = labels.pop().split()
        if "".join(w[0] for w in name) != subject:
            return docs, None
        family = " ".join(name[1:]).casefold()
        siblings = {}
        for d in self.passages:
            n = d.metadata.get("chunk_index")
            if type(n) is not int or not pos - 10 <= n <= pos or not same_scope(anchor, d):
                continue
            if n in siblings or not d.page_content.strip():
                return docs, None
            siblings[n] = d
        options = []
        for n, d in siblings.items():
            if n >= pos or not all(i in siblings for i in range(n, pos + 1)):
                continue
            title = d.page_content.strip().splitlines()[-1].strip().casefold()
            if (
                title in {family, family + "s"}
                and len(d.page_content.split()) >= 15
                and siblings[n + 1].page_content.strip().splitlines()[0].strip().casefold() == title
            ):
                options.append(d)
        if len(options) != 1 or any(d.metadata.get("chunk_id") == options[0].metadata["chunk_id"] for d in docs):
            return docs, None
        if len(docs) == k and re.search(rf"\b{re.escape(subject)}\b", docs[-1].page_content):
            return docs, None
        from riskagent_agenticrag.llm.generate import evidence_windows

        # A repeated heading at the very end can be clipped by the shared prompt
        # budget. Use the latest slot where the source and its heading are intact.
        # Never move the primary definition or truncate another explicit mention.
        candidate = options[0]
        retained = docs[:k - 1]
        current = evidence_windows(docs)
        protected = {
            id(d): text for d, _, text in current
            if d is anchor or re.search(rf"\b{re.escape(subject)}\b", text)
        }
        if not label.search(protected.get(id(anchor), "")):
            return docs, None
        for i in range(len(retained), 0, -1):
            proposal = [*retained[:i], candidate, *retained[i:]]
            visible = {id(d): text for d, _, text in evidence_windows(proposal)}
            if len(visible) != len(proposal):
                continue
            if any(visible.get(key) != text for key, text in protected.items()):
                continue
            if visible[id(candidate)] == candidate.page_content.strip():
                return proposal, candidate.metadata["chunk_id"]
        return docs, None

    def complete_operation(self, question: str, docs: list[Document], k: int):
        """Add at most one unambiguous operating definition from the authorized snapshot."""
        from riskagent_agenticrag.llm.generate import evidence_windows

        role = role_request(question)
        terms = plan(question)
        parts = role or (_normalize(terms[0]).split(" in ") if len(terms) == 1 else [])
        if len(parts) != 2 or not docs or k < 2:
            return docs, None
        term, scope = parts

        def applies(text):
            return _scoped_operation(text, term, scope, bool(role))

        if any(applies(t) or (role and _role_clause(t, *role)) for _, _, t in evidence_windows(docs)):
            return docs, None
        existing = {d.metadata.get("chunk_id") for d in docs}
        matches = [
            d for d in self.passages
            if d.metadata["chunk_id"] not in existing and applies(d.page_content[:900])
        ]
        if len(matches) != 1:
            return docs, None
        candidate = matches[0]
        for d in docs:
            if d.metadata.get("source") == candidate.metadata["source"] and any(
                candidate.metadata.get(key) != d.metadata.get(key)
                for key in ("snapshot_id", "document_version")
            ):
                return docs, None
        # Preserve the overview and definition. Evict redundant prose from a
        # repeated source before discarding unique evidence from another one.
        tail = list(docs[1:k])
        if len(tail) == k - 1:
            removable = [i for i,d in enumerate(tail)
                         if not _definition(d.page_content, _names(term))
                         and not d.metadata.get("evidence_origin")
                         and not set(d.metadata.get("indexing_sources") or []) &
                         {"overview_phrase","compound_term","glossary_exact"}]
            if not removable:
                return docs, None
            def redundant(i):
                source = tail[i].metadata.get("source")
                return (sum(d.metadata.get("source") == source for d in docs + [candidate]), i)
            tail.pop(max(removable,key=redundant))
        proposal = [docs[0], candidate, *tail]
        if any(d is candidate and applies(t) for d, _, t in evidence_windows(proposal)):
            return proposal, candidate.metadata["chunk_id"]
        return docs, None

    def complete_role(self, question: str, docs: list[Document], k: int):
        """Recover a scoped purpose clause only if visible support is missing."""
        from riskagent_agenticrag.llm.generate import evidence_windows

        role = role_request(question)
        if not role or not docs or k < 2:
            return docs, None
        trace = {"role": list(role), "inserted": []}
        if any(_role_clause(t, *role) for _, _, t in evidence_windows(docs)):
            return docs, trace
        existing = {d.metadata.get("chunk_id") for d in docs}
        matches = [
            d for d in self.passages if d.metadata["chunk_id"] not in existing
            and _role_clause(d.page_content[:900], *role)
        ]
        # Keep the original ranking on ambiguity, e.g. conflicting editions.
        if len(matches) == 1:
            candidate = matches[0]
            proposal = [docs[0], candidate, *docs[1:]][:k]
            if any(d is candidate and _role_clause(t, *role)
                   for d, _, t in evidence_windows(proposal)):
                trace["inserted"].append(candidate.metadata["chunk_id"])
                return proposal, trace
        return docs, trace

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
        if len(terms) == 2 and not any(_contrast(d, terms) for d in docs):
            needed = terms.copy()
        sibling = (
            _related_glossary(docs[0], self.passages, terms[0])
            if docs and len(terms) == 1
            else None
        )
        if (not needed and not sibling) or k < 2:
            return _focus_direct_rules(terms, docs), trace
        catalog = provider() if provider else []
        if provider:
            trace["snapshot"] = snapshot(catalog)
        chosen = []
        existing = {d.metadata.get("chunk_id") for d in docs}
        if len(terms) == 2:
            options = [
                d
                for d in [*catalog, *self.passages]
                if d.metadata["chunk_id"] not in existing and _contrast(d, terms)
            ]
            if options:
                best = max(options, key=lambda d: _contrast(d, terms))
                chosen.append(
                    Document(
                        page_content=best.page_content,
                        metadata={
                            **best.metadata,
                            "evidence_origin": "catalog"
                            if best.metadata.get("content_hash")
                            else "corpus",
                            "evidence_subject": " / ".join(terms),
                        },
                    )
                )
                existing.add(best.metadata["chunk_id"])
                trace["inserted"].append(best.metadata["chunk_id"])
                trace["contrast"] = best.metadata["chunk_id"]
                if _contrast(best, terms) == 3:
                    needed = []
        for term in needed:
            names = _names(term)
            # Recover evidence buried by parent expansion or by truncation.
            for i, doc in enumerate(docs):
                body = doc.page_content
                if not (_definition(body, names) or _role(doc, names) >= 2):
                    continue
                offsets = [body.lower().find(n) for n in names if n in body.lower()]
                if not offsets:
                    continue
                start = max(0, min(offsets) - 240)
                excerpt = body[start : start + 900]
                if not (_definition(excerpt, names) or _role(doc, names) >= 2):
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
                    not bool(
                        re.search(r"\([A-Za-z]{2,12}\) is (?:a |an |the )", d.page_content[:900])
                    ),
                    not _definition(d.page_content[:900], names),
                    not any(_normalize(d.page_content).startswith(name + " ") for name in names),
                    "definition" not in d.metadata.get("kinds", []),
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
                (score, d)
                for d in self.passages
                if d.metadata["chunk_id"] not in existing and (score := _role(d, names))
            ]
            sources = {d.metadata.get("source") for d in docs}
            local.sort(key=lambda pair: (-pair[0], pair[1].metadata["source"] not in sources))
            local_docs = [d for _, d in local]
            if (
                local
                and local[0][0] >= 3
                and matches
                and not _definition(matches[0].page_content[:900], names)
            ):
                matches = []
            for d in matches[:1] or local_docs:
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

        if len(terms) == 1 and chosen and k >= 4 and re.search(r"\([A-Z]{2,8}\)$", terms[0]):
            names = _names(terms[0])
            # A source already represented by an unrelated passage must
            # remain searchable. Deduplicate by passage, then diversify by use.
            seen_sources = {d.metadata.get("source") for d in chosen}
            usages = [
                d
                for d in self.passages
                if d.metadata["source"] not in seen_sources and _application(d, names)
            ]
            # Distinguish a parameter used in a formula from the same
            # parameter adjusted for a scenario. Keep distinct use cases.
            usages.sort(key=lambda d: (-_application(d, names), len(d.page_content)))
            applications = set()
            for best in usages:
                if len(chosen) >= k - 2:
                    break
                kind = (
                    "formula"
                    if re.search(r"\b(?:formula|equation|inputs)\b", best.page_content, re.I)
                    else "application"
                )
                if kind in applications or best.metadata["source"] in seen_sources:
                    continue
                applications.add(kind)
                seen_sources.add(best.metadata["source"])
                cid = best.metadata["chunk_id"]
                if cid in existing:
                    # Reuse the original candidate in the application slot so
                    # that generic tail eviction cannot discard it.
                    if docs and cid == docs[0].metadata["chunk_id"]:
                        continue
                    docs = [d for d in docs if d.metadata["chunk_id"] != cid]
                    trace.setdefault("promoted", []).append(cid)
                else:
                    trace["inserted"].append(cid)
                existing.add(cid)
                chosen.append(
                    Document(
                        page_content=best.page_content,
                        metadata={
                            **best.metadata,
                            "evidence_origin": "application",
                            "evidence_subject": terms[0],
                        },
                    )
                )

        if len(terms) == 1 and chosen and docs and k >= 4:
            related = _explanatory_neighbor(docs[0], chosen[0], terms[0], self.passages)
            if related and len(chosen) < k - 2 and related.metadata["chunk_id"] != docs[0].metadata["chunk_id"]:
                # A relevant explanation can already sit in the tail. Promote it
                # before source diversity deduplication evicts it.
                cid = related.metadata["chunk_id"]
                if cid in existing and any(d.metadata["chunk_id"] == cid for d in docs[1:]):
                    docs = [d for d in docs if d.metadata["chunk_id"] != cid]
                    trace.setdefault("promoted", []).append(cid)
                elif cid not in existing:
                    trace["inserted"].append(cid)
                else:
                    related = None
            else:
                related = None
            if related:
                chosen.append(
                    Document(
                        page_content=related.page_content,
                        metadata={
                            **related.metadata,
                            "evidence_origin": "expanded_concept",
                            "evidence_subject": terms[0],
                        },
                    )
                )
                existing.add(related.metadata["chunk_id"])

        if sibling and sibling.metadata["chunk_id"] not in existing and k >= 4:
            chosen.append(
                Document(
                    page_content=sibling.page_content,
                    metadata={**sibling.metadata, "evidence_origin": "glossary_continuation"},
                )
            )
            trace["inserted"].append(sibling.metadata["chunk_id"])

        # Pair an eligibility outcome with the criterion referenced by that outcome.
        if len(terms) == 1 and terms[0].casefold().endswith(" eligibility") and k >= 4:
            term = terms[0]
            rule = re.compile(
                r"\b" + re.escape(term) + r" t\s*est \([A-Z]{2,8}\)\. This test requires ", re.I
            )
            pool = [d for d in self.passages if rule.search(" ".join(d.page_content[:900].split()))]
            if len(pool) == 1 and pool[0].metadata["chunk_id"] not in existing:
                criterion = pool[0]
                chosen.append(
                    Document(
                        page_content=criterion.page_content,
                        metadata={
                            **criterion.metadata,
                            "evidence_origin": "criterion",
                            "evidence_subject": term,
                        },
                    )
                )
                trace["inserted"].append(criterion.metadata["chunk_id"])

        # Preserve rank 1. Evict redundant references before sole mentions or
        # unique source companions. Never let a bibliography displace evidence.
        rest = list(docs[1:])
        while rest and 1 + len(rest) + len(chosen) > k:

            def keep(i: int) -> tuple:
                candidate = rest[i]
                text = _normalize(candidate.page_content)
                mentions = sum(
                    any(re.search(r"(?<!\w)" + re.escape(n) + r"(?!\w)", text) for n in _names(t))
                    for t in terms
                )
                duplicate = any(
                    other.metadata.get("source") == candidate.metadata.get("source")
                    for other in [*docs[:1], *rest[:i]]
                )
                companion = bool(
                    set(candidate.metadata.get("indexing_sources") or [])
                    & {"glossary_exact", "compound_term", "overview_phrase"}
                )
                return (mentions, companion, not duplicate, -i)

            rest.pop(min(range(len(rest)), key=keep))
        merged = (docs[:1] + chosen + rest)[:k]
        merged = _focus_direct_rules(terms, merged)
        windows = evidence_windows(merged)
        trace["visible_ids"] = [d.metadata["chunk_id"] for d, _, _ in windows]
        trace["inserted"] = [cid for cid in trace["inserted"] if cid in trace["visible_ids"]]
        trace["missing_explicit_definition"] = [
            term
            for term in terms
            if not any(_definition(text, _names(term)) for _, _, text in windows)
        ]

        if provider:
            # Keep the complete snapshot for evaluation reproducibility. Online
            # authorization depends only on material included in this answer.
            # Later supplements may move a truncated passage into view.
            selected = {d.metadata["chunk_id"] for d in merged}
            trace["catalog_bindings"] = {
                d.metadata["chunk_id"]: snapshot([d])
                for d in catalog if d.metadata["chunk_id"] in selected
            }
        return merged, trace
