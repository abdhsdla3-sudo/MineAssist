from __future__ import annotations

from copy import deepcopy
import unittest

from mineassist_backend.parser import parse_request, RequestValidationError
from mineassist_backend.redstone_evidence import local_evidence
from mineassist_backend.response import build_prompt
from tests.fixtures import redstone_request


def probe(position=(1, 4, 1), block_id="minecraft:air"):
    return {"position": dict(zip(("x", "y", "z"), position)), "blockId": block_id, "conductor": False, "neighborSignal": 0}


def wire():
    return {"role": "REDSTONE_WIRE", "position": {"x": 1, "y": 4, "z": 0},
            "state": {"blockId": "minecraft:redstone_wire", "properties": {"power": "0"}}, "blockEntity": None}


class LocalRedstoneEvidenceTest(unittest.TestCase):
    def test_air_gap_requires_an_explicit_observation_not_a_missing_component(self):
        raw = redstone_request()
        raw["structure"]["structureBlocks"].append(wire())
        self.assertEqual([], local_evidence(parse_request(raw))["observedAirGaps"])
        raw["redstone"]["probes"] = [probe()]
        evidence = local_evidence(parse_request(raw))
        self.assertEqual({"x": 1, "y": 4, "z": 1}, evidence["observedAirGaps"][0]["airPosition"])
        self.assertIn("hypothesis", evidence["observedAirGaps"][0]["meaning"])
        raw["redstone"]["probes"][0]["blockId"] = "minecraft:stone"
        self.assertEqual([], local_evidence(parse_request(raw))["observedAirGaps"])

    def test_diode_facing_is_input_direction_in_all_four_rotations(self):
        for facing, offset in {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}.items():
            raw = redstone_request()
            raw["structure"]["structureBlocks"].append({"role": "REPEATER", "position": {"x": 0, "y": 4, "z": 2},
                "state": {"blockId": "minecraft:repeater", "properties": {"facing": facing, "powered": "false", "locked": "false", "delay": "1"}}, "blockEntity": None})
            with self.subTest(facing=facing):
                port = local_evidence(parse_request(raw))["ports"][0]
                self.assertEqual({"x": offset[0], "y": 4, "z": 2 + offset[1]}, port["inputPosition"])
                self.assertEqual({"x": -offset[0], "y": 4, "z": 2 - offset[1]}, port["outputPosition"])
                self.assertNotIn("inputCell", port)

    def test_invalid_or_conflicting_probes_are_rejected(self):
        mutations = [lambda r: r["redstone"].update(probes=[probe()] * 449),
                     lambda r: r["redstone"].update(probes=[probe(), probe()]),
                     lambda r: r["redstone"]["probes"][0].update(neighborSignal=True),
                     lambda r: r["redstone"]["probes"][0].update(neighborSignal=16),
                     lambda r: r["redstone"]["probes"][0].update(blockId="invalid id"),
                     lambda r: r["redstone"]["probes"][0].update(position={"x": 99, "y": 4, "z": 1}),
                     lambda r: r["redstone"].update(probes=[probe((0, 4, 0))])]
        for mutate in mutations:
            raw = redstone_request(); raw["redstone"]["probes"] = [probe()]
            mutate(raw)
            with self.subTest(raw=raw), self.assertRaises(RequestValidationError):
                parse_request(raw)

    def test_prompt_contains_measured_evidence_and_legacy_requests_still_work(self):
        import json
        raw = redstone_request()
        raw["redstone"]["probes"] = [probe((1, 4, 2), "minecraft:redstone_lamp") | {"neighborSignal": 12}]
        context = json.loads(build_prompt(parse_request(raw), (), ()))
        self.assertEqual(12, context["redstoneEvidence"]["outputNeighborSignal"])
        self.assertEqual(0, local_evidence(parse_request(redstone_request()))["probeCount"])

    def test_model_cannot_reverse_a_repeater_already_outputting_directly_to_the_lamp(self):
        import json
        from mineassist_backend.reasoning import validate_reasoning, ReasoningValidationError
        from tests.test_reasoning import plan
        raw = redstone_request()
        raw["structure"]["structureBlocks"].append({"role": "REPEATER", "position": {"x": 0, "y": 4, "z": 2},
            "state": {"blockId": "minecraft:repeater", "properties": {"facing": "west", "powered": "false", "locked": "false", "delay": "1"}}, "blockEntity": None})
        raw["redstone"]["probes"] = [probe((-1, 4, 2)), probe((1, 4, 2), "minecraft:redstone_lamp")]
        value = plan()
        value["hypotheses"][0].update(components=[3], cause="중계기 방향이 잘못 설정되어 신호가 전달되지 않습니다.")
        with self.assertRaises(ReasoningValidationError):
            validate_reasoning(json.dumps(value), parse_request(raw))
        raw["structure"]["structureBlocks"][-1]["state"]["properties"]["facing"] = "east"
        self.assertEqual(value, validate_reasoning(json.dumps(value), parse_request(raw)))
        value["hypotheses"][0]["components"] = [2]
        with self.assertRaisesRegex(ReasoningValidationError, "component kind"):
            validate_reasoning(json.dumps(value), parse_request(raw))

    def test_observation_notes_survive_model_failure(self):
        from mineassist_backend.response import generate_response
        from mineassist_backend.rag import KnowledgeRetriever, load_documents
        from mineassist_backend.llm import DisabledProvider
        raw = redstone_request()
        raw["structure"]["structureBlocks"].append({"role": "REPEATER", "position": {"x": 0, "y": 4, "z": 2},
            "state": {"blockId": "minecraft:repeater", "properties": {"facing": "west", "powered": "false", "locked": "false", "delay": "1"}}, "blockEntity": None})
        raw["redstone"]["probes"] = [probe((-1, 4, 2))]
        result = generate_response(parse_request(raw), KnowledgeRetriever(load_documents()), DisabledProvider())
        self.assertIn("입력 인접 칸 (-1, 4, 2)은 minecraft:air", result.answer)


if __name__ == "__main__":
    unittest.main()
