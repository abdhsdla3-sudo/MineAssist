"""Retrieval and routing fixes from the 2026-12-06 community set (docs/knowledge/COMMUNITY_HELDOUT_2026-12-06.md)."""
import unittest

from mineassist_backend.korean import normalize_question
from mineassist_backend.rag import KnowledgeRetriever, load_documents, retrieve_for_player
from mineassist_backend.router import route_question


class GluedWordTests(unittest.TestCase):
    def test_material_and_enchantment_are_split_from_the_item(self):
        self.assertEqual(normalize_question("철주괴 요구갯수"), "철 주괴 요구갯수")
        self.assertEqual(normalize_question("수선곡괭이는"), "수선 곡괭이는")
        self.assertEqual(normalize_question("금지된 구역"), "금지된 구역")


class RouteTests(unittest.TestCase):
    def test_furnace_as_experience_source_is_not_a_machine(self):
        self.assertEqual(route_question("수선곡괭이는 들고있어야 내구도 회복댐? 화로아이템으로 경험치수령할때 바꿔줘야대?").mode, "basic")

    def test_villager_breeding_factory_is_not_item_transport(self):
        self.assertEqual(route_question("주민이 번식을 안함 유튜브 보고 똑같이 만든 공장인데 음식은 충분히 줌").mode, "basic")

    def test_furnace_with_hopper_stays_engineering(self):
        self.assertEqual(route_question("화로에 호퍼 연결했는데 경험치가 안 쌓여요").mode, "engineering")


class TwoWordKeywordTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.retriever = KnowledgeRetriever(load_documents())

    def ids(self, question):
        return [hit.document.document_id for hit in retrieve_for_player(self.retriever, question, "minecraft:overworld")]

    def test_words_apart_in_a_post_still_name_the_subject(self):
        self.assertEqual(self.ids("주민이 교배를 하다가 마지막에 느낌표가 나오더니 실패를 합니다")[0], "wiki_villager_breeding")
        self.assertEqual(self.ids("초록색 옷을 입은 주민은 직업을 가질 수 없나요?")[0], "wiki_villager_use")

    def test_one_word_of_the_pair_is_not_enough(self):
        self.assertNotIn("wiki_villager_breeding", self.ids("소는 어떻게 교배해?"))

    def test_glued_ingot_finds_trade_demand(self):
        self.assertIn("wiki_trade_demand", self.ids("대장장이들 철주괴 요구갯수 왜 자꾸 늘어나는거임?"))

    def test_sinking_in_snow(self):
        self.assertEqual(self.ids("눈 덮인 산을 지나는데 아래로 빠지더니 얼음하트로 바뀌어요")[0], "wiki_powder_snow")



class PickRelevanceTests(unittest.TestCase):
    def test_version_label_does_not_hide_the_fact(self):
        from mineassist_backend.pick import candidate_sentences
        documents = {document.document_id: document for document in load_documents()}

        class Hit:
            document = documents["wiki_iron_farm"]
        texts = [item["text"] for item in candidate_sentences([Hit()])]
        self.assertTrue(any(text.startswith("철 농장은 주민이 철 골렘을 소환") for text in texts))



class PickRelevanceTests(unittest.TestCase):
    def test_version_label_does_not_hide_the_fact(self):
        from mineassist_backend.pick import candidate_sentences
        documents = {document.document_id: document for document in load_documents()}

        class Hit:
            document = documents["wiki_iron_farm"]
        texts = [item["text"] for item in candidate_sentences([Hit()])]
        self.assertTrue(any(text.startswith("철 농장은 주민이 철 골렘을 소환") for text in texts))


if __name__ == "__main__":
    unittest.main()
