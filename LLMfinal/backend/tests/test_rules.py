from __future__ import annotations

import unittest
from copy import deepcopy

from mineassist_backend.parser import parse_request
from mineassist_backend.rules import analyze_request
from tests.fixtures import automatic_smelter_request, barrel_flow_request, engineering_request, item


class RuleEngineTest(unittest.TestCase):
    def test_full_barrel_blocks_active_hopper_push(self) -> None:
        raw = barrel_flow_request()
        findings = analyze_request(parse_request(raw)).findings
        self.assertEqual(["OUTPUT_BLOCKED"], [finding.code for finding in findings])
        self.assertEqual("HOPPER_PUSH", findings[0].evidence["edgeType"])
        self.assertEqual(63, findings[0].targets[0].y)

    def test_barrel_partial_inventory_or_disabled_hopper_is_not_blocked(self) -> None:
        for full, enabled in ((False, "true"), (True, "false")):
            with self.subTest(full=full, enabled=enabled):
                raw = barrel_flow_request(full=full)
                raw["structure"]["structureBlocks"][0]["state"]["properties"]["enabled"] = enabled
                self.assertNotIn("OUTPUT_BLOCKED", self._codes(analyze_request(parse_request(raw))))

    def test_hopper_can_pull_barrel_output_into_full_hopper(self) -> None:
        raw = barrel_flow_request(above=True)
        raw["structure"]["structureBlocks"][0]["blockEntity"]["inventory"]["occupiedSlots"] = [
            {"slot": index, "section": "container", "item": item(count=64)} for index in range(5)
        ]
        findings = analyze_request(parse_request(raw)).findings
        self.assertEqual(["OUTPUT_BLOCKED"], [finding.code for finding in findings])
        self.assertEqual("HOPPER_PULL", findings[0].evidence["edgeType"])
        self.assertEqual(64, findings[0].targets[0].y)

    def test_invalid_smelting_input_is_not_reported_as_missing_fuel(self) -> None:
        request = automatic_smelter_request()
        furnace = request["structure"]["structureBlocks"][2]
        furnace["state"]["properties"]["lit"] = "false"
        furnace["blockEntity"]["inputHasSmeltingRecipe"] = False
        furnace["blockEntity"]["inventory"]["occupiedSlots"] = [{"slot": 0, "section": "input", "item": item("minecraft:dirt")}]
        codes = self._codes(analyze_request(parse_request(request)))
        self.assertIn("INVALID_SMELTING_INPUT", codes)
        self.assertNotIn("NO_FUEL", codes)

    def test_recipe_exists_does_not_mean_furnace_can_complete_smelting(self) -> None:
        request = automatic_smelter_request()
        furnace = request["structure"]["structureBlocks"][2]
        furnace["state"]["properties"]["lit"] = "false"
        furnace["blockEntity"]["inputHasSmeltingRecipe"] = True
        furnace["blockEntity"]["inventory"]["occupiedSlots"] = [{"slot": 0, "section": "input", "item": item("minecraft:cobblestone")}]
        findings = analyze_request(parse_request(request)).findings
        self.assertIn("NO_FUEL", self._codes(analyze_request(parse_request(request))))
        self.assertTrue(next(finding for finding in findings if finding.code == "NO_FUEL").evidence["inputHasSmeltingRecipe"])

    def test_enabled_hopper_can_pull_from_locked_hopper(self) -> None:
        request = engineering_request()
        upper = request["structure"]["structureBlocks"][0]
        lower = deepcopy(upper)
        lower["position"]["y"] -= 1
        upper["state"]["properties"]["enabled"] = "false"
        upper["blockEntity"]["inventory"]["occupiedSlots"] = [{"slot": 0, "section": "container", "item": item()}]
        lower["blockEntity"]["inventory"]["occupiedSlots"] = [{"slot": index, "section": "container", "item": item(count=64)} for index in range(5)]
        request["structure"]["structureBlocks"].append(lower)
        findings = analyze_request(parse_request(request)).findings
        blocked = [finding for finding in findings if finding.code == "OUTPUT_BLOCKED"]
        self.assertEqual(1, len(blocked))
        self.assertEqual("HOPPER_PULL", blocked[0].evidence["edgeType"])

    def test_missing_chest_type_is_not_assumed_single(self) -> None:
        request = automatic_smelter_request()
        hopper = request["structure"]["structureBlocks"][3]
        chest = request["structure"]["structureBlocks"][4]
        chest["state"]["properties"].pop("type")
        hopper["blockEntity"]["inventory"]["occupiedSlots"] = [{"slot": 0, "section": "container", "item": item()}]
        chest["blockEntity"]["inventory"]["occupiedSlots"] = [{"slot": index, "section": "container", "item": item(count=64)} for index in range(27)]
        self.assertNotIn("OUTPUT_BLOCKED", self._codes(analyze_request(parse_request(request))))

    def test_missing_lit_state_is_not_assumed_false(self) -> None:
        request = automatic_smelter_request()
        furnace = request["structure"]["structureBlocks"][2]
        furnace["blockEntity"]["inventory"]["occupiedSlots"] = [
            {"slot": 0, "section": "input", "item": item("minecraft:raw_iron")}
        ]
        self.assertNotIn("NO_FUEL", self._codes(analyze_request(parse_request(request))))

    def test_double_chest_half_does_not_prove_blocked_output(self) -> None:
        request = automatic_smelter_request()
        hopper = request["structure"]["structureBlocks"][3]
        chest = request["structure"]["structureBlocks"][4]
        hopper["blockEntity"]["inventory"]["occupiedSlots"] = [
            {"slot": 0, "section": "container", "item": item()}
        ]
        chest["state"]["properties"]["type"] = "left"
        chest["blockEntity"]["inventory"]["occupiedSlots"] = [
            {"slot": slot, "section": "container", "item": item(count=64)}
            for slot in range(27)
        ]
        self.assertNotIn("OUTPUT_BLOCKED", self._codes(analyze_request(parse_request(request))))

    def test_hopper_locked(self) -> None:
        request = automatic_smelter_request()
        request["structure"]["structureBlocks"][1]["state"]["properties"]["enabled"] = "false"
        analysis = analyze_request(parse_request(request))
        self.assertIn("HOPPER_LOCKED", self._codes(analysis))

    def test_no_fuel(self) -> None:
        request = automatic_smelter_request()
        furnace = request["structure"]["structureBlocks"][2]
        furnace["state"]["properties"]["lit"] = "false"
        furnace["blockEntity"]["inventory"]["occupiedSlots"] = [
            {"slot": 0, "section": "input", "item": item("minecraft:raw_iron")}
        ]
        analysis = analyze_request(parse_request(request))
        self.assertIn("NO_FUEL", self._codes(analysis))

    def test_lit_furnace_does_not_report_no_fuel(self) -> None:
        request = automatic_smelter_request()
        furnace = request["structure"]["structureBlocks"][2]
        furnace["state"]["properties"]["lit"] = "true"
        furnace["blockEntity"]["inventory"]["occupiedSlots"] = [
            {"slot": 0, "section": "input", "item": item("minecraft:raw_iron")}
        ]
        analysis = analyze_request(parse_request(request))
        self.assertNotIn("NO_FUEL", self._codes(analysis))

    def test_output_blocked(self) -> None:
        request = automatic_smelter_request()
        output_hopper = request["structure"]["structureBlocks"][3]
        output_chest = request["structure"]["structureBlocks"][4]
        output_hopper["blockEntity"]["inventory"]["occupiedSlots"] = [
            {"slot": 0, "section": "container", "item": item(count=1)}
        ]
        output_chest["blockEntity"]["inventory"]["occupiedSlots"] = [
            {"slot": slot, "section": "container", "item": item(count=64)}
            for slot in range(output_chest["blockEntity"]["inventory"]["size"])
        ]
        analysis = analyze_request(parse_request(request))
        self.assertIn("OUTPUT_BLOCKED", self._codes(analysis))

    def test_partial_destination_does_not_report_output_blocked(self) -> None:
        request = automatic_smelter_request()
        output_hopper = request["structure"]["structureBlocks"][3]
        output_chest = request["structure"]["structureBlocks"][4]
        output_hopper["blockEntity"]["inventory"]["occupiedSlots"] = [
            {"slot": 0, "section": "container", "item": item(count=1)}
        ]
        output_chest["blockEntity"]["inventory"]["occupiedSlots"] = [
            {"slot": 0, "section": "container", "item": item(count=63)}
        ]
        analysis = analyze_request(parse_request(request))
        self.assertNotIn("OUTPUT_BLOCKED", self._codes(analysis))

    @staticmethod
    def _codes(analysis) -> set[str]:
        return {finding.code for finding in analysis.findings}
