"""Focused checks of leakage/provenance and rejection of fabricated evidence."""
import json
from pathlib import Path
import unittest
from validate_dataset import score, validate
from build_dataset import build


class TrainingDataContractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory = Path(__file__).resolve().parents[2] / "training/pilot-v1"
        cls.row = json.loads((cls.directory / "test.jsonl").read_text(encoding="utf-8").splitlines()[0])

    def test_frozen_splits_are_disjoint_and_source_linked(self):
        self.assertEqual(96, validate(self.directory)["splits"]["train"]["count"])

    def test_regeneration_cannot_overwrite_a_frozen_experiment(self):
        before = (self.directory / "manifest.json").read_bytes()
        with self.assertRaises(FileExistsError):
            build(self.directory)
        self.assertEqual(before, (self.directory / "manifest.json").read_bytes())

    def test_correct_sounding_text_cannot_pass_with_fabricated_evidence(self):
        plan = json.loads(self.row["messages"][-1]["content"])
        plan["sentences"][0]["evidence"] = "실제로 관측하지 않은 몬스터가 당신 옆에 있습니다."
        checks = score(json.dumps(plan, ensure_ascii=False), self.row)
        self.assertTrue(checks["json"])
        self.assertFalse(checks["quotes"])
        self.assertFalse(checks["all"])

    def test_missing_and_non_string_fields_are_rejected(self):
        for raw in ("not json", "{}", '{"sentences":[]}', '{"sentences":[{"text":42,"source":"observation","evidence":"아무 내용도 없음"}]}'):
            self.assertFalse(score(raw, self.row).get("all", False))


if __name__ == "__main__":
    unittest.main()
