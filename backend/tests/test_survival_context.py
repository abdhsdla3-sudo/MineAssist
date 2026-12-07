from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import zipfile

from mineassist_backend.llm import DisabledProvider, LLMTimeoutError
from mineassist_backend.parser import parse_request
from mineassist_backend.rag import KnowledgeRetriever, load_documents, retrieve_for_player
from mineassist_backend.response import generate_response, build_prompt
from mineassist_backend.survival import DIAMOND_TOOLS, mining_checks
from tests.fixtures import player_context, item
from tests.test_distribution import ROOT, load_tool


class SurvivalContextTest(unittest.TestCase):
    def setUp(self):
        self.retriever = KnowledgeRetriever(load_documents())

    def test_unobserved_effects_are_not_inferred_from_full_health(self):
        from mineassist_backend.survival import explanation_is_grounded
        for answer in ("현재 관측상 효과가 없으므로 우유가 필요 없습니다.", "현재 체력과 허기 모두 최대치이므로 효과가 없을 가능성이 높습니다."):
            class Provider:
                def generate(self, system_prompt, user_prompt):
                    return answer
            self.assertFalse(explanation_is_grounded(answer))
            response = generate_response(self.request("우유 마시면 좋은 효과도 없어져?"), self.retriever, Provider(), llm_enabled=True)
            self.assertEqual("unavailable", response.llm_status)
            self.assertIn("이로운 상태 효과도 제거", response.answer)
            self.assertNotIn(answer, response.answer)
        self.assertTrue(explanation_is_grounded("우유는 상태 효과를 제거합니다. 효과 목록은 확인하지 못했습니다."))

    def request(self, question, dimension="minecraft:overworld", tool=None):
        player = player_context()
        player["dimension"] = dimension
        if tool:
            player["mainHand"] = item(tool)
        return parse_request({"schemaVersion": 2, "mode": "basic", "question": question, "player": player, "structure": None})

    def test_user_diamond_question_uses_observed_tool_and_ore_knowledge(self):
        for tool, expected in (("stone", False), ("copper", False), ("golden", False), ("iron", True), ("diamond", True), ("netherite", True)):
            with self.subTest(tool=tool):
                request = self.request("이 다이아 캐려면 어떻게 해?", tool="minecraft:" + tool + "_pickaxe")
                checks = mining_checks(request)
                self.assertIs(expected, checks["mainHandCanHarvestDiamondOre"])
                response = generate_response(request, self.retriever, DisabledProvider())
                self.assertEqual("diamond_mining", response.sources[0].document.mechanic)
                self.assertIn("다이아몬드 광석이라면", response.answer)
                self.assertIn("나오지 않아요" if not expected else "조건에 맞", response.answer)
                prompt = json.loads(build_prompt(request, (), response.sources))
                self.assertEqual(checks, prompt["miningChecks"])
                self.assertIn("targetedBlock", prompt["survivalContext"]["unobserved"])
        request = self.request("다이아 캐려면 곡괭이를 어떻게 만들어야 해?", tool="minecraft:stone_pickaxe")
        self.assertIsNotNone(mining_checks(request))
        self.assertEqual("diamond_mining", generate_response(request, self.retriever, DisabledProvider()).sources[0].document.mechanic)

    def test_broken_and_unknown_modded_pickaxes_are_not_claimed_suitable(self):
        request = self.request("다이아 광석 어떻게 캐?", tool="minecraft:iron_pickaxe")
        from dataclasses import replace
        broken = replace(request, player=replace(request.player, main_hand=replace(request.player.main_hand, damage=250, max_damage=250)))
        self.assertFalse(mining_checks(broken)["mainHandCanHarvestDiamondOre"])
        modded = self.request("다이아 광석 어떻게 캐?", tool="example:custom_pickaxe")
        self.assertIsNone(mining_checks(modded)["mainHandCanHarvestDiamondOre"])

    def test_timeout_keeps_mining_facts_and_does_not_claim_missing_knowledge(self):
        class SlowProvider:
            def generate(self, system_prompt, user_prompt):
                raise LLMTimeoutError("test deadline")
        response = generate_response(self.request("이 다이아 캐려면 어떻게 해?", tool="minecraft:stone_pickaxe"), self.retriever, SlowProvider(), llm_enabled=True)
        self.assertEqual("unavailable", response.llm_status)
        self.assertIn("돌 곡괭이", response.answer)
        self.assertTrue(response.sources)
        self.assertTrue(any("제한 시간" in value for value in response.limitations))
        self.assertFalse(any("설정.cmd" in value for value in response.limitations))

    def test_same_bed_and_water_question_selects_current_dimension(self):
        for dimension, bed, water in (("overworld", "overworld_bed", "overworld_water"),
                                      ("the_nether", "nether_bed", "nether_water"), ("the_end", "end_bed", "end_water")):
            for question, expected in (("여기서 침대 써도 돼?", bed), ("여기서 물 놓아도 돼?", water)):
                with self.subTest(dimension=dimension, question=question):
                    hits = retrieve_for_player(self.retriever, question, "minecraft:" + dimension)
                    self.assertTrue(hits)
                    self.assertTrue(all(hit.document.mechanic == expected for hit in hits))

    def test_named_destination_does_not_change_observed_dimension(self):
        request = self.request("네더에 갈 준비 뭐가 필요해?")
        response = generate_response(request, self.retriever, DisabledProvider())
        context = json.loads(build_prompt(request, (), response.sources))
        self.assertEqual("nether_preparation", response.sources[0].document.mechanic)
        self.assertEqual("minecraft:overworld", context["survivalContext"]["currentDimension"])
        self.assertEqual("minecraft:the_nether", context["survivalContext"]["questionDimension"])

    def test_cave_and_dimension_preparation_include_supply_checks(self):
        for question, dimension in (("동굴 들어가도 돼?", "overworld"), ("여기 탐험 준비 뭐가 필요해?", "the_nether"), ("엔드 탐험 준비", "the_end")):
            request = self.request(question, "minecraft:" + dimension)
            response = generate_response(request, self.retriever, DisabledProvider())
            prompt = json.loads(build_prompt(request, (), response.sources))
            self.assertIn("playerChecks", prompt)
            self.assertTrue(any("챙" in suggestion for suggestion in response.suggestions))
        hits = retrieve_for_player(self.retriever, "워든은 횃불로 막아?", "minecraft:overworld")
        self.assertEqual("cave_warden", hits[0].document.mechanic)
        self.assertEqual("end_return", retrieve_for_player(self.retriever, "엔드에서 어떻게 돌아가?", "minecraft:the_end")[0].document.mechanic)

    def test_exact_game_dimension_and_harvest_provenance_matches_runtime_checks(self):
        manifest = json.loads((ROOT / "sources/game-mining-1.21.10.json").read_text(encoding="utf-8"))
        self.assertEqual(DIAMOND_TOOLS, set(manifest["diamondHarvestPickaxes"]))
        dimensions = json.loads((ROOT / "sources/game-dimensions-1.21.10.json").read_text(encoding="utf-8"))
        facts = {row["resource"].split("/")[-1]: row["facts"] for row in dimensions["resources"]}
        self.assertTrue(facts["overworld.json"]["bed_works"])
        self.assertFalse(facts["the_nether.json"]["bed_works"])
        self.assertFalse(facts["the_end.json"]["respawn_anchor_works"])
        self.assertTrue(facts["the_nether.json"]["respawn_anchor_works"])

    def test_wrong_version_cannot_generate_environment_facts(self):
        builder = load_tool("mineassist_environment_builder", ROOT / "tools/build_dimension_knowledge.py")
        with TemporaryDirectory() as folder:
            root = Path(folder)
            game = root / "game.jar"
            with zipfile.ZipFile(game, "w") as archive:
                archive.writestr("version.json", '{"id":"1.21.11"}')
            for operation in (builder.build, builder.build_mining):
                with self.assertRaisesRegex(ValueError, "version mismatch"):
                    operation(game, root / "knowledge.json", root / "manifest.json")
                self.assertFalse((root / "knowledge.json").exists())



