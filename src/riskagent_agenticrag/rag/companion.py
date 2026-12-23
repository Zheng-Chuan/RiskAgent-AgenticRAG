"""Recover original-subject evidence after query rewriting and parent expansion."""

from __future__ import annotations

import re
from pathlib import Path
from collections import defaultdict

from langchain_core.documents import Document

from riskagent_agenticrag.rag.passage_scope import same_scope, source_position
from riskagent_agenticrag.rag.table_caption import dated_caption
from riskagent_agenticrag.rag.utils import doc_key


def _terms(text: str) -> set[str]:
    return {
        term.rstrip("s")
        for term in re.findall(r"[a-z]{3,}|\d+(?:\.\d+)?", text.lower())
        if term not in {"the", "and", "are", "for", "with", "what", "how", "from", "under"}
    }


def _axis_positions(cells: list[list[str]], name: str, value: str) -> list[tuple[str, int]]:
    """Locate an axis label, never a body value. Only an explicit axis may lend its unit."""
    corner = cells[0][0].casefold()
    found = []
    for dimension, labels in (
        ("column", cells[0][1:]), ("row", [row[0] for row in cells[1:]])
    ):
        if name in {"row", "column"} and name != dimension:
            continue
        for pos, label in enumerate(labels, 1):
            match = re.fullmatch(r"(?:(row|bucket|tier|column|fy)\s*)?(\d+)", label.casefold())
            if not match or match[2] != value:
                continue
            unit = match[1]
            if unit is None:
                if name in {"tier", "bucket"} and (
                    dimension != "row" or corner not in {name, name + "s"}
                ):
                    continue
                if name == "fy" and corner in {"tier", "bucket", "tiers", "buckets"} and dimension == "row":
                    continue
            elif unit != name:
                continue
            found.append((dimension, pos))
    return found


def _matches_table_request(
    question: str, table: Document, anchor: Document | None = None, passages=()
) -> bool:
    """Reject lookalike companion tables with the wrong edition or requested axis.

    Missing explicit axes are not inferred from a matching numeric cell. This
    guards optional additions only. It does not label an answer as supported.
    """
    requested = set(re.findall(r"\b(?:v|version\s+)(\d+(?:\.\d+)*)\b", question, re.I))
    if requested:
        edition = str(table.metadata.get("document_version") or "").casefold().removeprefix("v")
        if requested != {edition}:
            return False
    years = re.findall(r"\b(?:fy\s*)?((?:19|20)\d{2})\b", question, re.I)
    required = [("fy", year) for year in years]
    required.extend(re.findall(r"\b(row|bucket|tier|column)\s+(\d+)\b", question.lower()))
    if not required:
        return True
    cells = [
        [cell.strip() for cell in row.strip().removeprefix("|").removesuffix("|").split("|")]
        for row in table.page_content.splitlines() if "|" in row
    ]
    if not cells:
        return False
    axes = [*cells[0], *(row[0] for row in cells[1:])]
    matched = {}
    missing = set()
    for field in set(required):
        locations = _axis_positions(cells, *field)
        if len(locations) > 1:
            return False
        if locations:
            matched[field] = locations[0]
        else:
            missing.add(field)
    # A year and a category must describe independent dimensions. Any
    # explicitly selected row and column need a real, populated intersection.
    by_axis = {"row": [], "column": []}
    for (name, _), (dimension, pos) in matched.items():
        by_axis[dimension].append((name, pos))
    for entries in by_axis.values():
        names = {name for name, _ in entries}
        if "fy" in names and len(names) > 1:
            return False
    for _, row_id in by_axis["row"]:
        line = cells[row_id]
        for _, col in by_axis["column"]:
            if col >= len(line) or line[col].casefold() in {"", "-", "—", "n/a", "na"}:
                return False
    if not missing:
        return True
    # An explicit date axis takes precedence over a prose description.
    if len(missing) != 1 or any(re.search(r"(?<!\d)(?:19|20)\d{2}(?!\d)", cell) for cell in axes):
        return False
    kind, _ = missing.pop()
    return kind == "fy" and dated_caption(question, table, cells, anchor, passages)


