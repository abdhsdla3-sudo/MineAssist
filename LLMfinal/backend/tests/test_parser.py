from __future__ import annotations

import unittest

from mineassist_backend.parser import RequestValidationError, parse_request
from tests.fixtures import engineering_request, automatic_smelter_request, barrel_flow_request, player_context, item


class ParserTest(unittest.TestCase):
    def test_barrel_inventory_requires_27_container_slots(self) -> None:
        raw = barrel_flow_request()
        parsed = parse_request(raw)
        self.assertEqual("BARREL", parsed.structure.blocks[1].role)
        self.assertEqual(27, parsed.structure.blocks[1].block_entity.inventory.size)
        for field, invalid in (("size", 54), ("section", "input"), ("blockId", "minecraft:ender_chest")):
            with self.subTest(field=field), self.assertRaises(RequestValidationError):
                raw = barrel_flow_request()
                barrel = raw["structure"]["structureBlocks"][1]
                if field == "size":
                    barrel["blockEntity"]["inventory"]["size"] = invalid
                elif field == "section":
                    barrel["blockEntity"]["inventory"]["occupiedSlots"][0]["section"] = invalid
                else:
                    barrel["state"]["blockId"] = invalid
                parse_request(raw)

    def test_recipe_observation_requires_boolean_and_furnace(self) -> None:
        for invalid in (1, "true", [], {}):
            raw = automatic_smelter_request()
            raw["structure"]["structureBlocks"][2]["blockEntity"]["inputHasSmeltingRecipe"] = invalid
            with self.subTest(invalid=invalid), self.assertRaises(RequestValidationError):
                parse_request(raw)
        raw = engineering_request()
        raw["structure"]["structureBlocks"][0]["blockEntity"]["inputHasSmeltingRecipe"] = True
        with self.assertRaises(RequestValidationError):
            parse_request(raw)

    def test_snapshot_mappings_cannot_be_mutated(self) -> None:
        raw = engineering_request()
        parsed = parse_request(raw)
        with self.assertRaises(TypeError):
            parsed.structure.blocks[0].properties["enabled"] = "false"
        with self.assertRaises(TypeError):
            parsed.player.equipment["head"] = parsed.player.main_hand
        raw["structure"]["structureBlocks"][0]["state"]["properties"]["enabled"] = "false"
        self.assertEqual("true", parsed.structure.blocks[0].properties["enabled"])

    def test_duplicate_and_invalid_player_inventory_rejected(self) -> None:
        for slots in (
            [{"slot": 0, "section": "hotbar", "item": item()}] * 2,
            [{"slot": 36, "section": "main", "item": item()}],
            [{"slot": 0, "section": "fuel", "item": item()}],
        ):
            raw = engineering_request()
            raw["player"]["inventory"] = slots
            with self.subTest(slots=slots), self.assertRaises(RequestValidationError):
                parse_request(raw)

    def test_invalid_player_statistics_rejected(self) -> None:
        for field, value in (("health", -1), ("health", 21), ("maxHealth", 0), ("hunger", 21), ("saturation", -1), ("x", 10 ** 1000)):
            raw = engineering_request()
            raw["player"][field] = value
            with self.subTest(field=field), self.assertRaises(RequestValidationError):
                parse_request(raw)

    def test_role_inventory_contract_rejected(self) -> None:
        raw = engineering_request()
        raw["structure"]["structureBlocks"][0]["blockEntity"]["inventory"]["size"] = 27
        with self.assertRaises(RequestValidationError):
            parse_request(raw)
        raw = engineering_request()
        raw["structure"]["structureBlocks"][0]["state"]["properties"]["facing"] = "up"
        with self.assertRaises(RequestValidationError):
            parse_request(raw)

    def test_non_object_structure_block_rejected(self) -> None:
        for value in (0.5, None, "block", [], 1):
            raw = engineering_request()
            raw["structure"]["structureBlocks"][0] = value
            with self.subTest(value=value), self.assertRaises(RequestValidationError):
                parse_request(raw)

    def test_basic_rejects_structure_and_oversized_question(self) -> None:
        raw = engineering_request()
        raw["mode"] = "basic"
        with self.assertRaises(RequestValidationError):
            parse_request(raw)
        raw = engineering_request()
        raw["question"] = "x" * 501
        with self.assertRaises(RequestValidationError):
            parse_request(raw)

    def test_duplicate_block_positions_are_rejected(self) -> None:
        request = engineering_request()
        request["structure"]["structureBlocks"] *= 2
        with self.assertRaisesRegex(RequestValidationError, "duplicate block position"):
            parse_request(request)

    def test_nonfinite_player_coordinates_are_rejected(self) -> None:
        request = engineering_request()
        request["player"]["x"] = float("nan")
        with self.assertRaisesRegex(RequestValidationError, "finite number"):
            parse_request(request)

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

    def test_schema_v1_remains_readable_without_max_stack_size(self) -> None:
        player = player_context()
        player["mainHand"].pop("maxStackSize")
        player["offHand"].pop("maxStackSize")
        for item_value in player["equipment"].values():
            item_value.pop("maxStackSize")
        parsed = parse_request(
            {
                "schemaVersion": 1,
                "mode": "basic",
                "question": "이전 버전 요청",
                "player": player,
                "structure": None,
            }
        )
        self.assertIsNone(parsed.player.main_hand.max_stack_size)

    def test_schema_v2_requires_max_stack_size(self) -> None:
        request = engineering_request()
        request["player"]["mainHand"].pop("maxStackSize")
        with self.assertRaisesRegex(RequestValidationError, "maxStackSize: missing"):
            parse_request(request)

    def test_rejects_out_of_range_container_slot(self) -> None:
        request = engineering_request()
        inventory = request["structure"]["structureBlocks"][0]["blockEntity"]["inventory"]
        inventory["occupiedSlots"] = [
            {"slot": 5, "section": "container", "item": {**request["player"]["mainHand"], "count": 1}}
        ]
        with self.assertRaisesRegex(RequestValidationError, "outside container size"):
            parse_request(request)
