from __future__ import annotations

import json
import os
import unittest
from unittest import mock

from mineassist_backend.parser import parse_request
from mineassist_backend.query_rewrite import rewrite_keywords
from mineassist_backend.rag import KnowledgeRetriever, load_documents
from mineassist_backend.response import generate_response
from tests.fixtures import player_context



# These tests fake a model that answers the cited format; pick is the default since round 5.
_CITED = mock.patch.dict(os.environ, {"MINEASSIST_ANSWER_FORMAT": "cited"})


def setUpModule() -> None:
    _CITED.start()


def tearDownModule() -> None:
    _CITED.stop()

class Provider:
    def __init__(self, keywords):
        self.keywords = keywords
        self.calls = []

    def generate(self, system_prompt, user_prompt):
        return "설명"

    def generate_structured(self, system_prompt, user_prompt, schema, *, timeout_seconds=None):
        self.calls.append(user_prompt)
        if "keywords" in schema["properties"]:
            return self.keywords if isinstance(self.keywords, str) else json.dumps({"keywords": self.keywords}, ensure_ascii=False)
        knowledge = json.loads(user_prompt)["knowledge"]
        return json.dumps({"sentences": [{"text": "근거 문장입니다.", "evidence": knowledge[0]["text"][:30], "source": knowledge[0]["id"]}]}, ensure_ascii=False)


class QueryRewriteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.retriever = KnowledgeRetriever(load_documents())

    def request(self, question):
        return parse_request({"schemaVersion": 2, "mode": "basic", "question": question, "player": player_context(), "structure": None})

    def test_only_names_the_knowledge_uses_are_kept(self) -> None:
        kept, proposed = rewrite_keywords(Provider(["팬텀", "드래곤 비늘 갑옷", "잠"]), "밤에 날아다니는 몹 뭐임", self.retriever)
        self.assertEqual(("팬텀",), kept)
        self.assertEqual(("팬텀", "드래곤 비늘 갑옷", "잠"), proposed)

    def test_off_by_default(self) -> None:
        provider = Provider(["팬텀"])
        with mock.patch.dict(os.environ, {"MINEASSIST_QUERY_REWRITE": "off"}):
            response = generate_response(self.request("밤에 날아다니는 몹 뭐임"), self.retriever, provider, llm_enabled=True)
        self.assertNotIn("queryRewrite", response.to_dict())
        self.assertFalse(any(call == "밤에 날아다니는 몹 뭐임" for call in provider.calls))

    def test_rewritten_names_reach_the_knowledge(self) -> None:
        with mock.patch.dict(os.environ, {"MINEASSIST_QUERY_REWRITE": "on"}):
            response = generate_response(self.request("밤에 날아다니는 몹 뭐임"), self.retriever, Provider(["팬텀"]), llm_enabled=True)
        self.assertEqual({"keywords": ["팬텀"], "proposed": ["팬텀"]}, response.to_dict()["queryRewrite"])
        self.assertIn("phantom", " ".join(hit.document.document_id for hit in response.sources))

    def test_default_retries_a_miss_using_model_keywords(self) -> None:
        provider = Provider(["팬텀"])
        with mock.patch.dict(os.environ, {"MINEASSIST_QUERY_REWRITE": "auto"}):
            response = generate_response(self.request("오래 깨어있었더니 날아다니는 녀석이 덤벼"), self.retriever, provider, llm_enabled=True)
        self.assertEqual(["팬텀"], response.to_dict()["queryRewrite"]["keywords"])
        self.assertTrue(any("phantom" in hit.document.document_id for hit in response.sources))

    def test_a_broken_rewrite_falls_back_to_the_original_question(self) -> None:
        with mock.patch.dict(os.environ, {"MINEASSIST_QUERY_REWRITE": "on"}):
            response = generate_response(self.request("팬텀은 왜 나와?"), self.retriever, Provider("not json"), llm_enabled=True)
        self.assertTrue(response.to_dict()["queryRewrite"]["failed"])
        self.assertTrue(response.sources)


if __name__ == "__main__":
    unittest.main()
