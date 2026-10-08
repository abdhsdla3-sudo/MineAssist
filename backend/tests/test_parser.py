from __future__ import annotations

import unittest

from mineassist_backend.parser import RequestValidationError, parse_request
from tests.fixtures import engineering_request, player_context


class ParserTest(unittest.TestCase):
    def test_parses_engineering_context(self) -> None:
        parsed = parse_request(engineering_request())
        self.assertEqual("engineering", parsed.mode)
        self.assertEqual("minecraft:overworld", parsed.player.dimension)
        self.assertIsNotNone(parsed.structure)
        self.assertEqual("minecraft:hopper", parsed.structure.target.block_id)
        self.assertEqual("true", parsed.structure.blocks[0].properties["enabled"])
        self.assertEqual(5, parsed.structure.blocks[0].block_entity.inventory.size)

    def test_accepts_basic_without_structure(self) -> None:
        parsed = parse_request(
            {
                "schemaVersion": 1,
                "mode": "basic",
                "question": "광질 준비됐어?",
                "player": player_context(),
                "structure": None,
            }
        )
        self.assertIsNone(parsed.structure)

    def test_rejects_engineering_without_structure(self) -> None:
        request = engineering_request()
        request["structure"] = None
        with self.assertRaisesRegex(RequestValidationError, "required for engineering"):
            parse_request(request)

    def test_rejects_unsupported_schema(self) -> None:
        request = engineering_request()
        request["schemaVersion"] = 99
        with self.assertRaisesRegex(RequestValidationError, "unsupported version"):
            parse_request(request)

    def test_rejects_out_of_range_container_slot(self) -> None:
        request = engineering_request()
        inventory = request["structure"]["structureBlocks"][0]["blockEntity"]["inventory"]
        inventory["occupiedSlots"] = [
            {"slot": 5, "section": "container", "item": {**request["player"]["mainHand"], "count": 1}}
        ]
        with self.assertRaisesRegex(RequestValidationError, "outside container size"):
            parse_request(request)
