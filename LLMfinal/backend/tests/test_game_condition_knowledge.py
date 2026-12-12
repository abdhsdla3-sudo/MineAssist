from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import zipfile

from mineassist_backend.knowledge_intent import BULK_MECHANICS
from mineassist_backend.rag import KnowledgeRetriever, load_documents, retrieve_for_player
from mineassist_backend.router import route_question
from tests.test_distribution import ROOT, load_tool


class GameConditionKnowledgeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.documents = load_documents()
        cls.by_id = {doc.document_id: doc for doc in cls.documents}
        cls.retriever = KnowledgeRetriever(cls.documents)

    def evidence(self, identifier):
        text = self.by_id[identifier].text
        return json.loads(text[text.index('{'):])

    def test_creeper_music_disc_condition_does_not_leak_into_gunpowder_pool(self):
        music = self.evidence('game_loot_condition_entities_creeper_1_0')
        ordinary = self.evidence('game_loot_condition_entities_creeper_0_0')
        self.assertEqual('attacker', music['poolConditions'][0]['entity'])
        self.assertEqual('#minecraft:skeletons', music['poolConditions'][0]['predicate']['type'])
        self.assertEqual('minecraft:creeper_drop_music_discs', music['entry']['name'])
        self.assertEqual('minecraft:gunpowder', ordinary['entry']['name'])
        self.assertNotIn('#minecraft:skeletons', json.dumps(ordinary['poolConditions']))
        hits = retrieve_for_player(self.retriever, '크리퍼가 음반을 드롭하려면?', 'minecraft:overworld')
        self.assertEqual('game_loot_condition_entities_creeper_1_0', hits[0].document.document_id)

    def test_glass_requires_silk_touch_and_loot_owner_beats_unrelated_chest(self):
        glass = self.evidence('game_loot_condition_blocks_glass_0_0')
        self.assertIn('minecraft:silk_touch', json.dumps(glass['poolConditions']))
        hits = retrieve_for_player(self.retriever, '네더 요새 상자 전리품 뭐 나와?', 'minecraft:the_nether')
        self.assertIn('game_loot_candidates_chests_nether_bridge_0', [hit.document.document_id for hit in hits])
        self.assertTrue(all('chests/nether_bridge' in hit.document.resource for hit in hits if hit.document.mechanic in BULK_MECHANICS))

    def test_copper_tools_are_not_treated_as_iron_tier(self):
        diamond = self.by_id['game_harvest_diamond_ore'].text
        iron = self.by_id['game_harvest_iron_ore'].text
        self.assertNotIn('구리 곡괭이', diamond)
        self.assertNotIn('금 곡괭이', diamond)
        self.assertIn('구리 곡괭이', iron)
        self.assertIn('철 곡괭이', diamond)

    def test_bulk_evidence_stays_lexical_when_hybrid_index_is_enabled(self):
        class Vectors:
            def embed(self, texts, *, timeout_seconds=2):
                return ((1.0, 0.0),) * len(texts)
        retriever = KnowledgeRetriever(self.documents, Vectors())
        self.assertTrue(retriever.vectors)
        self.assertTrue(all(doc.mechanic not in BULK_MECHANICS for doc in retriever.semantic_documents))
        hits = retriever.retrieve('유리 부수면 왜 안 나와?', 'basic')
        self.assertTrue(any(hit.document.mechanic in BULK_MECHANICS and hit.method == 'lexical' for hit in hits))
        self.assertTrue(all(doc.document_id not in retriever.vectors for doc in self.documents if doc.mechanic in BULK_MECHANICS))

    def test_intent_keeps_ore_harvesting_separate_from_circuit_and_mining_fatigue(self):
        for question, expected in [('레드스톤 광석은 어떤 도구로 캐?', 'basic'), ('레드스톤 채굴기 회로 만들기', 'engineering'), ('호퍼로 전리품 운반이 안 돼', 'engineering')]:
            self.assertEqual(expected, route_question(question).mode)
        hits = retrieve_for_player(self.retriever, '바다 유적에서 채굴 피로가 계속 생겨', 'minecraft:overworld')
        self.assertEqual('wiki_monument_fatigue', hits[0].document.document_id)
        for question, expected in [('대나무 옆에 물 필요해?', 'wiki_bamboo_growth'), ('나침반이 내 침대를 가리켜?', 'wiki_compass_spawn'), ('낚시 보물이 작은 웅덩이에서도 나와?', 'wiki_fishing_treasure')]:
            self.assertIn(expected, [hit.document.document_id for hit in retrieve_for_player(self.retriever, question, 'minecraft:overworld')])

    def test_builder_refuses_wrong_version_before_writing_any_output(self):
        tool = load_tool('game_conditions_test', ROOT / 'tools/build_game_condition_knowledge.py')
        with TemporaryDirectory() as temp:
            directory = Path(temp)
            jar = directory / 'wrong.jar'
            with zipfile.ZipFile(jar, 'w') as archive:
                archive.writestr('version.json', '{"id":"1.20.1"}')
            with self.assertRaisesRegex(ValueError, 'version mismatch'):
                tool.build(jar, directory / 'absent-index', directory, directory / 'output', directory / 'manifest', ROOT / 'sources/game-subject-aliases.json')
            self.assertFalse((directory / 'output').exists())
            self.assertFalse((directory / 'manifest').exists())

    def test_oversized_conditions_are_logged_and_not_partially_registered(self):
        manifest = json.loads((ROOT / 'sources/game-conditions-1.21.10.json').read_text(encoding='utf-8'))
        self.assertTrue(manifest['skipped'])
        for skipped in manifest['skipped']:
            self.assertNotIn('game_' + skipped['key'], self.by_id)
        self.assertEqual(sum(manifest['counts'].values()), sum(doc.mechanic in BULK_MECHANICS for doc in self.documents))

    def test_coverage_catalog_and_legacy_review_reference_available_knowledge(self):
        tool = load_tool('coverage_test', ROOT / 'tools/audit_knowledge_coverage.py')
        catalog = json.loads((ROOT / 'sources/knowledge-coverage.json').read_text(encoding='utf-8'))
        report = tool.audit(catalog)
        missing = [case['question'] for case in report['results'] if not case['covered']]
        self.assertEqual([], missing)
        review = json.loads((ROOT / 'sources/version-compatibility.json').read_text(encoding='utf-8'))
        self.assertEqual('1.21.10', review['target_version'])
        for row in review['compatible_concepts'] + review['changed_details']:
            for identifier in row.get('knowledge_ids', []):
                self.assertIn(identifier, self.by_id)
