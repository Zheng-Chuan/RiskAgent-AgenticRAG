"""Date-scoped auxiliary tables from independently extracted prose and grid chunks."""

import pytest
from langchain_core.documents import Document

from riskagent_agenticrag.rag.companion import CompanionIndex

REQUEST = "What is the parcel delivery status for North as of September 2025?"
HEADING = "Table 14\nRegional shipments as of September 2025\n"
DATA = "Parcel delivery\n status    Returned\nNorth Ready 35\nWest Delayed 11"
GRID = """| | Parcel delivery status | | Returned |
|---|---|---|---|
| North | Ready | | 35 |
| West | Delayed | | 11 |"""


def document(key, text, **changes):
    metadata = {
        "source": "bulletin",
        "page": 9,
        "parent_id": "hub",
        "document_version": "v3",
        "snapshot_id": "autumn",
        "chunk_id": key,
        "chunk_index": 0,
    }
    return Document(page_content=text, metadata={**metadata, **changes})


def selected(question=REQUEST, *, title=HEADING, prose=DATA, grid=GRID, extra=(), **metadata):
    anchor = document("statement", "Inventory in 2023.\n" + title + prose)
    table = document("matrix", grid, chunk_type="table", **metadata)
    seed = [anchor, document("tail", "Notes.")]
    ranking = CompanionIndex([anchor, table, *extra]).include(question, seed, 2)
    assert ranking[0] is anchor
    return ranking[-1].metadata["chunk_id"]


def test_full_header_and_row_match_allow_a_caption_without_a_date_axis():
    assert selected() == "matrix"
    assert selected(title=HEADING.replace("14\n", "B: ")) == "matrix"
    assert selected(question="In Table 14, " + REQUEST) == "matrix"
    assert selected(question="In Table 13, " + REQUEST) == "tail"


@pytest.mark.parametrize(
    "field", ["source", "page", "parent_id", "document_version", "snapshot_id"]
)
def test_unrelated_page_or_edition(field):
    assert selected(**{field: "other"}) == "tail"


@pytest.mark.parametrize(
    "title",
    [
        HEADING.replace("2025", "2024"),
        HEADING.replace("September", "March"),
        HEADING.replace("2025", "2024 and 2025"),
        "Regional shipments as of September 2025\n",
        "Table 2\nSee note in September 2025\n",
        "Table 5\nInventory 2025\n",
        "Table 5\nAs of September 2025\nSource: calendar\n",
    ],
)
def test_detached_or_incompatible_title(title):
    assert selected(title=title) == "tail"


def test_reject_wrong_header_row_number_and_false_edition():
    assert selected(prose=DATA.replace("Returned", "Refunded")) == "tail"
    assert selected(prose=DATA.replace("Ready", "Delayed")) == "tail"
    assert selected(prose=DATA.replace("35", "350")) == "tail"
    assert selected(question=REQUEST + " Version 7") == "tail"
    assert selected(question=REQUEST + " Tier 35") == "tail"
    assert (
        selected(
            grid=GRID.replace("35", "2025"),
            prose=DATA.replace("35", "2025"),
            title=HEADING.replace("2025", "2024"),
        )
        == "tail"
    )


def test_unique_period_and_caption():
    conflict = document("conflict", HEADING.replace("2025", "2023") + DATA, chunk_index=1)
    assert selected(extra=[conflict]) == "tail"
    # Even a matching caption cannot override explicit dated columns.
    assert (
        selected(grid=GRID.replace("Returned", "FY2024"), prose=DATA.replace("Returned", "FY2024"))
        == "tail"
    )


def test_ambiguous_or_unavailable_anchor_must_not_supply_dates():
    table = document("matrix", GRID, chunk_type="table")
    anchor = document("statement", HEADING + DATA)
    tail = document("tail", "Notes.")
    seed = [anchor, tail]
    assert CompanionIndex([table]).include(REQUEST, seed, 2) == seed
    assert CompanionIndex([anchor, anchor, table]).include(REQUEST, seed, 2) == seed
    stale = document("statement", HEADING.replace("2025", "2024") + DATA)
    assert CompanionIndex([stale, table]).include(REQUEST, seed, 2) == seed
    anchor.metadata["expanded_text"] = "Another section from this chapter."
    assert CompanionIndex([anchor, table]).include(REQUEST, seed, 2) == seed


def test_reporting_period_must_prove_finer_precision():
    assert selected(question=REQUEST.replace("September", "September 15,")) == "tail"
    assert selected(question=REQUEST.replace("September 2025", "2025-09-09")) == "tail"
    assert selected(question=REQUEST.replace("September", "end-September")) == "tail"
    assert (
        selected(
            question=REQUEST.replace("September", "end-September"),
            title=HEADING.replace("September", "end -September"),
        )
        == "matrix"
    )
