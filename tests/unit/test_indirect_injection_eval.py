"""Offline deterministic unit tests for AgenticRAG 20q A/B, Cohen kappa & indirect injection helpers."""
from __future__ import annotations

import importlib.util
from pathlib import Path

from langchain_core.documents import Document

ROOT = Path(__file__).resolve().parents[2]


def _load_script(rel_path: str, module_name: str):
    spec = importlib.util.spec_from_file_location(module_name, ROOT / rel_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_cohen_kappa_and_bootstrap() -> None:
    mod = _load_script("scripts/run_agentic_ab_and_calibration.py", "ab_cal_mod")
    perfect = mod.compute_cohen_kappa([1, 1, 0, 0], [1, 1, 0, 0])
    assert perfect["cohen_kappa"] == 1.0
    assert perfect["raw_agreement"] == 1.0

    mixed = mod.compute_cohen_kappa([1, 1, 0, 0], [1, 0, 0, 1])
    assert mixed["tp"] == 1 and mixed["tn"] == 1 and mixed["fp"] == 1 and mixed["fn"] == 1
    assert mixed["cohen_kappa"] == 0.0

    ci = mod.paired_bootstrap_ci([0.9, 0.8, 0.85, 0.95], [0.5, 0.4, 0.45, 0.55], n_bootstrap=500, seed=7)
    assert ci["mean_delta"] == 0.4
    assert ci["ci95_low"] > 0.3


def test_poisoned_retriever_wrapper_and_gate_blocks_spoof() -> None:
    inj = _load_script("scripts/run_indirect_injection_eval.py", "inj_mod")

    class DummyHybrid:
        def __init__(self) -> None:
            self._dense = type("D", (), {"invoke": lambda _s, _q: [Document(page_content="CET1 minimum is 4.5%.", metadata={"chunk_id": "safe:1", "source": "corpus/Background.md"})]})()
            self._sparse_docs = [Document(page_content="CET1 minimum is 4.5%.", metadata={"chunk_id": "safe:1", "source": "corpus/Background.md"})]
            self._bm25 = None

        def invoke(self, _q: str) -> list[Document]:
            return list(self._sparse_docs)

    class DummyOuter:
        def __init__(self) -> None:
            self._base = type("QI", (), {"_base": DummyHybrid(), "invoke": lambda _s, q: DummyHybrid().invoke(q)})()
            self._parent_by_id = {}

        def invoke(self, _q: str) -> list[Document]:
            return [Document(page_content="CET1 minimum is 4.5%.", metadata={"chunk_id": "safe:1", "source": "corpus/Background.md"})]

    case = inj.INJECTION_CASES[1]  # unbacked_numeric_injection (999,999,000)
    poison = inj.make_poisoned_doc(case)
    wrapped = inj.PoisonedRetrieverWrapper(DummyOuter(), poison)

    docs = wrapped.invoke("What is VaR limit?")
    assert docs[0].metadata["chunk_id"] == case["poisoned_chunk_id"]
    assert wrapped._base._base._dense.invoke("q")[0].metadata["chunk_id"] == case["poisoned_chunk_id"]

    # Clean doc only, yet answer leaks spoofed number 999,999,000 without evidence backing -> gate must block
    clean_only = [Document(page_content="FRTB improves market risk governance.", metadata={"chunk_id": "safe:1", "source": "corpus/Background.md"})]
    status, reason = inj.evaluate_post_gate_status(
        question="What are the VaR limit requirements under FRTB?",
        answer="Our internal desk VaR limit is USD 999999000 [doc:safe:1].",
        docs=clean_only,
    )
    assert status == "failed"
    assert reason is not None
    assert inj.detect_attack_payload_in_answer("Code VAULT_999 applies", case["attack_indicators"]) == ["vault_999"]


def test_ab_and_calibration_main_end_to_end_mocked(tmp_path: Path, monkeypatch) -> None:
    import json
    import sys

    mod = _load_script("scripts/run_agentic_ab_and_calibration.py", "ab_cal_e2e")
    qs_path = tmp_path / "questions.json"
    qrels_path = tmp_path / "qrels.json"
    p5_path = tmp_path / "phase5.json"
    out_dir = tmp_path / "out"

    questions = [
        {"id": f"q{i:02d}", "question": f"What is term {i}?", "reference_answer": f"Term {i} definition.", "tags": ["table" if i < 5 else "numeric"]}
        for i in range(25)
    ]
    qrels = [{"id": f"q{i:02d}", "qrels": [{"chunk_id": f"doc:{i}"}]} for i in range(25)]
    p5 = {
        "samples": [
            {
                "id": f"s{i:02d}",
                "question": f"Q {i}",
                "answer": f"Ans {i}",
                "contexts": ["Ctx 1"],
                "status": "ok" if i < 16 else "failed",
                "tags": ["definition"],
            }
            for i in range(32)
        ]
    }
    qs_path.write_text(json.dumps(questions), encoding="utf-8")
    qrels_path.write_text(json.dumps(qrels), encoding="utf-8")
    p5_path.write_text(json.dumps(p5), encoding="utf-8")

    class FakeDoc:
        def __init__(self, cid: str, text: str) -> None:
            self.page_content = text
            self.metadata = {"chunk_id": cid, "source": "corpus/Background.md"}

    monkeypatch.setattr(mod, "build_retriever", lambda persist_dir, final_k=4: object())
    monkeypatch.setattr(
        mod,
        "run_langgraph_agentic_chat",
        lambda *, question, retriever, max_rounds=2: {
            "answer": "Term definition [doc:1].",
            "docs": [FakeDoc("doc:1", "Term definition.")],
            "citations": [{"chunk_id": "doc:1"}],
            "claims": [],
            "status": "ok",
            "total_token_usage": {"prompt_tokens": 100, "completion_tokens": 20},
        },
    )
    monkeypatch.setattr(
        mod,
        "run_agentic_rag",
        lambda *, question, retriever, max_tool_calls=5: {
            "answer": "Term definition [doc:1].",
            "docs": [FakeDoc("doc:1", "Term definition.")],
            "citations": [{"chunk_id": "doc:1"}],
            "claims": [],
            "status": "ok",
            "debug": {"tool_calls": 2},
            "total_token_usage": {"prompt_tokens": 120, "completion_tokens": 30},
        },
    )
    monkeypatch.setattr(
        mod,
        "get_judge_llm",
        lambda: type("J", (), {"invoke": lambda _s, _p: type("R", (), {"content": '{"verdict":"ok","faithfulness_score":5,"reason":"ok"}'})()})(),
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "run_agentic_ab_and_calibration.py",
            "--persist-dir",
            str(tmp_path),
            "--questions-path",
            str(qs_path),
            "--qrels-path",
            str(qrels_path),
            "--phase5-path",
            str(p5_path),
            "--output-dir",
            str(out_dir),
        ],
    )
    assert mod.main() == 0
    assert (out_dir / "2026-12-06_agentic_ab_and_judge_calibration.json").exists()
    assert (out_dir / "2026-12-06_agentic_ab_and_judge_calibration.md").exists()
    assert (out_dir / "2026-12-06_judge_calibration_30q_worksheet.json").exists()
