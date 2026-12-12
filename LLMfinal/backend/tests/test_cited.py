from __future__ import annotations

import json
import os
import unittest
from unittest import mock

from mineassist_backend.cited import CITED_SCHEMA, flipped_words, verify_cited
from mineassist_backend.llm import LLMUnavailableError
from mineassist_backend.parser import parse_request
from mineassist_backend.rag import KnowledgeRetriever, load_documents
from mineassist_backend.response import generate_response
from tests.fixtures import player_context

NOTE = "소리 블록은 신호를 받거나 클릭하면 소리를 낸다. 클릭할 때마다 음 높이가 바뀌고 아래 블록 종류에 따라 악기가 달라진다."


def plan(*rows):
    return json.dumps({"sentences": [{"text": text, "evidence": evidence, "source": source} for text, evidence, source in rows]}, ensure_ascii=False)



# These tests fake a model that answers the cited format; pick is the default since round 5.
_CITED = mock.patch.dict(os.environ, {"MINEASSIST_ANSWER_FORMAT": "cited"})


def setUpModule() -> None:
    _CITED.start()


def tearDownModule() -> None:
    _CITED.stop()

class VerifyCitedTest(unittest.TestCase):
    def test_sentence_with_a_real_quote_is_kept(self) -> None:
        answer, removed, citations = verify_cited(plan(("소리 블록은 클릭할 때마다 음 높이가 바뀝니다.", "클릭할 때마다 음 높이가 바뀌고", "wiki_note_block")), {"wiki_note_block": NOTE})
        self.assertEqual("소리 블록은 클릭할 때마다 음 높이가 바뀝니다.", answer)
        self.assertEqual([], removed)
        self.assertEqual("wiki_note_block", citations[0]["source"])

    def test_quote_matching_ignores_spacing_and_punctuation_but_not_words(self) -> None:
        kept, _, _ = verify_cited(plan(("음이 바뀝니다", "클릭할때마다  음 높이가 바뀌고.", "x")), {"wiki_note_block": NOTE})
        self.assertEqual("음이 바뀝니다.", kept)
        _, removed, _ = verify_cited(plan(("음이 바뀝니다.", "클릭하면 음 높이가 바뀐다", "wiki_note_block")), {"wiki_note_block": NOTE})
        self.assertEqual(["cite:quote_not_found"], removed[0]["checks"])

    def test_quote_with_a_few_corrupted_characters_still_counts(self) -> None:
        # 8B copied "신호" as "신号" in JSON mode (tools regression run, 2026-11-21).
        source = "가루 한 칸을 지날 때마다 신호 세기가 1씩 줄어 최대 세기 15의 신호도 15칸 정도 지나면 끊긴다."
        kept, removed, _ = verify_cited(plan(("가루는 15칸 정도 지나면 신호가 끊깁니다.", "최대 세기 15의 신号도 15칸 정도 지나면 끊긴다.", "rs")), {"rs": source})
        self.assertEqual([], removed)
        _, removed, _ = verify_cited(plan(("팬텀은 3일 안 자면 나타납니다.", "팬텀과 휴식", "wiki_phantom_rest")), {"wiki_phantom_rest": "팬텀과 휴식 팬텀은 3일 넘게 자지 않으면 나타난다."})
        self.assertEqual(["cite:quote_not_found"], removed[0]["checks"])

    def test_reversed_direction_is_removed(self) -> None:
        # 8B answer on 2026-11-21 (fresh-note-block): the document says the block BELOW sets the instrument.
        _, removed, _ = verify_cited(plan(("소리 블록 위에 있는 블록 종류에 따라 악기가 정해집니다.", "아래 블록 종류에 따라 악기가 달라진다", "wiki_note_block")), {"wiki_note_block": NOTE})
        self.assertEqual(["cite:flipped:아래→위"], removed[0]["checks"])
        self.assertEqual([], flipped_words("위험한 아래쪽 동굴", "아래 블록"))
        self.assertEqual([], flipped_words("위치를 확인하세요", "아래 블록"))

    def test_number_absent_from_the_evidence_is_removed(self) -> None:
        _, removed, _ = verify_cited(plan(("클릭하면 음 높이가 25단계로 바뀝니다.", "클릭할 때마다 음 높이가 바뀌고", "wiki_note_block")), {"wiki_note_block": NOTE})
        self.assertEqual(["cite:number:25"], removed[0]["checks"])

    def test_invalid_json_is_a_generation_failure(self) -> None:
        for raw in ("소리 블록은...", "{}", json.dumps({"sentences": []})):
            with self.assertRaises(LLMUnavailableError):
                verify_cited(raw, {"a": NOTE})

    def test_schema_requires_quote_and_source(self) -> None:
        self.assertEqual(["text", "evidence", "source"], CITED_SCHEMA["properties"]["sentences"]["items"]["required"])


class CitedResponseTest(unittest.TestCase):
    def setUp(self) -> None:
        self.retriever = KnowledgeRetriever(load_documents())

    def request(self, question):
        return parse_request({"schemaVersion": 2, "mode": "basic", "question": question, "player": player_context(), "structure": None})

    def provider(self, build):
        class Provider:
            calls = []
            def generate(self, system_prompt, user_prompt):
                raise AssertionError("cited format must use structured generation")
            def generate_structured(self, system_prompt, user_prompt, schema, *, timeout_seconds=None):
                Provider.calls.append(system_prompt)
                return build(json.loads(user_prompt))
        return Provider()

    def test_only_verified_sentences_reach_the_player(self) -> None:
        def build(prompt):
            knowledge = prompt["knowledge"][0]
            quote = knowledge["text"][:30]
            return plan(("근거가 있는 문장입니다.", quote, knowledge["id"]), ("기억으로 만든 문장입니다.", "어디에도 없는 원문입니다", knowledge["id"]))
        provider = self.provider(build)
        response = generate_response(self.request("팬텀은 왜 나와?"), self.retriever, provider, llm_enabled=True)
        self.assertEqual("generated", response.llm_status)
        self.assertIn("근거가 있는 문장이에요.", response.answer)
        self.assertNotIn("기억으로 만든", response.answer)
        self.assertIn("evidence", provider.calls[0])
        payload = response.to_dict()["answerChecks"]
        self.assertEqual(["cite:quote_not_found"], payload["removedSentences"][0]["checks"])
        self.assertEqual(1, len(payload["citations"]))
        self.assertTrue(any("확인되지 않는 문장" in value for value in response.limitations))

    def test_no_verified_sentence_falls_back_to_knowledge(self) -> None:
        provider = self.provider(lambda prompt: plan(("지어낸 문장입니다.", "어디에도 없는 원문입니다", "x")))
        response = generate_response(self.request("팬텀은 왜 나와?"), self.retriever, provider, llm_enabled=True)
        self.assertEqual("unavailable", response.llm_status)
        self.assertNotIn("지어낸 문장", response.answer)
        self.assertNotIn("citations", response.to_dict().get("answerChecks", {}))

    def test_free_format_can_still_be_selected(self) -> None:
        class Provider:
            def generate(self, system_prompt, user_prompt):
                return "팬텀은 오래 자지 않으면 나타납니다."
            def generate_structured(self, *args, **kwargs):
                raise AssertionError("free format must not ask for JSON")
        with mock.patch.dict(os.environ, {"MINEASSIST_ANSWER_FORMAT": "free"}):
            response = generate_response(self.request("팬텀은 왜 나와?"), self.retriever, Provider(), llm_enabled=True)
        self.assertIn("팬텀은 오래 자지 않으면", response.answer)


if __name__ == "__main__":
    unittest.main()