class CompanionIndex:
    """Keep leading ranked evidence, reserve at most one slot for a source-linked companion."""

    def __init__(self, docs: list[Document], *, persist_dir: Path | None = None):
        self.persist_dir = persist_dir
        self.tables = defaultdict(list)
        self.overviews = []
        self.passages = []
        for doc in docs:
            meta = doc.metadata
            if not meta.get("source") or not meta.get("chunk_id"):
                continue
            if meta.get("chunk_type") != "table":
                body = " ".join(doc.page_content.split())
                self.passages.append(
                    (
                        doc,
                        body.lower(),
                        any(
                            key == "".join(word[0] for word in label.split())
                            for key, label in re.findall(
                                r"\b([A-Z]{3})\s*,\s*([A-Z]\w+\s+[A-Z]\w+\s+[A-Z]\w+)", body
                            )
                        ),
                    )
                )
            if meta.get("chunk_type") == "table" and meta.get("page") is not None:
                self.tables[(meta["source"], meta["page"])].append((doc, _terms(doc.page_content)))
            elif doc.page_content.lstrip().startswith("#") and len(doc.page_content) <= 900:
                body = re.sub(r"(?im)^source:.*$", "", doc.page_content)
                self.overviews.append((doc, " ".join(body.lower().split())))

    def _select(self, question: str, docs: list[Document]) -> tuple[Document, str] | None:
        terms = _terms(question)
        if re.search(
            r"\d|\b(?:amount|percentage|status|weight|correlations?|table|bucket)\b", question, re.I
        ):
            scores = []
            for rank, anchor in enumerate(docs[:3]):
                meta = anchor.metadata
                key = meta.get("source"), meta.get("page")
                for table, words in self.tables.get(key, []):
                    if not same_scope(anchor, table, page=True) or not _matches_table_request(
                        question, table, anchor, (doc for doc, _, _ in self.passages)
                    ):
                        continue
                    matched = terms & words
                    if len(matched) < 2 or not matched & _terms(anchor.page_content):
                        continue
                    if ("vega" in terms or "delta" in terms) and not (
                        terms & {"vega", "delta"}
                    ) <= words:
                        continue
                    scores.append((len(matched) / (rank + 1), -rank, table))
            if scores:
                # Resolve a tie only when the same authorized table was
                # reached through multiple anchors. Corpus order is not evidence.
                best = max(score[:2] for score in scores)
                winners = [table for score, rank, table in scores if (score, rank) == best]
                if len(winners) == 1:
                    return winners[0], "same_page_table"
                return None

        match = re.fullmatch(
            r"(?:what (?:is|are)|define)\s+(?:the )?([\w -]+)[?.]?", question.strip(), re.I
        )
        if not match:
            return None
        term = match[1].lower()
        if term.startswith("difference between "):
            term = term.removeprefix("difference between ").replace(" and ", " vs ")
        term = term.split(" in ")[0].strip()
        if len(term) < 3 or len(term.split()) > 7:
            return None
        candidates = [
            doc for doc, body in self.overviews if re.search(rf"\b{re.escape(term)}\b", body)
        ]
        if len(candidates) == 1:
            return candidates[0], "overview_phrase"
        return None

    def _phrase(self, question: str, docs: list[Document]) -> tuple[Document, str] | None:
        """Recover missing sources for compound terms without promoting acronym-only hits."""
        match = re.fullmatch(
            r"(?:what (?:is|are)|define)\s+(?:the )?(role of )?([a-z -]+?)"
            r"(?:\s+in\s+[a-z-]+)?(?:\s+\([a-z]+\))?[?.]?",
            question.strip(),
            re.I,
        )
        if not match:
            return None
        term = match[2].strip().lower()
        if len(term.split()) not in range(2, 6):
            return None
        phrase = re.compile(r"\b" + re.escape(term.removesuffix("s")) + r"s?(?![a-z])")
        sources = {doc.metadata.get("source") for doc in docs}
        short = re.search(r"\(([A-Z]{2,8})\)", question)
        choices = []
        for doc, text, glossary in self.passages:
            hits = len(phrase.findall(text[:900]))
            if not hits or any(doc_key(doc) == doc_key(d) for d in docs):
                continue
            # Prefer explicit glossary entries or repeated explanations. For a
            # spelled-out acronym allow one additional independent source.
            novel = doc.metadata["source"] not in sources
            if not (glossary or hits > 1 or (novel and "(" in question)):
                continue
            if not match[1] and not novel:
                continue
            qualified = bool(
                short and re.search(r"\([a-z]?" + re.escape(short[1].lower()) + r"\)", text[:900])
            )
            choices.append(((qualified, glossary, hits, novel, -len(text)), doc))
        if not choices:
            return None
        return max(choices, key=lambda pair: pair[0])[1], "compound_term"

    def _weight_rule(self, question: str, docs: list[Document]) -> tuple[Document, str] | None:
        from riskagent_agenticrag.tenor_matrix import _vega_weights

        q = question.lower()
        if "reference credit spread vega" not in q or "weight" not in q or "delta" in q:
            return None
        for anchor in docs:
            meta = anchor.metadata
            if "reference credit spread vega" not in " ".join(anchor.page_content.lower().split()):
                continue
            if not all(meta.get(k) for k in ("source", "parent_id", "chunk_id")) or meta.get("page") is None:
                continue
            # Old dense indexes lack ordinals. A matching title alone cannot
            # identify a sibling. Verify both identity and text against sparse.
            group = [doc for doc, _, _ in self.passages if same_scope(anchor, doc, page=True)]
            pos = source_position(anchor, group)
            if pos is None:
                continue
            siblings = [
                doc for doc in group
                if type(doc.metadata.get("chunk_index")) is int and doc.metadata["chunk_index"] == pos + 1
            ]
            if len(siblings) == 1 and len(_vega_weights([anchor.page_content, siblings[0].page_content])) == 1:
                return siblings[0], "adjacent_weight_rule"
        return None

    def _metric_boundary(self,question:str,docs:list[Document],k:int) -> list[Document] | None:
        """Keep the preceding table and its title together to distinguish adjacent metrics."""
        requested=re.search(r"\bbucket (\d+)\b",question,re.I)
        if not requested or k<4 or not re.search(r"\bweight\b",question,re.I):
            return None
        continuation=self._weight_rule(question,docs[:k])
        if not continuation:
            return None
        continuation,_=continuation
        if k >= 5:
            from riskagent_agenticrag.rag.bucket_scope import scoped_weight_docs

            chain = scoped_weight_docs(
                requested[1], continuation, [d for d, _, _ in self.passages], self.persist_dir
            )
            if chain:
                used = {doc_key(d) for d in chain}
                return (chain + [d for d in docs if doc_key(d) not in used])[:k]
        meta=continuation.metadata
        page=meta.get("page")
        source=meta["source"]
        if type(page) is not int or not meta.get("parent_id"):
            return None
        def same(d):
            return all(meta.get(key)==d.metadata.get(key) for key in ("source","document_version","snapshot_id"))
        lead=[d for d in docs[:k] if same(d) and d.metadata.get("parent_id")==meta["parent_id"]
              and re.search(r"(?im)^\s*\d+\.\d+\s+reference credit spread vega risk",d.page_content)]
        if len(lead)!=1:
            return None
        metric=lead[0]
        section=re.search(r"(?im)^\s*\d+\.\d+\s+reference credit spread vega risk",metric.page_content)
        before=metric.page_content[:section.start()]
        if not re.search(r"\bbucket\b",before,re.I) or not re.search(r"(?<![.\d])"+requested[1]+r"(?![.%\d])",before):
            return None
        titles=[d for d,body,_ in self.passages if same(d) and d.metadata.get("page")==page-1
                and re.search(r"risk weights for reference credit spread delta risk table \d+$",body)]
        tables=[d for d,_ in self.tables.get((source,page),[]) if same(d)
                and d.metadata.get("parent_id")==meta["parent_id"]
                and re.search(r"\|\s*"+requested[1]+r"\s*\|",d.page_content)]
        if len(titles)!=1 or len(tables)!=1:
            return None
        table=tables[0]
        # Confirm the column is from this page, not another table with the same ordinal.
        header_numbers=re.findall(r"\b\d+\b",table.page_content.splitlines()[0])
        if len(header_numbers)<2 or " ".join(header_numbers) not in " ".join(before.split()):
            return None
        title=titles[0]
        context = [metric,continuation]
        for role,doc in (("contrast_title",title),("contrast_table",table)):
            context.append(Document(page_content=doc.page_content,metadata={
                **doc.metadata,"evidence_kind":role,"contrast_bucket":requested[1],
                "expanded_text":doc.page_content}))

        keys={doc_key(d) for d in context}
        return (context+[d for d in docs if doc_key(d) not in keys])[:k]

    def _row_conditions(self,question:str,docs:list[Document],k:int) -> list[Document] | None:
        """Locate table-specific applicability rules on the same page as named rows."""
        if k<3 or not re.search(r"\bbucket",question,re.I):
            return None
        for labelled in docs[:k]:
            meta=labelled.metadata
            m=re.search(r"Table (\d+)\s+Row Bucket",labelled.page_content)
            if not m or not meta.get("parent_id") or meta.get("page") is None:
                continue
            keys=("source","parent_id","page","document_version","snapshot_id")
            def linked(d):
                return all(d.metadata.get(key)==meta.get(key) for key in keys)
            tables=[d for d in docs[:k] if linked(d) and "≤t<" in d.page_content and "|" in d.page_content]
            conditions=[d for d,_,_ in self.passages if linked(d)
                        and re.search(r"as set out in Table "+m[1]+r"\b",d.page_content)
                        and "buckets in row" in d.page_content]
            if len(conditions)!=1 or len(tables)!=1:
                continue
            group=[]
            for item,kind in ((tables[0],"interval_table"),(labelled,"labelled_rows"),(conditions[0],"row_conditions")):
                excerpt = item.page_content
                if kind == "row_conditions":
                    # Keep every complete applicability clause, excluding the trailing
                    # partial clause for the next row on the page.
                    lead = re.search(r"(?i)Under this approach,.*?as set out in Table \d+", excerpt, re.S)
                    ends = list(re.finditer(r"below must be used\.", excerpt))
                    if lead and ends and lead.start() < ends[-1].end():
                        excerpt = excerpt[lead.start():ends[-1].end()]
                if kind == "labelled_rows":
                    # The previous paragraph may mention unrelated rows.
                    start = excerpt.rfind("\n", 0, m.start())
                    excerpt = excerpt[start+1:].split("Footnotes", 1)[0].strip()
                group.append(Document(page_content=item.page_content,metadata={
                    **item.metadata,"evidence_kind":kind,"expanded_text":excerpt}))
            used={doc_key(d) for d in group}
            return (group+[d for d in docs if doc_key(d) not in used])[:k]
        return None

    def include(self, question: str, docs: list[Document], k: int) -> list[Document]:
        if k < 2 or not docs:
            return docs
        boundary = self._row_conditions(question,docs,k) or self._metric_boundary(question, docs, k)
        if boundary:
            return boundary
        # The replaceable slot must not change its own eligibility on a replay.
        # This also survives projections dropping indexing_sources on a full top-k.
        anchors = docs[: k - 1]
        choice = (
            self._weight_rule(question, anchors)
            or self._select(question, anchors)
            or self._phrase(question, anchors)
        )
        if not choice:
            return docs
        target, reason = choice
        if any(doc_key(d) == doc_key(target) for d in docs[:k]):
            return docs
        metadata = {**target.metadata, "indexing_sources": [reason]}
        return docs[: k - 1] + [Document(page_content=target.page_content, metadata=metadata)]


def focus_metric(question: str, docs: list[Document]) -> list[Document]:
    """Bound the visible start at the matching regulation heading, retaining the original chunks."""
    if not re.search(r"\breference credit spread vega\b", question, re.I) or re.search(r"\bdelta\b", question, re.I):
        return docs
    focused = []
    for doc in docs:
        text=doc.page_content
        heading=re.search(r"(?im)^\s*\d+\.\d+\s+Reference credit spread vega risk factors?\b",text)
        if heading and "bucket" in text[:heading.start()].lower():
            doc=Document(page_content=text,metadata={**doc.metadata,"expanded_text":text[heading.start():],
                          "excerpt_start":heading.start(),"evidence_origin":"metric_section"})
        focused.append(doc)
    return focused
