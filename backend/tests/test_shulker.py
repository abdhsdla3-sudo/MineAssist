from __future__ import annotations

import unittest

from mineassist_backend.graph import build_structure_graph
from mineassist_backend.llm import DisabledProvider
from mineassist_backend.models import SHULKER_BOX_IDS
from mineassist_backend.parser import RequestValidationError, parse_request
from mineassist_backend.rag import KnowledgeRetriever, load_documents
from mineassist_backend.response import generate_response
from mineassist_backend.router import route_question
from mineassist_backend.rules import analyze_request
from tests.fixtures import item, shulker_flow_request


class ShulkerTest(unittest.TestCase):
    def test_all_17_variants_have_one_entity_type_and_27_slots(self) -> None:
        self.assertEqual(17, len(SHULKER_BOX_IDS))
        for block_id in SHULKER_BOX_IDS:
            with self.subTest(block_id=block_id):
                box = parse_request(shulker_flow_request(block_id=block_id)).structure.blocks[1]
                self.assertEqual("minecraft:shulker_box", box.block_entity.entity_type)
                self.assertEqual(27, box.block_entity.inventory.size)

    def test_invalid_id_entity_size_and_sections_are_rejected(self) -> None:
        for field, value in (("blockId", "minecraft:rainbow_shulker_box"), ("blockId", "custom:red_shulker_box"),
                             ("type", "minecraft:red_shulker_box"), ("size", 54), ("section", "input")):
            with self.subTest(field=field, value=value), self.assertRaises(RequestValidationError):
                raw = shulker_flow_request()
                box = raw["structure"]["structureBlocks"][1]
                if field == "blockId":
                    box["state"][field] = value
                elif field == "type":
                    box["blockEntity"][field] = value
                elif field == "size":
                    box["blockEntity"]["inventory"][field] = value
                else:
                    box["blockEntity"]["inventory"]["occupiedSlots"][0][field] = value
                parse_request(raw)

    def test_push_pull_and_full_destination_use_hopper_direction_not_lid(self) -> None:
        for above, edge_type in ((False, "HOPPER_PUSH"), (True, "HOPPER_PULL")):
            for facing in ("up", "down", "east", "west", "north", "south"):
                with self.subTest(above=above, facing=facing):
                    raw = shulker_flow_request(above=above)
                    raw["structure"]["structureBlocks"][1]["state"]["properties"]["facing"] = facing
                    if above:
                        raw["structure"]["structureBlocks"][0]["blockEntity"]["inventory"]["occupiedSlots"] = [
                            {"slot": slot, "section": "container", "item": item(count=64)} for slot in range(5)
                        ]
                    request = parse_request(raw)
                    self.assertEqual(edge_type, build_structure_graph(request.structure).edges[0].edge_type)
                    finding = analyze_request(request).findings[0]
                    self.assertEqual("OUTPUT_BLOCKED", finding.code)
                    self.assertEqual(edge_type, finding.evidence["edgeType"])

    def test_partial_box_is_not_reported_full(self) -> None:
        self.assertEqual((), analyze_request(parse_request(shulker_flow_request(full=False))).findings)

    def test_nesting_warning_covers_all_variants_without_claiming_other_items_blocked(self) -> None:
        for item_id in SHULKER_BOX_IDS:
            with self.subTest(item_id=item_id):
                raw = shulker_flow_request(full=False)
                inventory = raw["structure"]["structureBlocks"][0]["blockEntity"]["inventory"]
                inventory["occupiedSlots"].append({"slot": 1, "section": "container", "item": item(item_id, max_stack_size=1)})
                finding, = analyze_request(parse_request(raw)).findings
                self.assertEqual("SHULKER_NESTING_REJECTED", finding.code)
                self.assertEqual("warning", finding.severity)
                self.assertEqual([1], finding.evidence["rejectedSlots"])
                self.assertEqual(63, finding.targets[0].y)

    def test_locked_hopper_does_not_attempt_nesting(self) -> None:
        raw = shulker_flow_request(full=False)
        hopper = raw["structure"]["structureBlocks"][0]
        hopper["state"]["properties"]["enabled"] = "false"
        hopper["blockEntity"]["inventory"]["occupiedSlots"][0]["item"] = item("minecraft:shulker_box", max_stack_size=1)
        self.assertEqual(["HOPPER_LOCKED"], [finding.code for finding in analyze_request(parse_request(raw)).findings])

    def test_unknown_hopper_state_does_not_confirm_nesting_attempt(self) -> None:
        raw = shulker_flow_request(full=False)
        hopper = raw["structure"]["structureBlocks"][0]
        del hopper["state"]["properties"]["enabled"]
        hopper["blockEntity"]["inventory"]["occupiedSlots"][0]["item"] = item("minecraft:shulker_box", max_stack_size=1)
        self.assertEqual((), analyze_request(parse_request(raw)).findings)

    def test_shulker_item_already_in_hopper_is_not_a_pull_nesting_issue(self) -> None:
        raw = shulker_flow_request(above=True, full=False)
        raw["structure"]["structureBlocks"][0]["blockEntity"]["inventory"]["occupiedSlots"][0]["item"] = item("minecraft:shulker_box", max_stack_size=1)
        self.assertEqual((), analyze_request(parse_request(raw)).findings)

    def test_router_and_versioned_knowledge(self) -> None:
        retriever = KnowledgeRetriever(load_documents())
        for question in ("셜커 상자가 안 채워져", "셜커상자 확인", "shulker box stuck", "SHULKER_BOX", "shulker-box is full"):
            with self.subTest(question=question):
                self.assertEqual("engineering", route_question(question).mode)
        self.assertEqual("basic", route_question("셜커 상자 제작법").mode)
        hit = retriever.retrieve("셜커 상자 shulker", "engineering")[0]
        self.assertEqual("engineering_shulker_storage", hit.document.document_id)
        self.assertEqual("1.21.10", hit.document.minecraft_version)

    def test_nesting_response_keeps_grounded_target_and_advice(self) -> None:
        raw = shulker_flow_request(full=False)
        raw["structure"]["structureBlocks"][0]["blockEntity"]["inventory"]["occupiedSlots"][0]["item"] = item("minecraft:blue_shulker_box", max_stack_size=1)
        response = generate_response(parse_request(raw), KnowledgeRetriever(load_documents()), DisabledProvider())
        self.assertEqual("shulker_nesting_rejected", response.cause)
        self.assertIn("다른 셜커 상자 안에 들어가지 않아요", response.answer)
        self.assertIn("다른 아이템", response.suggestions[0])
        self.assertEqual(63, response.targets[0].y)
