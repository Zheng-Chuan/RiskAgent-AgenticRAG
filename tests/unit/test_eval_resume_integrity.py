import json
import tempfile
import unittest
from pathlib import Path

from riskagent_agenticrag.evaluation.dataset import load_dataset
from riskagent_agenticrag.evaluation.resume import restore, run_key


class ResumeIntegrity(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "run.jsonl"
        data = Path(__file__).resolve().parents[1] / "data"
        self.items = load_dataset(data / "questions.json")
        self.key = run_key(self.items, "dev", 5)
        self.rows = [dict(id=i.item_id, question=i.question, answer="fixture",
                          gate_passed=False, checkpoint_key=self.key) for i in self.items]
        self.raw = json.dumps(self.rows[0]).encode()

    def test_all_splits(self):
        data = Path(__file__).resolve().parents[1] / "data"
        for split, suffix in (("dev", ""), ("heldout", "_heldout")):
            items = load_dataset(data / f"questions{suffix}.json")
            key = run_key(items, split, 5)
            rows = [dict(id=i.item_id, question=i.question, answer="fixture",
                         gate_passed=False, checkpoint_key=key) for i in items]
            for count in range(len(items) + 1):
                self.path.write_bytes(b"".join(json.dumps(r).encode()+b"\n" for r in reversed(rows[:count])))
                self.assertEqual(restore(self.path, items, key), rows[:count])

    def test_truncated_utf8(self):
        raw = self.raw + b'\n{"answer":"\xe4'
        self.path.write_bytes(raw)
        self.assertEqual(restore(self.path, self.items, self.key), self.rows[:1])
        self.assertEqual(next(self.path.parent.glob("*.bak")).read_bytes(), raw)
        self.assertEqual(self.path.read_bytes(), self.raw+b"\n")

    def test_intact_without_newline(self):
        self.path.write_bytes(self.raw)
        restore(self.path, self.items, self.key)
        self.assertEqual(self.path.read_bytes(), self.raw+b"\n")

    def test_reject_mismatch_without_edit(self):
        for field, value in (("question", "changed"), ("id", "foreign"),
                             ("checkpoint_key", "other"), ("answer", "conflicting")):
            raw = self.raw+b"\n"+json.dumps({**self.rows[0], field: value}).encode()
            self.path.write_bytes(raw)
            with self.assertRaises(ValueError):
                restore(self.path, self.items, self.key)
            self.assertEqual(self.path.read_bytes(), raw)

    def test_middle_corruption(self):
        self.path.write_bytes(b'{\n'+self.raw)
        with self.assertRaises(ValueError):
            restore(self.path, self.items, self.key)

    def test_legacy_duplicate(self):
        row = self.rows[0].copy()
        del row["checkpoint_key"]
        self.path.write_text((json.dumps(row)+"\n")*2)
        with self.assertLogs(level="WARNING"):
            self.assertEqual(restore(self.path, self.items, self.key), [row])

    def test_invalid_tail_is_not_always_a_torn_write(self):
        for suffix in (b"not-json", b"{broken}\n", json.dumps(
                {**self.rows[1], "answer": None}).encode()):
            raw = self.raw + b"\n" + suffix
            self.path.write_bytes(raw)
            with self.assertRaises(ValueError):
                restore(self.path, self.items, self.key)
            self.assertEqual(self.path.read_bytes(), raw)

    def test_generator_change_prevents_mixed_answers(self):
        from unittest.mock import patch

        self.path.write_bytes(self.raw)
        with patch.object(Path, "read_bytes", return_value=b"changed generator"):
            changed_key = run_key(self.items, "dev", 5)
        with self.assertRaisesRegex(ValueError, "configuration changed"):
            restore(self.path, self.items, changed_key)
        self.assertEqual(self.path.read_bytes(), self.raw)
