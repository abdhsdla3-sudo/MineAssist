from __future__ import annotations

import json
import unittest

from mineassist_backend.llm import DisabledProvider
from mineassist_backend.parser import parse_request
from mineassist_backend.rag import KnowledgeRetriever, load_documents
from mineassist_backend.response import build_prompt, generate_response
from tests.fixtures import barrel_flow_request, engineering_request, redstone_request


class FakeProvider:
    def generate(self, system_prompt: str, user_prompt: str) -> str:
        self.prompt = json.loads(user_prompt)
        return "호퍼 신호를 확인하세요."


class ResponseTest(unittest.TestCase):
    def setUp(self) -> None:
        self.retriever = KnowledgeRetriever(load_documents())

    def test_concept_question_without_scanned_devices_answers_from_knowledge(self) -> None:
        # In game a routed "레드스톤 틱이 뭐야?" scans the block under the player; nothing there is a device.
        ground = {"role": "TARGET", "position": {"x": 0, "y": 63, "z": 0},
                  "state": {"blockId": "minecraft:grass_block", "properties": {"snowy": "false"}}, "blockEntity": None}
        payload = engineering_request()
        payload["question"] = "레드스톤 틱이 뭐야?"
        payload["structure"] = {"target": ground, "structureBlocks": []}
        request = parse_request(payload)
        result = generate_response(request, self.retriever, DisabledProvider())
        self.assertEqual("concept_question", result.cause)
        self.assertEqual("wiki_redstone_tick_power", result.sources[0].document.document_id)
        self.assertNotIn("호퍼", result.answer + " ".join(result.suggestions))
        prompt = json.loads(build_prompt(request, (), result.sources))
        self.assertNotIn("player", prompt)
        self.assertNotIn("structure", prompt)

    def test_player_summary_reports_main_hand_durability_only_for_damageable_items(self) -> None:
        from mineassist_backend.response import _player_summary
        payload = engineering_request()
        payload["player"]["mainHand"] = {**payload["player"]["mainHand"], "id": "minecraft:iron_pickaxe", "damage": 240, "maxDamage": 250}
        self.assertEqual({"remaining": 10, "max": 250}, _player_summary(parse_request(payload))["mainHandDurability"])
        payload["player"]["mainHand"] = {**payload["player"]["mainHand"], "id": "minecraft:cobblestone", "damage": 0, "maxDamage": 0}
        self.assertNotIn("mainHandDurability", _player_summary(parse_request(payload)))

    def test_ordinary_redstone_snapshot_has_ports_sources_and_useful_fallback(self) -> None:
        payload = redstone_request()
        payload.pop("redstone")
        payload["question"] = "램프가 안 켜져. 왜 그래?"
        payload["structure"]["structureBlocks"].append({"role": "REPEATER", "position": {"x": 1, "y": 4, "z": 1},
            "state": {"blockId": "minecraft:repeater", "properties": {"facing": "south", "powered": "true", "locked": "false"}}, "blockEntity": None})
        request = parse_request(payload)
        result = generate_response(request, self.retriever, DisabledProvider())
        self.assertIn("중계기", result.answer)
        self.assertIn("powered=true", result.answer)
        self.assertIn("lit=false", result.answer)
        self.assertIn("입력 인접 칸", result.answer)
        self.assertNotIn("호퍼 방향", " ".join(result.suggestions))
        self.assertTrue(result.sources)
        self.assertTrue(all(hit.document.mechanic.startswith("redstone_") for hit in result.sources))
        prompt = json.loads(build_prompt(request, (), result.sources))
        self.assertIsNone(prompt["redstoneAssessment"])
        ports = prompt["redstoneEvidence"]["ports"]
        self.assertEqual({"x": 1, "y": 4, "z": 2}, ports[0]["inputPosition"])
        self.assertEqual("minecraft:redstone_lamp", ports[0]["inputCell"]["blockId"])
        self.assertEqual("input", ports[0]["adjacentLamps"][0]["side"])
        self.assertTrue(ports[0]["componentOutputActive"])
        self.assertNotIn("outputCell", ports[0])
        self.assertEqual(0, prompt["redstoneEvidence"]["probeCount"])

    def test_plain_redstone_explanation_rejects_unobserved_component_repairs(self) -> None:
        class BadProvider:
            def generate(self, system_prompt, user_prompt):
                self.system = system_prompt
                return "관측기의 방향을 확인하세요. 중계기의 잠금을 해제하세요."
        payload = redstone_request()
        payload.pop("redstone")
        request = parse_request(payload)
        provider = BadProvider()
        result = generate_response(request, self.retriever, provider, llm_enabled=True)
        self.assertEqual("unavailable", result.llm_status)
        self.assertNotIn("관측기의 방향", result.answer)
        self.assertIn("현재 관측", result.answer)

    def test_nearby_lever_does_not_turn_hopper_diagnosis_into_redstone_lesson(self) -> None:
        payload = engineering_request()
        payload["structure"]["structureBlocks"].append(redstone_request()["structure"]["structureBlocks"][0])
        result = generate_response(parse_request(payload), self.retriever, DisabledProvider())
        self.assertTrue(any(not hit.document.mechanic.startswith("redstone_") for hit in result.sources))
        self.assertNotIn("현재 관측:", result.answer)

    def test_barrel_full_answer_keeps_rule_coordinate(self) -> None:
        response = generate_response(parse_request(barrel_flow_request()), self.retriever, DisabledProvider())
        self.assertEqual("output_blocked", response.cause)
        self.assertIn("가득 찼어요", response.answer)
        self.assertEqual(63, response.targets[0].y)

    def request(self, locked: bool = False):
        request = engineering_request()
        if locked:
            request["structure"]["structureBlocks"][0]["state"]["properties"]["enabled"] = "false"
        return parse_request(request)

    def test_locked_hopper_has_rule_targets_and_source(self) -> None:
        result = generate_response(self.request(True), self.retriever, DisabledProvider())
        payload = result.to_dict()
        self.assertEqual("hopper_locked", payload["cause"])
        self.assertEqual([{"x": 1, "y": 64, "z": -3}], payload["targets"])
        self.assertEqual("disabled", payload["llmStatus"])
        self.assertTrue(payload["suggestions"])
        self.assertTrue(any(hit["mechanic"] == "hopper_lock" for hit in payload["sources"]))

    def test_no_issue_does_not_claim_structure_is_healthy(self) -> None:
        result = generate_response(self.request(), self.retriever, DisabledProvider())
        self.assertEqual("no_confirmed_issue", result.cause)
        self.assertEqual((), result.targets)
        self.assertIn("정상이라는 뜻은 아니에요", result.answer)

    def test_unavailable_llm_falls_back_without_losing_findings(self) -> None:
        result = generate_response(self.request(True), self.retriever, DisabledProvider(), llm_enabled=True)
        self.assertEqual("unavailable", result.llm_status)
        self.assertEqual("HOPPER_LOCKED", result.findings[0].code)
        self.assertIn("잠긴 호퍼", result.answer)

    def test_llm_only_controls_explanation_not_targets(self) -> None:
        provider = FakeProvider()
        result = generate_response(self.request(True), self.retriever, provider, llm_enabled=True)
        self.assertEqual("generated", result.llm_status)
        self.assertTrue(result.answer.startswith("레드스톤 신호를 받아 잠긴 호퍼가 있어요."))
        self.assertTrue(result.answer.endswith("\n호퍼 신호를 확인하세요."))
        self.assertIn("잠긴 호퍼", provider.prompt["assessment"]["summary"])
        self.assertTrue(provider.prompt["assessment"]["limitations"])
        self.assertEqual(1, len(result.targets))
        self.assertNotIn("structureBlocks", json.dumps(provider.prompt))
        self.assertIn("connections", provider.prompt["structure"])

    def test_invalid_llm_text_preserves_fallback_and_rule_targets(self) -> None:
        class InvalidProvider:
            def __init__(self, answer):
                self.answer = answer

            def generate(self, system_prompt, user_prompt):
                return self.answer

        for answer in (None, 1, "", " \n\t§\x00", "x" * 4001, "💎" * 2001):
            with self.subTest(answer=str(answer)[:40]):
                response = generate_response(self.request(True), self.retriever, InvalidProvider(answer), llm_enabled=True)
                self.assertEqual("unavailable", response.llm_status)
                self.assertIn("잠긴 호퍼", response.answer)
                self.assertEqual(1, len(response.targets))

    def test_llm_formatting_and_controls_are_not_delivered_to_chat(self) -> None:
        class FormattingProvider:
            def generate(self, system_prompt, user_prompt):
                return "§호퍼\x00 신호\t 확인\n다음 줄"

        response = generate_response(self.request(True), self.retriever, FormattingProvider(), llm_enabled=True)
        self.assertTrue(response.answer.endswith("\n호퍼 신호 확인\n다음 줄"))
        self.assertEqual("generated", response.llm_status)

    def test_incorrect_model_cannot_replace_confirmed_diagnosis_or_no_issue_limit(self) -> None:
        class IncorrectProvider:
            def generate(self, system_prompt, user_prompt):
                return "모든 장치가 정상입니다."

        for locked in (False, True):
            with self.subTest(locked=locked):
                result = generate_response(self.request(locked), self.retriever, IncorrectProvider(), llm_enabled=True)
                first_line = result.answer.splitlines()[0]
                self.assertIn("잠긴 호퍼" if locked else "정상이라는 뜻은 아니에요", first_line)
                self.assertIn("\n모든 장치가 정상이에요.", result.answer)
                self.assertEqual(1 if locked else 0, len(result.targets))

    def test_basic_uses_observed_health_and_knowledge(self) -> None:
        request = engineering_request()
        request.update(mode="basic", question="나 지금 광질 가도 돼?", structure=None)
        request["player"]["health"] = 7
        result = generate_response(parse_request(request), self.retriever, DisabledProvider())
        self.assertIn("7/20", result.answer)
        self.assertIn("안전을 보장하지", result.answer)
        self.assertEqual((), result.targets)

    def test_unmatched_knowledge_skips_model_generation(self) -> None:
        # Without any knowledge 8B answered from memory and was wrong on held-out questions.
        request = engineering_request()
        request.update(mode="basic", question="찾을 자료 없음 xyzzy", structure=None)
        provider = FakeProvider()
        response = generate_response(parse_request(request), self.retriever, provider, llm_enabled=True)
        self.assertEqual((), response.sources)
        self.assertEqual("unavailable", response.llm_status)
        self.assertIn("아직 제가 잘 몰라요", response.answer)
        self.assertFalse(hasattr(provider, "prompt"))
        self.assertTrue(any("추측으로 답하지 않도록" in message for message in response.limitations))

    def test_preparation_question_without_knowledge_still_uses_model(self) -> None:
        request = engineering_request()
        request.update(mode="basic", question="xyzzy 탐험 준비 됐어?", structure=None)
        provider = FakeProvider()
        response = generate_response(parse_request(request), self.retriever, provider, llm_enabled=True)
        self.assertEqual("generated", response.llm_status)

    def test_new_pc_explains_disabled_model_separately_from_no_knowledge(self) -> None:
        request = engineering_request()
        request.update(mode="basic", question="찾을 자료 없음 xyzzy", structure=None)
        response = generate_response(parse_request(request), self.retriever, DisabledProvider())
        self.assertIn("아직 제가 잘 몰라요", response.answer)
        self.assertTrue(any("AI 설명 기능이 꺼져" in message for message in response.limitations))
        self.assertTrue(any("인터넷 연결 문제는 아니에요" in message for message in response.limitations))

    def test_prompt_does_not_send_raw_world_or_display_names(self) -> None:
        request = self.request(True)
        prompt = build_prompt(request, (), ())
        self.assertNotIn("displayName", prompt)
        self.assertNotIn("occupiedSlots", prompt)
        self.assertNotIn('"x":1.5', prompt)

    def test_timings_are_nonnegative_and_disabled_llm_has_zero_cost(self) -> None:
        result = generate_response(self.request(True), self.retriever, DisabledProvider())
        self.assertEqual({"graphMs", "rulesMs", "retrievalMs", "llmMs", "backendTotalMs"}, set(result.timings))
        self.assertTrue(all(value >= 0 for value in result.timings.values()))
        self.assertEqual(0, result.timings["llmMs"])
        self.assertGreaterEqual(result.timings["backendTotalMs"], sum(value for key, value in result.timings.items() if key != "backendTotalMs"))


if __name__ == "__main__":
    unittest.main()
