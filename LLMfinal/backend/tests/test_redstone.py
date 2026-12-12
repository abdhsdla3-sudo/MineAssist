from __future__ import annotations

from copy import deepcopy
import json
import unittest

from mineassist_backend.llm import DisabledProvider
from mineassist_backend.parser import RequestValidationError, parse_request
from mineassist_backend.rag import KnowledgeRetriever, load_documents
from mineassist_backend.redstone import assess_redstone
from mineassist_backend.response import build_prompt, generate_response
from tests.fixtures import redstone_request


class RedstoneLearningTest(unittest.TestCase):
    def test_or_goal_with_and_observations_explains_specific_mismatches(self) -> None:
        request = parse_request(redstone_request())
        result = assess_redstone(request)
        self.assertEqual(2, result["mismatchCount"])
        self.assertTrue(result["complete"])
        self.assertEqual(["AND"], result["matchesObservedTruthTable"])
        response = generate_response(request, KnowledgeRetriever(load_documents()), DisabledProvider())
        self.assertEqual("logic_mismatch", response.cause)
        self.assertEqual((request.redstone.output,), response.targets)
        self.assertIn("예상 1, 실제 0", response.answer)
        self.assertTrue(any(hit.document.document_id == "redstone_or" for hit in response.sources))

    def test_complete_match_and_partial_observations_are_distinct(self) -> None:
        request = redstone_request(outputs=(False, True, True, True))
        self.assertTrue(assess_redstone(parse_request(request))["complete"])
        request["redstone"]["observations"] = request["redstone"]["observations"][:1]
        response = generate_response(parse_request(request), KnowledgeRetriever(load_documents()), DisabledProvider())
        self.assertEqual("logic_incomplete", response.cause)
        self.assertIn("관측이 부족", response.answer)
        self.assertIn("A=0 B=1", response.suggestions[0])
        self.assertEqual((), response.targets)

    def test_not_checks_two_inputs_without_b(self) -> None:
        result = assess_redstone(parse_request(redstone_request("NOT", (True, False))))
        self.assertEqual(0, result["mismatchCount"])
        self.assertTrue(result["complete"])
        self.assertEqual(["NOT"], result["matchesObservedTruthTable"])

    def test_parser_rejects_inconsistent_or_unbounded_lesson_data(self) -> None:
        original = redstone_request()
        mutations = [
            lambda request: request["redstone"].update(goal={}),
            lambda request: request["redstone"].update(inputA={"x": 90, "y": 0, "z": 0}),
            lambda request: request["redstone"].update(inputB=request["redstone"]["inputA"]),
            lambda request: request["redstone"]["observations"].append(request["redstone"]["observations"][0]),
            lambda request: request["redstone"]["observations"][0].update(output=1),
            lambda request: request["structure"].update(omittedBlockCount=1),
        ]
        for mutate in mutations:
            request = deepcopy(original)
            mutate(request)
            with self.subTest(request=request), self.assertRaises(RequestValidationError):
                parse_request(request)

    def test_model_receives_measured_logic_and_component_states(self) -> None:
        request = parse_request(redstone_request())
        prompt = json.loads(build_prompt(request, (), ()))
        self.assertEqual("OR", prompt["redstoneAssessment"]["goal"])
        self.assertEqual(3, len(prompt["redstoneComponents"]))
        self.assertEqual(2, prompt["redstoneAssessment"]["mismatchCount"])

    def test_routing_supports_beginner_lever_and_lamp_questions(self) -> None:
        from mineassist_backend.router import route_question
        for question in ("레버를 껐는데 램프가 켜져", "중계기 방향", "Explain this AND gate"):
            self.assertEqual("engineering", route_question(question).mode)

    def test_nonexistent_component_repair_is_rejected_without_losing_observation(self) -> None:
        class InventedPartProvider:
            def generate(self, system_prompt, user_prompt):
                return "중계기 방향을 확인하고 뒤집으세요."
        request = parse_request(redstone_request())
        response = generate_response(request, KnowledgeRetriever(load_documents()), InventedPartProvider(), llm_enabled=True)
        self.assertEqual("unavailable", response.llm_status)
        self.assertIn("예상 1, 실제 0", response.answer)
        self.assertEqual((request.redstone.output,), response.targets)
        self.assertTrue(any("확인 검사" in text for text in response.limitations))
