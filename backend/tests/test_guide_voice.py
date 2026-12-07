from __future__ import annotations

import json
import os
import unittest
from unittest import mock

from mineassist_backend.guide_voice import PERSONA, plain_sentences, polite, polite_word, recipe_guide
from mineassist_backend.parser import parse_request
from mineassist_backend.rag import KnowledgeRetriever, load_documents
from mineassist_backend.response import generate_response, system_prompt_for
from tests.fixtures import player_context

ROBOTIC = ("확인:", "AI 설명:", "원본 제작법", "#minecraft:", "(minecraft:", "내장 자료", "유형:")



# These tests fake a model that answers the cited format; pick is the default since round 5.
_CITED = mock.patch.dict(os.environ, {"MINEASSIST_ANSWER_FORMAT": "cited"})


def setUpModule() -> None:
    _CITED.start()


def tearDownModule() -> None:
    _CITED.stop()

class PoliteEndingTest(unittest.TestCase):
    def test_common_plain_endings_become_polite(self) -> None:
        cases = {"있다": "있어요", "없다": "없어요", "한다": "해요", "된다": "돼요", "만든다": "만들어요", "붙는다": "붙어요",
                 "않는다": "않아요", "필요하다": "필요해요", "블록이다": "블록이에요", "도구다": "도구예요", "아니다": "아니에요",
                 "쉽다": "쉬워요", "빠르다": "빨라요", "보인다": "보여요", "바뀐다": "바뀌어요", "생겼다": "생겼어요", "민다": "밀어요"}
        self.assertEqual(cases, {word: polite_word(word) for word in cases})

    def test_unsure_and_polite_endings_are_left_alone(self) -> None:
        self.assertIsNone(polite_word("산다"))  # 살다 or 사다
        self.assertIsNone(polite_word("합니다"))
        self.assertEqual(("방향이 달라요. 돼요. 블록이에요. 만들어요.", 0), polite("방향이 다릅니다. 됩니다. 블록입니다. 만듭니다."))
        self.assertEqual("땅을 팝니다.", polite("땅을 팝니다.")[0])  # 팔다 or 파다
        text, left = polite("슬라임 블록과 꿀 블록은 서로 붙지 않는다. 이미 공손하게 말합니다.\n좀비는 햇빛에 불탄다")
        self.assertEqual("슬라임 블록과 꿀 블록은 서로 붙지 않아요. 이미 공손하게 말해요.\n좀비는 햇빛에 불타요", text)
        self.assertEqual(0, left)
        self.assertEqual([], plain_sentences(text))

    def test_round5_leaks_are_converted(self) -> None:
        # Round 5 pick answers still showed these knowledge sentences in plain 한다체.
        self.assertEqual("모든 소가 자동 번식하는 것은 아니에요.", polite("모든 소가 자동 번식하는 것은 아니다.")[0])
        self.assertEqual("햇빛을 받으면 불타요(투구를 쓰면 타지 않음).", polite("햇빛을 받으면 불탄다(투구를 쓰면 타지 않음).")[0])
        self.assertEqual("중앙 섬에서 싸워요. 배를 채워요.", polite("중앙 섬에서 싸운다. 배를 채운다.")[0])
        self.assertEqual(["이건 아니다."], plain_sentences("이건 아니다."))
        self.assertEqual(["주민이 산다."], plain_sentences("주민이 산다."))


class RecipeGuideTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.documents = {document.document_id: document for document in load_documents()}

    def guide(self, document_id: str) -> str:
        document = self.documents[document_id]
        return recipe_guide(document.title, document.text)

    def test_every_recipe_entry_has_a_guide_sentence_without_internal_names(self) -> None:
        for document in self.documents.values():
            if document.mechanic.startswith("recipe_") and "유형:" in document.text:
                told = recipe_guide(document.title, document.text)
                self.assertIsNotNone(told, document.document_id)
                self.assertFalse(any(word in told for word in ROBOTIC), (document.document_id, told))
                self.assertEqual([], plain_sentences(told), told)

    def test_patterns_furnaces_and_shapeless_keep_counts(self) -> None:
        self.assertEqual("횃불은 인벤토리의 2×2 제작 칸에서도 만들 수 있어요. 모두 석탄 또는 숯 1개, 막대기 1개가 필요해요. "
                         "위 줄부터 X / # 모양으로(·는 빈칸) X 자리에 석탄 또는 숯, # 자리에 막대기를 놓으면 횃불 4개가 나와요.", self.guide("game_recipe_torch"))
        self.assertEqual("유리는 화로에 모래 또는 붉은 모래를 넣고 연료를 채워 구우면 1개 나와요. 하나 굽는 데 10초쯤 걸려요.", self.guide("game_recipe_glass"))
        self.assertIn("네더라이트 파편 4개, 금 주괴 4개를 제작대(3×3)에", self.guide("game_recipe_netherite_ingot"))
        self.assertIn("등 12가지 중 아무거나 8개", self.guide("game_recipe_chest"))


class Provider:
    def __init__(self, sentences):
        self.sentences = sentences
        self.system = ""

    def generate(self, system_prompt, user_prompt):
        return "설명"

    def generate_structured(self, system_prompt, user_prompt, schema, *, timeout_seconds=None):
        self.system = system_prompt
        knowledge = json.loads(user_prompt)["knowledge"]
        return json.dumps({"sentences": [{"text": text, "evidence": knowledge[0]["text"][:40], "source": knowledge[0]["id"]}
                                         for text in self.sentences]}, ensure_ascii=False)


class GuideAnswerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.retriever = KnowledgeRetriever(load_documents())

    def request(self, question, mode="basic"):
        return parse_request({"schemaVersion": 2, "mode": mode, "question": question, "player": player_context(), "structure": None})

    def test_every_answer_prompt_starts_with_the_guide_persona(self) -> None:
        for question in ("유리 만드는 법", "팬텀은 왜 나와?"):
            self.assertTrue(system_prompt_for(self.request(question)).startswith(PERSONA))
        self.assertNotIn("당신은 Minecraft", system_prompt_for(self.request("팬텀은 왜 나와?")))

    def test_fallback_recipe_answer_speaks_like_a_guide(self) -> None:
        response = generate_response(self.request("유리 만드는 법"), self.retriever, Provider([]), llm_enabled=False)
        self.assertTrue(response.answer.startswith("유리는 화로에"), response.answer)
        self.assertFalse(any(word in response.answer for word in ROBOTIC), response.answer)

    def test_generated_answer_has_no_headers_and_plain_endings_are_converted(self) -> None:
        provider = Provider(["팬텀은 오래 잠을 자지 않으면 나타난다.", "침대에서 자면 다시 줄어든다."])
        response = generate_response(self.request("팬텀은 왜 나와?"), self.retriever, provider, llm_enabled=True)
        self.assertEqual("generated", response.llm_status)
        self.assertEqual("팬텀은 오래 잠을 자지 않으면 나타나요. 침대에서 자면 다시 줄어들어요.", response.answer)
        self.assertEqual({"converted": 2, "plainLeft": 0}, response.to_dict()["answerChecks"]["tone"])
        self.assertIn(PERSONA, provider.system)


if __name__ == "__main__":
    unittest.main()
