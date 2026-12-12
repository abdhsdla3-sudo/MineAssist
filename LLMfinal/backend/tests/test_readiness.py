from __future__ import annotations

import json
import unittest
from copy import deepcopy

from mineassist_backend.llm import DisabledProvider
from mineassist_backend.parser import RequestValidationError, parse_request
from mineassist_backend.rag import KnowledgeRetriever, load_documents
from mineassist_backend.response import build_prompt, generate_response
from tests.fixtures import engineering_request


class ReadinessTest(unittest.TestCase):
    def setUp(self) -> None:
        self.payload = engineering_request()
        self.payload.update(schemaVersion=3, mode="basic", question="나 지금 광질 가도 돼?", structure=None)
        self.payload["player"]["supplies"] = {"consumableFoodCount": 3, "usablePickaxeCount": 1, "torchCount": 16, "hasLowDurabilityPickaxe": False}
        self.retriever = KnowledgeRetriever(load_documents())

    def response(self):
        return generate_response(parse_request(self.payload), self.retriever, DisabledProvider())

    def test_observed_supplies_are_used_without_safety_guarantee(self) -> None:
        response = self.response()
        self.assertIn("먹을 음식 3개", response.answer)
        self.assertIn("곡괭이 1개", response.answer)
        self.assertIn("횃불 16개", response.answer)
        self.assertLess(response.answer.index("음식 3개"), response.answer.index("탐험 전"))
        self.assertTrue(any("안전하다고 말할 수는 없어요" in limitation for limitation in response.limitations))
        self.assertNotIn("찾지 못", " ".join(response.suggestions))
        self.assertEqual((), response.targets)

    def test_missing_items_and_low_health_are_grounded(self) -> None:
        self.payload["player"]["health"] = 7
        self.payload["player"]["supplies"].update(consumableFoodCount=0, usablePickaxeCount=0, torchCount=0)
        response = self.response()
        self.assertTrue(any("체력이 절반 이하" in value for value in response.suggestions))
        self.assertTrue(any("보이지 않아요" in value for value in response.suggestions))

    def test_low_health_checks_reach_model_and_warning_cannot_be_overwritten(self) -> None:
        class DriftingProvider:
            def generate(self, system_prompt, user_prompt):
                self.context = json.loads(user_prompt)
                return "광질 준비가 충분합니다."

        self.payload["player"]["health"] = 7
        provider = DriftingProvider()
        response = generate_response(parse_request(self.payload), self.retriever, provider, llm_enabled=True)
        self.assertEqual("generated", response.llm_status)
        self.assertTrue(response.answer.startswith("지금 체력이 7/20"))
        self.assertIn("절반 이하", response.answer.splitlines()[0])
        checks = provider.context["playerChecks"]
        self.assertTrue(checks["healthAtMostHalf"])
        self.assertIn("횃불 16개", checks["suppliesSummary"])
        self.assertTrue(any("회복" in advice for advice in checks["suggestions"]))

    def test_warning_and_model_text_together_must_fit_the_game_limit(self) -> None:
        class LongProvider:
            def generate(self, system_prompt, user_prompt):
                return "가" * 4000

        self.payload["player"]["health"] = 7
        response = generate_response(parse_request(self.payload), self.retriever, LongProvider(), llm_enabled=True)
        self.assertEqual("unavailable", response.llm_status)
        self.assertIn("체력이 7/20", response.answer)
        self.assertIn("음식 3개", response.answer)

    def test_low_durability_flag_is_preserved_in_prompt_and_advice(self) -> None:
        self.payload["player"]["supplies"]["hasLowDurabilityPickaxe"] = True
        request = parse_request(self.payload)
        self.assertTrue(json.loads(build_prompt(request, (), ()))["player"]["supplies"]["hasLowDurabilityPickaxe"])
        self.assertTrue(any("10% 이하" in value for value in self.response().suggestions))

    def test_legacy_snapshot_does_not_invent_missing_supplies(self) -> None:
        self.payload["schemaVersion"] = 2
        del self.payload["player"]["supplies"]
        response = self.response()
        self.assertNotIn("음식 0개", response.answer)
        self.assertTrue(any("이전 버전 모드" in value for value in response.limitations))

    def test_legacy_snapshot_still_warns_about_observed_low_health(self) -> None:
        self.payload["schemaVersion"] = 2
        del self.payload["player"]["supplies"]
        self.payload["player"]["health"] = 7
        self.assertTrue(any("체력이 절반 이하" in value for value in self.response().suggestions))

    def test_invalid_supply_contract_is_rejected(self) -> None:
        for replacement in (None, {}, {"consumableFoodCount": -1}, {"torchCount": True}, {"hasLowDurabilityPickaxe": 1}, {"usablePickaxeCount": 0, "hasLowDurabilityPickaxe": True}):
            payload = deepcopy(self.payload)
            if replacement is None:
                del payload["player"]["supplies"]
            else:
                payload["player"]["supplies"].update(replacement)
                if replacement == {}:
                    payload["player"]["supplies"] = {}
            with self.subTest(replacement=replacement), self.assertRaises(RequestValidationError):
                parse_request(payload)

    def test_crafting_question_does_not_receive_mining_advice(self) -> None:
        self.payload["question"] = "작업대 조합법"
        response = self.response()
        self.assertNotIn("소모형 음식", response.answer)
        self.assertEqual((), response.suggestions)


if __name__ == "__main__":
    unittest.main()
