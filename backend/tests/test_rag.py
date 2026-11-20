from __future__ import annotations

from dataclasses import replace
import unittest
import json
from tempfile import TemporaryDirectory
from pathlib import Path

from mineassist_backend.rag import KnowledgeRetriever, load_documents, retrieval_query, retrieve_for_player


class RetrievalTest(unittest.TestCase):
    def test_wiki_survival_and_redstone_knowledge_has_attributed_sources(self) -> None:
        for question, category, expected in (("지옥에서 물 양동이가 안 놓여", "basic", "wiki_nether_water"),
                                              ("엔드에서 침대로 자도 돼?", "basic", "wiki_end_bed"),
                                              ("엔드 차원문에 엔더의 눈을 넣어야 해?", "basic", "wiki_end_portal"),
                                              ("중계기 방향이 반대야", "engineering", "wiki_redstone_repeater_direction"),
                                              ("리스폰 정박기 충전", "basic", "wiki_nether_anchor")):
            with self.subTest(question=question):
                hit = self.retriever.retrieve(question, category)[0]
                self.assertEqual(expected, hit.document.document_id)
                self.assertEqual("CC BY-NC-SA 3.0", hit.to_dict()["license"])
                self.assertGreater(hit.to_dict()["revision"], 0)
                self.assertIn("minecraft.wiki", hit.document.source)

    def test_game_logic_knowledge_is_retrievable_with_current_version_facts(self) -> None:
        for question, category, expected in (("스폰 청크에 농장 지으면 계속 돌아가?", "basic", "wiki_chunk_loading"),
                                              ("몬스터가 생성되는 밝기 조건이 뭐야?", "basic", "wiki_mob_spawning"),
                                              ("땅에 떨어진 아이템은 언제 사라져?", "basic", "wiki_item_entity"),
                                              ("레드스톤 틱이 뭐야?", "engineering", "wiki_redstone_tick_power"),
                                              ("피스톤 준연결 때문에 혼자 켜져", "engineering", "wiki_quasi_connectivity"),
                                              ("t 플립플롭 만들고 싶어", "engineering", "wiki_memory_circuit")):
            with self.subTest(question=question):
                hits = (retrieve_for_player(self.retriever, question, "minecraft:overworld") if category == "basic"
                        else self.retriever.retrieve(question, category))
                self.assertIn(expected, [hit.document.document_id for hit in hits])
        chunk = next(doc for doc in self.documents if doc.document_id == "wiki_chunk_loading")
        # Spawn chunks were removed in Java 1.21.9; the summary must not repeat the old always-loaded advice.
        self.assertIn("1.21.9", chunk.text)
        self.assertIn("제거", chunk.text)
        spawning = next(doc for doc in self.documents if doc.document_id == "wiki_mob_spawning")
        self.assertIn("블록 밝기가 0", spawning.text)

    def test_expanded_wiki_is_retrievable_and_links_to_recorded_revisions(self) -> None:
        manifest = json.loads((Path(__file__).resolve().parents[2] / "sources/wiki-import.json").read_text(encoding="utf-8"))
        revisions = {(page["source"], page["revision"]) for page in manifest["pages"]}
        active = {row["id"] for row in manifest["active_summaries"]}
        for question, category, expected in (("엘리트라 활공 방법", "basic", "wiki_elytra_use"),
                                              ("물약 양조 시작", "basic", "wiki_brewing_use"),
                                              ("구리 전구가 안 꺼져", "engineering", "wiki_copper_bulb_use"),
                                              ("관측기 감지면", "engineering", "wiki_observer_use")):
            with self.subTest(question=question):
                doc = self.retriever.retrieve(question, category)[0].document
                self.assertEqual(expected, doc.document_id)
                self.assertIn((doc.source, doc.revision), revisions)
        wiki = [doc for doc in self.documents if doc.document_id.startswith("wiki_")]
        self.assertEqual(active, {doc.document_id for doc in wiki})
        self.assertTrue(all((doc.source, doc.revision) in revisions for doc in wiki))

    def test_nether_fortress_phrase_shadows_the_stronghold_keyword(self) -> None:
        nether = [hit.document.document_id for hit in retrieve_for_player(self.retriever, "네더 요새는 어떻게 찾아?", "minecraft:the_nether")]
        self.assertIn("wiki_fortress_use", nether)
        self.assertNotIn("wiki_stronghold_find", nether)
        overworld = [hit.document.document_id for hit in retrieve_for_player(self.retriever, "요새는 어떻게 찾아?", "minecraft:overworld")]
        self.assertEqual("wiki_stronghold_find", overworld[0])

    def test_live_play_questions_reach_specific_evidence(self) -> None:
        # Questions whose live answers were wrong or skipped on 2026-11-20.
        armor = {hit.document.document_id for hit in retrieve_for_player(self.retriever, "철 갑옷 만드는 법", "minecraft:overworld")}
        self.assertEqual({"game_recipe_iron_helmet", "game_recipe_iron_chestplate", "game_recipe_iron_leggings", "game_recipe_iron_boots"}, armor)
        for question, dimension, expected in (("네더 차원문 만드는 법", "overworld", "wiki_nether_portal"),
                                              ("차원문이 꺼졌는데 어떻게 돌아가?", "the_nether", "wiki_nether_portal"),
                                              ("엔드 크리스탈 부수는 법", "the_end", "wiki_end_dragon"),
                                              ("드래곤 잡고 집에 어떻게 가?", "the_end", "wiki_end_return"),
                                              ("깊은 어둠에서 워든 나오면 어떻게 해?", "overworld", "wiki_cave_warden"),
                                              ("용암을 만나면 어떻게 해야 돼?", "overworld", "wiki_cave_lava")):
            with self.subTest(question=question):
                hits = retrieve_for_player(self.retriever, question, "minecraft:" + dimension)
                self.assertIn(expected, [hit.document.document_id for hit in hits])
        for question, expected in (("레드스톤 틱이 뭐야?", "wiki_redstone_tick_power"), ("호퍼로 아이템 분류기 만드는 법", "wiki_item_sorter"),
                                   ("레드스톤 AND 게이트 어떻게 만들어?", "wiki_logic_gates")):
            with self.subTest(question=question):
                hits = self.retriever.retrieve(question, "engineering")
                self.assertEqual(expected, hits[0].document.document_id)
                if "호퍼" not in question:
                    self.assertFalse(any(hit.document.mechanic.startswith("hopper") for hit in hits))

    def test_wiki_attribution_rejects_incomplete_or_invalid_metadata(self) -> None:
        row = json.loads((Path(__file__).resolve().parents[2] / "knowledge/wiki_basic.json").read_text(encoding="utf-8"))[0]
        for patch in ({"license": "unknown"}, {"revision": True}, {"attribution": ""}, {"revision": -1}):
            with self.subTest(patch=patch), TemporaryDirectory() as directory:
                (Path(directory) / "wiki.json").write_text(json.dumps([{**row, **patch}]), encoding="utf-8")
                with self.assertRaises(ValueError):
                    load_documents(Path(directory))

    def setUp(self) -> None:
        self.documents = load_documents()
        self.retriever = KnowledgeRetriever(self.documents)

    def test_barrel_retrieves_versioned_engineering_source(self) -> None:
        hits = self.retriever.retrieve("통으로 아이템이 안 들어가 barrel", "engineering")
        self.assertEqual("engineering_barrel_storage", hits[0].document.document_id)
        self.assertEqual("1.21.10", hits[0].document.minecraft_version)
        self.assertTrue(hits[0].document.source.endswith("block-week--barrel"))

    def test_cooking_device_knowledge_is_specific(self) -> None:
        for question, expected in (("훈연기 smoker", "smoker_input"), ("용광로 blasting", "blast_furnace_input")):
            with self.subTest(question=question):
                hits = self.retriever.retrieve(question, "engineering")
                self.assertEqual(expected, hits[0].document.mechanic)
                self.assertEqual("1.21.10", hits[0].document.minecraft_version)

    def test_korean_with_particles(self) -> None:
        hits = self.retriever.retrieve("횃불을 만드는 데 목탄도 돼?", "basic")
        self.assertEqual("basic_torch", hits[0].document.document_id)
        self.assertEqual(2, hits[0].score)

    def test_survival_question(self) -> None:
        hits = self.retriever.retrieve("나 지금 광질 가도 돼?", "basic")
        self.assertEqual("basic_survival", hits[0].document.document_id)

    def test_unknown_question_has_no_invented_source(self) -> None:
        self.assertEqual((), self.retriever.retrieve("존재하지않는보라은하장치 작동 원리?", "basic"))

    def test_edition_version_category_are_exact_filters(self) -> None:
        document = next(doc for doc in self.documents if doc.document_id == "basic_torch")
        retriever = KnowledgeRetriever((replace(document, edition="bedrock"), replace(document, minecraft_version="1.20"), replace(document, category="engineering")))
        self.assertEqual((), retriever.retrieve("횃불", "basic"))

    def test_english_word_boundaries(self) -> None:
        self.assertEqual((), self.retriever.retrieve("lightingness craftingness foodstuff", "basic"))
        self.assertTrue(self.retriever.retrieve("CRAFT with planks", "basic")[0].document.mechanic.startswith("recipe_"))

    def test_stable_order_and_limit(self) -> None:
        self.assertEqual(self.retriever.retrieve("횃불 광질 제작", "basic"), self.retriever.retrieve("횃불 광질 제작", "basic"))
        self.assertEqual(1, len(self.retriever.retrieve("횃불 광질 제작", "basic", limit=1)))
        with self.assertRaises(ValueError):
            self.retriever.retrieve("횃불", "basic", limit=0)

    def test_engineering_lock_rule_retrieves_grounded_mechanic(self) -> None:
        query = retrieval_query("왜 멈췄어?", ("HOPPER_LOCKED",))
        hits = self.retriever.retrieve(query, "engineering")
        self.assertEqual("hopper_lock", hits[0].document.mechanic)
        self.assertTrue(hits[0].document.source.startswith("https://www.minecraft.net/"))

    def test_engineering_does_not_use_basic_documents(self) -> None:
        self.assertEqual((), self.retriever.retrieve("작업대", "engineering"))
        self.assertEqual("furnace_fuel", self.retriever.retrieve("화로에 연료가 없어", "engineering")[0].document.mechanic)

    def test_loader_rejects_unsafe_or_oversized_metadata(self) -> None:
        document = self.documents[0]
        row = {"id": document.document_id, "title": document.title, "edition": document.edition, "minecraft_version": document.minecraft_version,
               "category": document.category, "mechanic": document.mechanic, "source": document.source, "verified_on": document.verified_on,
               "text": document.text, "keywords": list(document.keywords)}
        for replacement in ({"title": "x" * 201}, {"text": "x" * 1601}, {"source": "file:///C:/secret"}, {"source": "https://user@example.com"},
                            {"verified_on": "2026-99-99"}, {"verified_on": "20260101"}, {"text": "§색상"}, {"title": "줄\n제목"},
                            {"keywords": ["x"] * 65}, {"keywords": ["\x00"]}, {"edition": "unknown"}, {"category": "unknown"}):
            with self.subTest(replacement=replacement), TemporaryDirectory() as directory:
                path = Path(directory)
                (path / "test.json").write_text(json.dumps([{**row, **replacement}], ensure_ascii=False), encoding="utf-8")
                with self.assertRaises(ValueError):
                    load_documents(path)

    def test_loader_preserves_utf8_and_rejects_duplicate_ids(self) -> None:
        document = self.documents[0]
        row = {"id": document.document_id, "title": document.title, "edition": document.edition, "minecraft_version": document.minecraft_version,
               "category": document.category, "mechanic": document.mechanic, "source": document.source, "verified_on": document.verified_on,
               "text": document.text, "keywords": list(document.keywords)}
        with TemporaryDirectory() as directory:
            path = Path(directory)
            (path / "test.json").write_text(json.dumps([row], ensure_ascii=False), encoding="utf-8")
            self.assertEqual(document, load_documents(path)[0])
            (path / "duplicate.json").write_text(json.dumps([row], ensure_ascii=False), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_documents(path)


if __name__ == "__main__":
    unittest.main()
