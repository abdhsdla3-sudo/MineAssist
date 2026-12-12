from __future__ import annotations

import unittest

from mineassist_backend.graph import build_structure_graph
from mineassist_backend.llm import DisabledProvider
from mineassist_backend.parser import RequestValidationError, parse_request
from mineassist_backend.rag import KnowledgeRetriever, load_documents
from mineassist_backend.response import generate_response
from mineassist_backend.router import route_question
from mineassist_backend.rules import analyze_request
from tests.fixtures import dispensing_flow_request, item


class DispensingContainerTest(unittest.TestCase):
    def test_each_device_has_its_own_entity_and_nine_container_slots(self) -> None:
        for role in ("DROPPER", "DISPENSER"):
            with self.subTest(role=role):
                block = parse_request(dispensing_flow_request(role)).structure.blocks[1]
                self.assertEqual(f"minecraft:{role.lower()}", block.block_entity.entity_type)
                self.assertEqual(9, block.block_entity.inventory.size)
                self.assertEqual(9, len(block.block_entity.inventory.occupied_slots))

    def test_mismatched_size_entity_and_slot_role_are_rejected(self) -> None:
        for role in ("DROPPER", "DISPENSER"):
            for field in ("size", "type", "section"):
                with self.subTest(role=role, field=field), self.assertRaises(RequestValidationError):
                    raw = dispensing_flow_request(role)
                    entity = raw["structure"]["structureBlocks"][1]["blockEntity"]
                    if field == "size":
                        entity["inventory"][field] = 27
                    elif field == "type":
                        entity[field] = "minecraft:dispenser" if role == "DROPPER" else "minecraft:dropper"
                    else:
                        entity["inventory"]["occupiedSlots"][0][field] = "output"
                    parse_request(raw)

    def test_device_facing_and_triggered_state_do_not_invent_own_transfer_edges(self) -> None:
        for role in ("DROPPER", "DISPENSER"):
            for facing in ("up", "down", "east", "west", "north", "south"):
                with self.subTest(role=role, facing=facing):
                    raw = dispensing_flow_request(role)
                    raw["structure"]["structureBlocks"][1]["state"]["properties"].update(facing=facing, triggered="true")
                    request = parse_request(raw)
                    self.assertEqual(["HOPPER_PUSH"], [edge.edge_type for edge in build_structure_graph(request.structure).edges])
                    finding, = analyze_request(request).findings
                    self.assertEqual("OUTPUT_BLOCKED", finding.code)
                    self.assertEqual(63, finding.targets[0].y)

    def test_hopper_can_pull_from_device_into_full_hopper(self) -> None:
        for role in ("DROPPER", "DISPENSER"):
            with self.subTest(role=role):
                raw = dispensing_flow_request(role, above=True)
                raw["structure"]["structureBlocks"][0]["blockEntity"]["inventory"]["occupiedSlots"] = [
                    {"slot": slot, "section": "container", "item": item(count=64)} for slot in range(5)
                ]
                finding, = analyze_request(parse_request(raw)).findings
                self.assertEqual("HOPPER_PULL", finding.evidence["edgeType"])
                self.assertEqual(64, finding.targets[0].y)

    def test_partial_or_unconnected_devices_are_not_reported_as_blocked(self) -> None:
        for role in ("DROPPER", "DISPENSER"):
            for unconnected in (False, True):
                with self.subTest(role=role, unconnected=unconnected):
                    raw = dispensing_flow_request(role, full=unconnected)
                    if unconnected:
                        raw["structure"]["structureBlocks"].pop(0)
                    self.assertEqual((), analyze_request(parse_request(raw)).findings)

    def test_router_knowledge_and_response_state_the_limited_scope(self) -> None:
        retriever = KnowledgeRetriever(load_documents())
        for question in ("공급기가 안 채워져", "발사기 확인", "드로퍼 확인", "디스펜서 확인", "dropper stuck", "dispenser full"):
            with self.subTest(question=question):
                self.assertEqual("engineering", route_question(question).mode)
        self.assertEqual("basic", route_question("발사기 제작법").mode)
        for role, query in (("DROPPER", "공급기 dropper"), ("DISPENSER", "발사기 dispenser")):
            with self.subTest(role=role):
                self.assertEqual(f"engineering_{role.lower()}_storage", retriever.retrieve(query, "engineering")[0].document.document_id)
                response = generate_response(parse_request(dispensing_flow_request(role)), retriever, DisabledProvider())
                self.assertTrue(any("발사 동작·신호 펄스" in line for line in response.limitations))
                self.assertLessEqual(len(response.limitations), 8)
                self.assertEqual("output_blocked", response.cause)