class UnverifiedSufficiencyTest(unittest.TestCase):
    def test_claims_of_already_having_materials_are_dropped(self) -> None:
        from mineassist_backend.survival import drop_unverified_sufficiency
        answer = "철 블록 4개를 T자로 놓습니다. 현재 보유한 제작 재료가 충분하므로, 즉시 제작할 수 있습니다."
        self.assertEqual("철 블록 4개를 T자로 놓습니다.", drop_unverified_sufficiency(answer))
        general = "침대는 양털 3개와 판자 3개로 바로 만들 수 있습니다."
        self.assertEqual(general, drop_unverified_sufficiency(general))

    def test_unverified_readiness_is_dropped(self) -> None:
        from mineassist_backend.survival import drop_unverified_sufficiency
        # 8B answer to "네더 가도 돼?" (docs/knowledge/evidence/community-2026-11-20/8b-all-cases.json)
        answer = "네더 탐험을 시작할 수 있습니다. 현재 체력과 허기, 조명 및 도구가 충분합니다. 포털 위치를 기록하세요."
        self.assertEqual("포털 위치를 기록하세요.", drop_unverified_sufficiency(answer))
        cautious = "준비가 충분하다고 단정할 수 없습니다. 음식과 블록을 챙기세요."
        self.assertEqual(cautious, drop_unverified_sufficiency(cautious))
        reassured = "횃불을 따라 왔던 길로 돌아가세요. 현재 체력과 허기가 가득해 안전합니다."
        self.assertEqual("횃불을 따라 왔던 길로 돌아가세요.", drop_unverified_sufficiency(reassured))
        self.assertEqual("우유로 독을 해제하세요.", drop_unverified_sufficiency("현재 체력이 20/20이므로 위험은 아닙니다. 우유로 독을 해제하세요."))
        self.assertEqual("W는 판자입니다.", drop_unverified_sufficiency("W는 판자입니다. 재료는 모두 소유 중이므로 방패를 만들 수 있습니다."))
        general = "물 양동이를 쓰면 용암 위에서도 비교적 안전합니다."
        self.assertEqual(general, drop_unverified_sufficiency(general))


class EndTripSuppliesTest(unittest.TestCase):
    def test_missing_torches_are_not_flagged_for_an_end_trip(self) -> None:
        from mineassist_backend.readiness import describe_supplies
        from tests.fixtures import player_context
        payload = {"schemaVersion": 3, "mode": "basic", "question": "q", "player": player_context(), "structure": None}
        payload["player"]["supplies"] = {"consumableFoodCount": 5, "usablePickaxeCount": 1, "torchCount": 0, "hasLowDurabilityPickaxe": False}
        player = parse_request(payload).player
        self.assertIn("횃불", " ".join(describe_supplies(player, "동굴 가도 돼?")[1]))
        self.assertNotIn("횃불", " ".join(describe_supplies(player, "엔드 가려면 뭐 준비해야 돼?")[1]))


if __name__ == "__main__":
    unittest.main()
