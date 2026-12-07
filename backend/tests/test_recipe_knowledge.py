from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import zipfile

from mineassist_backend.parser import parse_request
from mineassist_backend.rag import KnowledgeRetriever, load_documents
from mineassist_backend.router import route_question
from mineassist_backend.llm import DisabledProvider
from mineassist_backend.response import generate_response
from tests.fixtures import player_context

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("recipe_builder", ROOT / "tools/build_recipe_knowledge.py")
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)


class RecipeKnowledgeTest(unittest.TestCase):
    def test_exact_game_recipes_are_available_without_polluting_survival_retrieval(self):
        r = KnowledgeRetriever(load_documents())
        for question, expected in (("횃불 만드는 법", "game_recipe_torch"), ("작업대 레시피", "game_recipe_crafting_table"),
                                   ("호퍼 제작법", "game_recipe_hopper"), ("구리 곡괭이 만드는 법", "game_recipe_copper_pickaxe"), ("how to make torch", "game_recipe_torch"), ("폭죽 레시피", "game_recipe_firework_rocket")):
            with self.subTest(question=question):
                self.assertEqual("basic", route_question(question).mode)
                result = r.retrieve(question, "basic")[0]
                self.assertEqual(expected, result.document.document_id)
                self.assertTrue(result.to_dict()["resource"].startswith("data/minecraft/recipe/"))
                self.assertEqual("1.21.10", result.document.minecraft_version)
        self.assertEqual("basic_survival", r.retrieve("나 지금 광질 가도 돼?", "basic")[0].document.document_id)
        self.assertEqual((), r.retrieve("보통 네더라이트 창 제작법", "basic"))
        self.assertEqual("engineering", route_question("레드스톤 회로 만들어줘").mode)
        self.assertTrue(all(not d.mechanic.startswith("recipe_") for d in r.semantic_documents))

    def test_recipe_fallback_exposes_real_facts_without_requiring_an_llm(self):
        request = parse_request({"schemaVersion": 2, "mode": "basic", "question": "호퍼 제작법", "player": player_context(), "structure": None})
        result = generate_response(request, KnowledgeRetriever(load_documents()), DisabledProvider())
        self.assertIn("철 주괴 5개", result.answer)
        self.assertIn("상자 1개", result.answer)
        self.assertNotIn("보유하고 있습니다", result.answer)

    def test_fixed_patterns_and_dynamic_notices_are_distinct(self):
        language = {"item.minecraft.coal":"석탄", "item.minecraft.stick":"막대기", "block.minecraft.torch":"횃불"}
        row = builder.recipe_document("data/minecraft/recipe/torch.json", {"type":"minecraft:crafting_shaped", "pattern":["C", "S"],
            "key":{"C":"minecraft:coal", "S":"minecraft:stick"}, "result":{"id":"minecraft:torch", "count":4}}, language, {})
        self.assertIn("횃불 (minecraft:torch) 4개", row["text"])
        self.assertIn("C=석탄 1개", row["text"])
        self.assertEqual("fixed", row["result_kind"])
        special = builder.recipe_document("data/minecraft/recipe/firework_rocket.json", {"type":"minecraft:crafting_special_firework_rocket"}, {}, {})
        self.assertEqual("dynamic_notice", special["result_kind"])
        self.assertIn("확정하지", special["text"])

    def test_shapeless_recipes_state_whether_inventory_grid_fits(self):
        for count in (1, 4, 5):
            row = builder.recipe_document("data/minecraft/recipe/example.json", {
                "type": "minecraft:crafting_shapeless", "ingredients": ["minecraft:oak_log"] * count,
                "result": {"id": "minecraft:oak_planks", "count": 4}}, {}, {})
            self.assertIn("2×2" if count <= 4 else "3×3", row["text"])
            self.assertNotIn("3×3" if count <= 4 else "2×2", row["text"])

    def test_nested_item_tags_use_actual_members_and_reject_cycles(self):
        tags = builder.resolve_item_tags({"minecraft:material": {"values": ["#minecraft:metal"]},
                                          "minecraft:metal": {"values": ["minecraft:copper_ingot"]}})
        self.assertEqual(("minecraft:copper_ingot",), tags["minecraft:material"])
        self.assertIn("구리 주괴", builder.ingredient("#minecraft:material", {"item.minecraft.copper_ingot": "구리 주괴"}, tags))
        with self.assertRaisesRegex(ValueError, "Cyclic"):
            builder.resolve_item_tags({"minecraft:loop": {"values": ["#minecraft:loop"]}})
        document = KnowledgeRetriever(load_documents()).retrieve("구리 곡괭이 제작법", "basic")[0].document
        self.assertIn("구리 주괴", document.text)
        self.assertNotIn("구리 플레이트", document.text)

    def test_recipe_generation_is_scoped_and_missing_evidence_never_calls_model(self):
        class RecordingProvider:
            calls = 0
            def generate(self, system_prompt, user_prompt):
                self.calls += 1
                self.system = system_prompt
                self.prompt = json.loads(user_prompt)
                return "철 주괴 5개와 상자 1개로 제작합니다."
        provider = RecordingProvider()
        def request(question):
            return parse_request({"schemaVersion": 2, "mode": "basic", "question": question, "player": player_context(), "structure": None})
        retriever = KnowledgeRetriever(load_documents())
        missing = generate_response(request("네더라이트 창 제작법"), retriever, provider, llm_enabled=True)
        self.assertEqual(0, provider.calls)
        self.assertEqual("unavailable", missing.llm_status)
        self.assertTrue(any("제작법을 찾지 못해서" in text for text in missing.limitations))
        known = generate_response(request("호퍼 제작법"), retriever, provider, llm_enabled=True)
        self.assertEqual(1, provider.calls)
        self.assertIn("채굴·제련하는 과정", provider.system)
        self.assertIn("철 주괴 5개", provider.prompt["assessment"]["summary"])
        self.assertEqual("generated", known.llm_status)
        self.assertIn("호퍼는 제작대(3×3)에서", provider.prompt["assessment"]["summary"])

    def test_version_or_language_hash_mismatch_cannot_write_output(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary); objects = root / "objects"; objects.mkdir()
            raw = json.dumps({"item.minecraft.stick":"막대기"}).encode()
            digest = hashlib.sha1(raw).hexdigest(); (objects/digest[:2]).mkdir(); (objects/digest[:2]/digest).write_bytes(raw)
            index = root / "index.json"; index.write_text(json.dumps({"objects":{"minecraft/lang/ko_kr.json":{"hash":digest}}}), encoding="utf-8")
            game = root / "game.jar"
            with zipfile.ZipFile(game, "w") as z:
                z.writestr("version.json", json.dumps({"id":"1.21.11"}))
            with self.assertRaisesRegex(ValueError, "version mismatch"):
                builder.build(game, index, objects, root/"knowledge", root/"manifest.json")
            self.assertFalse((root/"knowledge").exists())
            (objects/digest[:2]/digest).write_bytes(b"modified")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                builder.build(game, index, objects, root/"knowledge", root/"manifest.json")

    def test_resource_metadata_and_record_coverage_are_preserved(self):
        manifest = json.loads((ROOT/"sources/game-recipes-1.21.10.json").read_text(encoding="utf-8"))
        recipes = [d for d in load_documents() if d.mechanic.startswith("recipe_")]
        self.assertEqual(len(manifest["recipes"]), len(recipes))
        self.assertEqual(sum(manifest["counts"].values()), len(recipes))
        self.assertEqual(len(recipes), len({d.resource for d in recipes}))


if __name__ == "__main__":
    unittest.main()
