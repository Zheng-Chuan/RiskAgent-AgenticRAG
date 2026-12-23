"""Table matching must bind to a populated cell, independent of subject matter."""

import pytest
from langchain_core.documents import Document

from riskagent_agenticrag.rag.companion import _matches_table_request


@pytest.mark.parametrize(
    "table",
    [
        "| Service | FY2025 |\n| Tier 7 | 12 |",
        "Period | Tier 7\nFY 2025 | 130",
        "Tier | 2025\n7 | 0",
        "|| 2024 | 2025 |\n| Tier 7 || 99 |",
    ],
)
def test_a_unique_populated_intersection(table):
    assert _matches_table_request("Logistics fees for tier 7 in 2025?", Document(page_content=table))


@pytest.mark.parametrize(
    "table",
    [
        "Tier | 2025\nBucket 7 | 19",
        "Service | FY2025\n7 | 19",
        "Service | 2025 | Tier 7\nFast | 6 | 33",
        "Tier | 7 | 2025\n5 | 1 | 23",
        "Tier | 2025 | 2025\n7 | 91 | 92",
        "Tier | 2025\n7 | 77\n7 | 32",
        "Tier | 2024 | 2025\n7 | 28",
        "Tier | 2025\n7 | —",
        "Tier | 2025\n7 | ",
        "Tier | FY2024\n7 | 2025",
        "Service | 2025\nTier 71 | 22",
        "|| 2024 | 2025 |\n| Tier 7 | 11 ||",
    ],
)
def test_rejects_misaligned_or_missing_evidence(table):
    assert not _matches_table_request("Rate for tier 7 in 2025?", Document(page_content=table))


def test_explicit_column_cannot_be_proved_with_a_row():
    table = Document(page_content="Row | FY2025\n7 | 57")
    assert _matches_table_request("Row 7 in 2025", table)
    assert not _matches_table_request("Column 7 in 2025", table)


def test_fiscal_prefix_and_two_numeric_coordinates():
    table = Document(page_content="Service | FY2024\nTier 7 | 80")
    assert _matches_table_request("Tier 7 fees for FY2024", table)
    assert not _matches_table_request("Tier 7 fees for FY2025", table)
    grid = Document(page_content="Row | 2 | 3\n7 | 0 | N/A")
    assert _matches_table_request("Row 7 column 2", grid)
    assert not _matches_table_request("Row 7 column 3", grid)
