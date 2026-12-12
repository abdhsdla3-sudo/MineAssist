"""Fixes from the held-out community questions (docs/knowledge/COMMUNITY_HELDOUT_2026-12-05.md)."""
import unittest

from mineassist_backend.pick import candidate_sentences
from mineassist_backend.rag import KnowledgeRetriever, load_documents, retrieve_for_player
from mineassist_backend.recipe_intent import is_recipe_question
from mineassist_backend.router import route_question


class _Hit:
    def __init__(self, document):
        self.document = document


class PickSentenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.documents = {document.document_id: document for document in load_documents()}

    def texts(self, document_id):
        return [item["text"] for item in candidate_sentences([_Hit(self.documents[document_id])])]

    def test_sentence_without_subject_names_the_mob(self):
        # Alone, "주민을 공격해 좀비 주민으로 만들 수 있다" read as advice to the player.
        self.assertIn("좀비는 주민을 공격해 좀비 주민으로 만들 수 있다.", self.texts("wiki_zombie_basic"))

    def test_but_sentence_stays_with_the_rule_it_qualifies(self):
        texts = self.texts("wiki_nether_piglin")
        self.assertFalse(any(text.startswith("하지만") for text in texts))
        self.assertTrue(any("먼저 공격하지 않는다. 하지만 근처에서" in text for text in texts))

    def test_player_instruction_gets_no_mob_subject(self):
        self.assertFalse(any(text.startswith("가디언은 수중 호흡") for text in self.texts("wiki_guardian_monument")))


class RouteTests(unittest.TestCase):
    def test_peaceful_is_not_a_furnace(self):
        self.assertEqual(route_question("난이도가 평화로움이면 엔더마이트가 안 나오나요?").mode, "basic")

    def test_iron_farm_slang_is_not_a_factory(self):
        self.assertEqual(route_question("철공장이랑 몇 블럭 떨어져서 몹타워 지으면 될까요").mode, "basic")

    def test_built_already_is_not_a_recipe_question(self):
        self.assertFalse(is_recipe_question("캠핑장 만들어서 강에 열대어 넣었는데 계속 죽어요"))
        self.assertTrue(is_recipe_question("상자 만들어 줘"))


class HeldoutRetrievalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.retriever = KnowledgeRetriever(load_documents())

    def first(self, question):
        hits = retrieve_for_player(self.retriever, question, "minecraft:overworld")
        return hits[0].document.document_id if hits else None

    def test_villager_breeding_is_not_animal_breeding(self):
        self.assertEqual(self.first("주민을 가둬두면 나머지 주민은 번식을 안하나요?"), "wiki_villager_breeding")

    def test_trade_price_rise(self):
        self.assertIn("wiki_trade_demand", [hit.document.document_id for hit in
                                            retrieve_for_player(self.retriever, "주민 거래 막대기 가격만 왜 비싸진거임", "minecraft:overworld")])

    def test_recipe_question_without_recipe_falls_back_to_guides(self):
        self.assertEqual(self.first("네더라이트 강화 형판이 어디서 나오는지와 조합법을 알려주세요"), "wiki_netherite_upgrade")

    def test_bed_explosion(self):
        self.assertEqual(self.first("지옥에서 침대 왜 터지는거임"), "wiki_nether_bed")


if __name__ == "__main__":
    unittest.main()
