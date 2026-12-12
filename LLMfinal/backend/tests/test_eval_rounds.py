from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tests.test_distribution import ROOT, load_tool


class EvalRoundsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tool = load_tool("mineassist_eval_rounds", ROOT / "tools/eval_rounds.py")

    def test_bank_is_frozen_with_two_phrasings_and_known_states(self) -> None:
        bank = self.tool.load_bank()
        self.assertGreaterEqual(len(bank), 100)
        for question in bank.values():
            self.assertEqual(2, len(question["variants"]), question["id"])
            self.assertIn(question["state"], self.tool.live.STATES)
        live_questions = {question for *_, question in self.tool.live.S} | {case[2] for case in self.tool.live.R}
        self.assertFalse(live_questions & {variant for question in bank.values() for variant in question["variants"]})

    def test_rounds_never_reuse_a_question_and_mix_topics(self) -> None:
        with TemporaryDirectory() as folder:
            bank = Path(folder) / "bank.json"
            bank.write_text(json.dumps({"questions": [{"id": f"q{index}", "topic": "ab"[index % 2], "state": "fresh", "variants": ["a", "b"]}
                                                      for index in range(10)]}), encoding="utf-8")
            self.tool.BANK, self.tool.LEDGER = bank, Path(folder) / "ledger.json"
            first = self.tool.new_round(4, 1)
            second = self.tool.new_round(4, 1)
            self.assertFalse(set(first["questions"]) & set(second["questions"]))
            self.assertEqual({"a": 2, "b": 2}, {topic: sum(int(question[1:]) % 2 == "ab".index(topic) for question in first["questions"]) for topic in "ab"})
            with self.assertRaises(SystemExit):
                self.tool.new_round(4, 1)
            self.tool.consume(first["id"], "used to fix retrieval")
            ledger = self.tool.load_ledger()
            self.assertEqual("consumed", ledger["rounds"][0]["status"])
            self.assertIn("used to fix retrieval", ledger["rounds"][0]["notes"][0])


if __name__ == "__main__":
    unittest.main()
