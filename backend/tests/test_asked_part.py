import unittest

from mineassist_backend.knowledge_intent import asked_part, names_diamond
from mineassist_backend.rag import KnowledgeRetriever, load_documents, retrieve_for_player


class AskedPartTests(unittest.TestCase):
    def test_short_question_is_kept_whole(self):
        question = "돌을 부쉈더니 벌레가 나왔어. 뭐야?"
        self.assertEqual(asked_part(question), question)

    def test_long_post_keeps_only_the_asking_sentence(self):
        question = ("마인크래프트가 업데이트 되면서 땅이 더 깊어지고 철광석, 석탄 등이 나오는 좌표가 바뀌었잖아요. "
                    "다이아몬드나 레드스톤은 그냥 깊이 들어가면 찾을 수 있는데 철광석이 잘 안 찾아집니다. "
                    "철광석 잘 찾으려면 어떻게 해야할까요?")
        self.assertEqual(asked_part(question), "철광석 잘 찾으려면 어떻게 해야할까요?")

    def test_very_short_ask_keeps_the_sentence_before_it(self):
        question = ("어제부터 집 옆에 자동 사탕수수 농장을 만들고 있는데 피스톤이 사탕수수를 부수지 않고 그냥 멈춰 있어요. "
                    "뭐가 문제죠?")
        self.assertIn("피스톤", asked_part(question))


class NamesDiamondTests(unittest.TestCase):
    def test_tool_and_comparison_are_not_the_subject(self):
        self.assertFalse(names_diamond("다이아 곡괭이로 캐도 안 돼"))
        self.assertFalse(names_diamond("다이아처럼 분포도가 넓나요"))

    def test_diamond_itself_is_the_subject(self):
        self.assertTrue(names_diamond("다이아는 어디서 캐?"))


class AskedRetrievalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.retriever = KnowledgeRetriever(load_documents())

    def sources(self, question):
        return [hit.document.document_id for hit in retrieve_for_player(self.retriever, question, "minecraft:overworld")]

    def test_background_words_do_not_outrank_the_asked_subject(self):
        question = ("마인크래프트가 업데이트 되면서 땅이 더 깊어지고 철광석, 석탄 등이 나오는 좌표가 바뀌었잖아요. "
                    "다이아몬드나 레드스톤은 그냥 깊이 들어가면 찾을 수 있는데 철광석이 잘 안 찾아집니다. "
                    "하도 안 나와서 y 높은 산에 일자굴도 만들어 봤는데 너무 시간낭비고 잘 나오지도 않더라고요. "
                    "철광석 잘 찾으려면 어떻게 해야할까요?")
        self.assertEqual(self.sources(question)[0], "wiki_iron_mining")

    def test_diamond_location_keeps_mining_strategy_first(self):
        self.assertEqual(self.sources("다이아는 어디서 캐?")[0], "wiki_mining_strategy")

    def test_guide_naming_the_question_beats_loot_tables(self):
        question = ("싱글에서 사탕수수 농장에서 사탕수수 캐고있었는데 갑자기 뒤에서 크리퍼가 나왔습니다. "
                    "사탕수수가 설치된 흙에서도 몬스터 스폰이 되나요? 아니면 버그인가요?")
        self.assertEqual(self.sources(question)[0], "wiki_mob_spawning")


if __name__ == "__main__":
    unittest.main()
