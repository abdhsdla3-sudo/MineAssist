from __future__ import annotations

import json
import os
import unittest
from unittest import mock

from mineassist_backend.parser import parse_request
from mineassist_backend.pick import NOTHING_PICKED, candidate_sentences, verify_pick
from mineassist_backend.rag import KnowledgeRetriever, load_documents, retrieve_for_player
from mineassist_backend.response import generate_response
from tests.fixtures import player_context


class Provider:
    """Answers the pick format with a function of the candidate sentences it was shown."""

    def __init__(self, choose):
        self.choose = choose
        self.prompt = None

    def generate(self, system_prompt, user_prompt):
        return "설명"

    def generate_structured(self, system_prompt, user_prompt, schema, *, timeout_seconds=None):
        self.prompt = json.loads(user_prompt)
        bridge, picks = self.choose(self.prompt["sentences"])
        return json.dumps({"picks": picks}, ensure_ascii=False)


class PickTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.retriever = KnowledgeRetriever(load_documents())

    def request(self, question):
        return parse_request({"schemaVersion": 2, "mode": "basic", "question": question, "player": player_context(), "structure": None})

    def answer(self, question, choose):
        provider = Provider(choose)
        with mock.patch.dict(os.environ, {"MINEASSIST_ANSWER_FORMAT": "pick"}):
            return generate_response(self.request(question), self.retriever, provider, llm_enabled=True), provider

    def test_candidates_leave_out_model_guidance_and_raw_data(self) -> None:
        texts = [item["text"] for item in candidate_sentences(retrieve_for_player(self.retriever, "흑요석은 어떻게 캐?", "minecraft:overworld"))]
        self.assertIn("흑요석은 다이아몬드 곡괭이, 네더라이트 곡괭이 중 하나로 캐야 아이템이 나와요. 나무·금·돌·구리·철 곡괭이로 캐면 아무것도 나오지 않아요.", texts)
        self.assertFalse(any("minecraft:" in text or "설명하지 않" in text or "pickaxe" in text for text in texts), texts)

    def test_instructions_for_the_model_are_not_candidates(self) -> None:
        texts = [item["text"] for item in candidate_sentences(retrieve_for_player(self.retriever, "지금 동굴에 가도 될까?", "minecraft:overworld"))]
        self.assertTrue(texts)
        self.assertFalse([text for text in texts if "답한다" in text or "추측하지 않" in text or "관측하지 않았다면" in text], texts)

    def test_picked_sentences_are_shown_unchanged_in_the_guide_voice(self) -> None:
        def choose(sentences):
            first = next(item for item in sentences if "영혼 모래" in item["text"])
            second = next(item for item in sentences if "근원" in item["text"])
            return "", [first["id"], second["id"]]
        response, _ = self.answer("거품 기둥으로 위로 올라가는 원리가 뭐야?", choose)
        self.assertEqual("generated", response.llm_status)
        self.assertIn("영혼 모래를 두면 위로 밀어 올리는 거품 기둥", response.answer)
        self.assertIn("기둥 전체가 물 근원이어야 하므로 흐르는 물을 근원으로 채워야 해요.", response.answer)
        self.assertEqual(2, len(response.to_dict()["answerChecks"]["citations"]))

    def test_unknown_ids_are_dropped_and_game_data_reads_like_a_guide(self) -> None:
        def choose(sentences):
            return "", ["k9-9", sentences[0]["id"]]
        response, provider = self.answer("흑요석은 어떻게 캐?", choose)
        checks = [check for item in response.to_dict()["answerChecks"]["removedSentences"] for check in item["checks"]]
        self.assertEqual(["pick:unknown_id"], checks)
        self.assertEqual("흑요석은 다이아몬드 곡괭이, 네더라이트 곡괭이 중 하나로 캐야 아이템이 나와요. 나무·금·돌·구리·철 곡괭이로 캐면 아무것도 나오지 않아요.", response.answer)
        self.assertNotIn("bridge", json.dumps(provider.prompt, ensure_ascii=False))

    def test_nothing_picked_is_said_honestly(self) -> None:
        response, _ = self.answer("시련의 회당 열쇠는 어디에 써?", lambda sentences: ("", []))
        self.assertEqual(NOTHING_PICKED, response.answer)

    def test_a_reply_that_is_not_json_falls_back_to_knowledge(self) -> None:
        with self.assertRaises(Exception):
            verify_pick("not json", [])
        provider = Provider(lambda sentences: ("", []))
        provider.generate_structured = lambda *args, **kwargs: "not json"
        with mock.patch.dict(os.environ, {"MINEASSIST_ANSWER_FORMAT": "pick"}):
            response = generate_response(self.request("거품 기둥으로 위로 올라가는 원리가 뭐야?"), self.retriever, provider, llm_enabled=True)
        self.assertEqual("unavailable", response.llm_status)
        self.assertIn("영혼 모래", response.answer)


if __name__ == "__main__":
    unittest.main()
