import json
import os
import unittest
from unittest import mock

from mineassist_backend.korean import context_question_kind, localize_identifiers, normalize_question
from mineassist_backend.parser import parse_request
from mineassist_backend.rag import KnowledgeRetriever, load_documents
from mineassist_backend.recipe_intent import is_recipe_question
from mineassist_backend.response import generate_response, system_prompt_for
from mineassist_backend.router import route_question
from tests.fixtures import player_context, item



# These tests fake a model that answers the cited format; pick is the default since round 5.
_CITED = mock.patch.dict(os.environ, {"MINEASSIST_ANSWER_FORMAT": "cited"})


def setUpModule() -> None:
    _CITED.start()


def tearDownModule() -> None:
    _CITED.stop()

class CapturingProvider:
    def generate(self, system, prompt):
        self.context = json.loads(prompt)
        return "체력과 허기를 확인하고 다음 행동을 골라 보세요."


class KoreanTest(unittest.TestCase):
    def test_aliases_preserve_subject_and_route(self):
        self.assertEqual("다이아몬드 어떻게 캐?", normalize_question("다야 어케 캐?"))
        self.assertEqual("중계기 안 돼", normalize_question("리피터 안됨"))
        self.assertEqual("engineering", route_question("리피터 안됨").mode)
        self.assertTrue(is_recipe_question("횃불 어케만듬?"))

    def test_official_ids_and_punctuation_without_guessing(self):
        self.assertEqual("돌. minecraft:stone_extra example:stone", localize_identifiers("minecraft:stone. minecraft:stone_extra example:stone"))

    def test_open_questions_reach_model_with_player_and_relevant_knowledge(self):
        retriever = KnowledgeRetriever(load_documents())
        for question, kind in (("지금 뭐하는게 좋아?", "next_step"),
                               ("현재 나무를 가지고 있고 이제 무엇을 만들면 되는거야?", "next_step"),
                               ("동굴안에서 지금 내가 위험한 상황이야?", "risk")):
            with self.subTest(question=question):
                player = player_context()
                player["health"] = 6
                player["inventory"] = [{"section": "hotbar", "slot": 0, "item": item("minecraft:oak_log", 8)}]
                request = parse_request({"schemaVersion": 2, "mode": "basic", "question": question, "player": player})
                provider = CapturingProvider()
                result = generate_response(request, retriever, provider, llm_enabled=True)
                self.assertEqual(kind, context_question_kind(question))
                self.assertFalse(is_recipe_question(question))
                self.assertEqual("generated", result.llm_status)
                self.assertTrue(result.sources)
                self.assertEqual(6, provider.context["player"]["health"])
                self.assertEqual(8, provider.context["player"]["inventory"]["minecraft:oak_log"])
                self.assertEqual(kind, provider.context["adviceIntent"])
                self.assertIn("nearbyMobs", provider.context["survivalContext"]["unobserved"])
                self.assertIn("참나무 원목", provider.context["officialItemNames"].values())
                self.assertIn("다음 행동", system_prompt_for(request))
                if "나무" in question:
                    self.assertIn("minecraft:crafting_table", " ".join(hit.document.text for hit in result.sources))

    def test_named_recipes_and_mechanics_stay_specific(self):
        for question in ("지금 횃불 어떻게 만들어?", "현재 중계기가 왜 잠겼어?", "위험한 몹의 종류는?"):
            self.assertIsNone(context_question_kind(question))
        self.assertTrue(is_recipe_question("지금 횃불 어떻게 만들어?"))

    def test_crafting_advice_does_not_replace_planks_with_logs(self):
        class WrongRecipeProvider:
            def generate(self, system, prompt):
                return "제작대는 2×2 칸에 참나무 원목 4개를 넣고 만들 수 있어요. 제작대에는 판자 4개가 필요해요."
        request = parse_request({"schemaVersion": 2, "mode": "basic", "question": "현재 나무를 가지고 있고 이제 무엇을 만들면 되는거야?", "player": player_context()})
        result = generate_response(request, KnowledgeRetriever(load_documents()), WrongRecipeProvider(), llm_enabled=True)
        self.assertNotIn("원목 4개", result.answer)
        self.assertIn("판자 4개", result.answer)

    def test_cited_recipe_steps_use_exact_game_recipe_rendering(self):
        class WrongCitedRecipeProvider:
            def generate_structured(self, system, prompt, schema):
                doc = next(hit for hit in json.loads(prompt)["knowledge"] if hit["id"] == "game_recipe_crafting_table")
                return json.dumps({"sentences": [{"text": "제작대는 원목 4개로 만들어요.", "evidence": doc["text"][:80], "source": doc["id"]}]}, ensure_ascii=False)
        request = parse_request({"schemaVersion": 2, "mode": "basic", "question": "현재 나무를 가지고 있고 이제 무엇을 만들면 되는거야?", "player": player_context()})
        result = generate_response(request, KnowledgeRetriever(load_documents()), WrongCitedRecipeProvider(), llm_enabled=True)
        self.assertEqual("generated", result.llm_status)
        self.assertIn("모두 참나무 판자", result.answer)
        self.assertIn("아무거나 4개", result.answer)
        self.assertNotIn("원목 4개", result.answer)
        self.assertTrue(result.citations[0]["renderedRecipe"])
