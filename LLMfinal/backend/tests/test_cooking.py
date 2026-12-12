from __future__ import annotations

import unittest

from mineassist_backend.parser import RequestValidationError, parse_request
from mineassist_backend.rules import analyze_request
from tests.fixtures import cooking_request, item


class CookingDevicesTest(unittest.TestCase):
    def test_each_cooking_device_uses_observed_recipe_and_lit_state(self) -> None:
        for role, recipe_type in (("FURNACE", "smelting"), ("BLAST_FURNACE", "blasting"), ("SMOKER", "smoking")):
            for recipe in (None, True, False):
                for lit in (False, True):
                    with self.subTest(role=role, recipe=recipe, lit=lit):
                        parsed = parse_request(cooking_request(role, recipe=recipe, lit=lit))
                        findings = analyze_request(parsed).findings
                        expected = ["INVALID_SMELTING_INPUT"] if recipe is False else [] if lit else ["NO_FUEL"]
                        self.assertEqual(expected, [finding.code for finding in findings])
                        if findings:
                            self.assertEqual(recipe_type, findings[0].evidence["recipeType"])
                            self.assertIs(recipe, findings[0].evidence["inputHasCookingRecipe"])

    def test_no_input_and_fuel_present_do_not_report_missing_fuel(self) -> None:
        for role in ("FURNACE", "BLAST_FURNACE", "SMOKER"):
            for slots in ([], [
                {"slot": 0, "section": "input", "item": item()},
                {"slot": 1, "section": "fuel", "item": item("minecraft:coal")},
            ]):
                with self.subTest(role=role, slots=slots):
                    raw = cooking_request(role)
                    raw["structure"]["structureBlocks"][2]["blockEntity"]["inventory"]["occupiedSlots"] = slots
                    self.assertEqual((), analyze_request(parse_request(raw)).findings)

    def test_cooking_destinations_do_not_use_generic_full_container_rule(self) -> None:
        for role in ("BLAST_FURNACE", "SMOKER"):
            with self.subTest(role=role):
                raw = cooking_request(role, lit=True)
                hopper = raw["structure"]["structureBlocks"][1]
                hopper["blockEntity"]["inventory"]["occupiedSlots"] = [{"slot": 0, "section": "container", "item": item()}]
                raw["structure"]["structureBlocks"][2]["blockEntity"]["inventory"]["occupiedSlots"] = [
                    {"slot": index, "section": section, "item": item(count=64)}
                    for index, section in enumerate(("input", "fuel", "output"))
                ]
                self.assertEqual((), analyze_request(parse_request(raw)).findings)

    def test_hopper_pulls_only_cooking_output_not_input_or_fuel(self) -> None:
        for role in ("BLAST_FURNACE", "SMOKER"):
            for index, section in enumerate(("input", "fuel", "output")):
                with self.subTest(role=role, section=section):
                    raw = cooking_request(role, lit=True)
                    raw["structure"]["structureBlocks"][2]["blockEntity"]["inventory"]["occupiedSlots"] = [
                        {"slot": index, "section": section, "item": item()}
                    ]
                    raw["structure"]["structureBlocks"][3]["blockEntity"]["inventory"]["occupiedSlots"] = [
                        {"slot": slot, "section": "container", "item": item(count=64)} for slot in range(5)
                    ]
                    blocked = [finding for finding in analyze_request(parse_request(raw)).findings if finding.code == "OUTPUT_BLOCKED"]
                    self.assertEqual(1 if section == "output" else 0, len(blocked))

    def test_recipe_field_types_conflicts_and_entity_mismatches_are_rejected(self) -> None:
        for value in (1, "false", [], {}):
            raw = cooking_request("SMOKER")
            raw["structure"]["structureBlocks"][2]["blockEntity"]["inputHasCookingRecipe"] = value
            with self.subTest(value=value), self.assertRaises(RequestValidationError):
                parse_request(raw)
        for role in ("FURNACE", "BLAST_FURNACE", "SMOKER"):
            raw = cooking_request(role)
            raw["structure"]["structureBlocks"][2]["blockEntity"]["inputHasSmeltingRecipe"] = False
            with self.subTest(role=role), self.assertRaises(RequestValidationError):
                parse_request(raw)
        raw = cooking_request("SMOKER")
        raw["structure"]["structureBlocks"][2]["blockEntity"]["type"] = "minecraft:blast_furnace"
        with self.assertRaisesRegex(RequestValidationError, "block entity type"):
            parse_request(raw)

    def test_legacy_smelting_observation_remains_readable(self) -> None:
        raw = cooking_request("FURNACE")
        entity = raw["structure"]["structureBlocks"][2]["blockEntity"]
        entity.pop("inputHasCookingRecipe")
        entity["inputHasSmeltingRecipe"] = False
        self.assertFalse(parse_request(raw).structure.blocks[2].block_entity.input_has_recipe)
        self.assertEqual("INVALID_SMELTING_INPUT", analyze_request(parse_request(raw)).findings[0].code)


if __name__ == "__main__":
    unittest.main()
