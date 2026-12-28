"""Export the frozen development inventory. No retrieval, scoring or answer material."""

import argparse
import hashlib
import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "tests" / "data"
DIGESTS = {
    "questions.json": "ae16f738d081d3deded9a788dcb076962742d1e70975095973b3c256da2af0c1",
    "qrels.json": "397154a3aef6302260a9f7bcc4f3113083c522f52ee9796d1a366352244c4242",
}

# Curated topic groups include synonyms with different primary chunks, e.g. q05/q08.
FAMILIES = {
    "market-capital": (1, 6, 7, 11, 12, 13, 14, 15, 16, 17, 27, 28, 29, 30, 42),
    "option-sensitivities": (2, 3, 4, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40),
    "counterparty-default": (5, 8, 9, 23, 24, 25, 26, 43, 44, 45),
    "xva-collateral": (10, 18, 19, 20, 21, 22, 46, 47, 48),
    "risk-factor": (41,),
    "tail-risk": (49, 50),
    "maturity-weight": (51, 57),
    "rate-correlation": (52, 54),
    "otc-notional": (53,),
    "otc-implementation": (55,),
    "credit-spread-weight": (56,),
    "liquidity-horizon": (58,),
}
ADD_TAG = {"q02": "definition", "q51": "compare", "q58": "numeric"}


def _read(name):
    content = (DATA / name).read_bytes()
    if hashlib.sha256(content).hexdigest() != DIGESTS[name]:
        raise ValueError(f"Historical input changed: {name}")  # noqa: TRY003
    return {row["id"]: row for row in json.loads(content)}


def inventory(*, audit=False):
    questions = _read("questions.json")
    judgments = _read("qrels.json")
    families = {f"q{i:02d}": group for group, ids in FAMILIES.items() for i in ids}
    if not (questions.keys() == judgments.keys() == families.keys()) or sum(
        map(len, FAMILIES.values())
    ) != len(questions):
        raise ValueError("Each development case needs exactly one family")  # noqa: TRY003

    owners = {}
    rows = []
    for qid, question in questions.items():
        links = judgments[qid]["qrels"]
        (primary,) = (link["chunk_id"] for link in links if link["relevance"] == 2)
        family = families[qid]
        if owners.setdefault(primary, family) != family:
            raise ValueError("Primary evidence split across families")  # noqa: TRY003
        row = {
            "case_id": f"agentic:{qid}",
            "family_id": f"agentic:{family}",
            "prompt_sha256": hashlib.sha256(question["question"].encode()).hexdigest(),
        }
        if audit:
            row["original_tags"] = question["tags"]
            row["reviewed_tags"] = question["tags"] + ([ADD_TAG[qid]] if qid in ADD_TAG else [])
            row["reused_qrel_ids"] = len(links) - len({link["qrel_id"] for link in links})
        rows.append(row)
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit", action="store_true", help="Include diagnostic tags and ID reuse")
    for item in inventory(audit=parser.parse_args().audit):
        print(json.dumps(item))
