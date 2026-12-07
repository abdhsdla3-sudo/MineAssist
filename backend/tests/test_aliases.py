from __future__ import annotations

import unittest

from mineassist_backend.korean import normalize_question
from mineassist_backend.rag import KnowledgeRetriever, load_documents, retrieve_for_player


class AliasRetrievalTest(unittest.TestCase):
    """Round 5 questions that found no knowledge at all, whatever the answer format (PICK_2026-11-25.md)."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.documents = load_documents()
        cls.retriever = KnowledgeRetriever(cls.documents)

    def first(self, question: str) -> str | None:
        hits = retrieve_for_player(self.retriever, question, "minecraft:overworld")
        return hits[0].document.document_id if hits else None

    def test_round5_misses_now_find_their_documents(self) -> None:
        cases = {
            "용암에 빠지면 어떻게 해야 해?": "wiki_cave_lava",
            "위치는 어떻게 상대해?": "wiki_witch_combat",
            "당근은 어떻게 심어?": "wiki_crop_farming",
            "인챈트 테이블은 어떻게 만들어?": "game_recipe_enchanting_table",
            "대저택 위험한 이유": "wiki_mansion_exploration",
            "드래곤 잡는 법": "wiki_end_dragon",
        }
        self.assertEqual(cases, {question: self.first(question) for question in cases})

    def test_witch_alias_only_applies_to_fighting(self) -> None:
        self.assertEqual("마녀 잡는 법", normalize_question("위치 잡는 법"))
        self.assertEqual("요새 위치는 어떻게 알아내?", normalize_question("요새 위치는 어떻게 알아내?"))

    def test_pick_prompt_shows_the_resolved_question_only_when_an_alias_applied(self) -> None:
        import json
        from mineassist_backend.pick import pick_prompt
        shown = json.loads(pick_prompt(json.dumps({"question": "위치는 어떻게 상대해?", "knowledge": []}), []))
        self.assertEqual("마녀는 어떻게 상대해?", shown["questionMeaning"])
        self.assertNotIn("questionMeaning", json.loads(pick_prompt(json.dumps({"question": "마녀는 어떻게 상대해?"}), [])))

    def test_sculk_sensor_says_wool_blocks_vibrations(self) -> None:
        text = next(doc.text for doc in self.documents if doc.document_id == "wiki_sculk_sensor")
        self.assertIn("양털 블록은 진동이 지나가지 못하게 막고", text)
        self.assertNotIn("진동을 막거나 만들지 않는다", text)


if __name__ == "__main__":
    unittest.main()
