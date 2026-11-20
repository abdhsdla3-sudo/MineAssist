from __future__ import annotations

from copy import deepcopy
import json
import unittest

from mineassist_backend.intent import infer_goal
from mineassist_backend.parser import parse_request
from mineassist_backend.rag import KnowledgeRetriever, load_documents
from mineassist_backend.reasoning import ReasoningValidationError, validate_reasoning, render_reasoning
from mineassist_backend.response import generate_response
from tests.fixtures import redstone_request


def plan() -> dict:
    return {"explanation": "두 입력 중 하나만 켰을 때 기대한 출력이 나오지 않았습니다.",
            "hypotheses": [{"cause": "두 입력의 신호가 함께 필요한 경로로 연결됐을 가능성이 있습니다.",
                            "evidenceRows": [1, 2], "components": [0, 1, 2],
                            "alternative": "다른 외부 입력이나 보이지 않는 반전 단계가 영향을 줄 수도 있습니다.",
                            "test": {"action": "다른 조건을 유지하고 A만 켠 상태에서 램프까지의 경로를 따라 신호를 확인하세요.",
                                     "a": True, "b": False, "predictedOutput": False}}],
            "nextQuestion": "레버와 램프 사이 배선은 두 갈래인가요, 하나의 경로를 공유하나요?"}


class ReasoningTest(unittest.TestCase):
    def test_intrinsic_lamp_failure_and_repairs_of_a_matching_circuit_are_rejected(self) -> None:
        value = plan()
        value["explanation"] = "레드스톤 램프 자체가 고장났을 수 있습니다."
        with self.assertRaises(ReasoningValidationError):
            render_reasoning(value, parse_request(redstone_request()))
        value = plan()
        value["hypotheses"][0]["cause"] = "출력이 꺼진 것은 램프 자체의 문제일 수 있습니다."
        with self.assertRaises(ReasoningValidationError):
            render_reasoning(value, parse_request(redstone_request()))
        # An ungrounded side alternative is replaced instead of discarding the whole grounded diagnosis.
        value = plan()
        value["hypotheses"][0]["alternative"] = "램프가 고장남"
        rendered = render_reasoning(value, parse_request(redstone_request()))
        self.assertNotIn("고장", rendered)
        self.assertIn("관측 범위 밖", rendered)
        matching = parse_request(redstone_request(outputs=(False, True, True, True)))
        invalid = {"explanation": "출력이 맞지만 중계기가 잘못 설치되었을 수 있습니다.", "hypotheses": [], "nextQuestion": "중계기를 다시 설치해 주세요."}
        with self.assertRaises(ReasoningValidationError):
            render_reasoning(invalid, matching)
        valid = {**invalid, "explanation": "측정한 모든 조합이 일치하며 고장을 단정할 근거가 없습니다.", "nextQuestion": "관측 범위 밖 경로나 장시간 동작은 별도로 확인할 수 있습니다."}
        self.assertIn("일치", render_reasoning(valid, matching))

    def test_denying_a_fault_of_an_unobserved_torch_is_grounded(self) -> None:
        from mineassist_backend.redstone import explanation_is_grounded
        request = parse_request(redstone_request("NOT", (False, True)))
        self.assertTrue(explanation_is_grounded("반전 동작이 없음을 나타내며, 횃불 고장의 증거가 아닙니다.", request))
        self.assertFalse(explanation_is_grounded("횃불이 고장났습니다.", request))
        self.assertFalse(explanation_is_grounded("횃불 방향을 점검하세요.", request))

    def test_incomplete_measurement_never_claims_the_goal_is_met(self) -> None:
        # Seen in game: 0/2 NOT rows, yet the model copied "목표와 출력이 일치합니다".
        payload = redstone_request("NOT", ())
        payload["redstone"]["observations"] = []
        request = parse_request(payload)
        claim = {"explanation": "측정한 입력 조합에서 목표와 출력이 일치합니다.", "hypotheses": [], "nextQuestion": "다른 목표가 있나요?"}
        with self.assertRaises(ReasoningValidationError):
            render_reasoning(claim, request)
        honest = {**claim, "explanation": "아직 측정하지 않은 입력 조합이 있어 목표 동작 충족 여부를 판단할 수 없습니다."}
        self.assertIn("판단할 수 없습니다", render_reasoning(honest, request))

        class Provider:
            def generate_structured(self, system, user, schema, **kwargs):
                self.system = system
                return json.dumps(honest, ensure_ascii=False)
        provider = Provider()
        generate_response(request, KnowledgeRetriever(load_documents()), provider, llm_enabled=True)
        self.assertIn("INCOMPLETE", provider.system)
        self.assertNotIn("측정한 입력 조합에서 목표와 출력이 일치합니다", provider.system)

    def test_table_matching_another_gate_gets_an_aligned_example(self) -> None:
        # An AND goal that behaves like OR was rejected 1 in 3 live runs for blaming an unobserved torch.
        class Provider:
            def generate_structured(self, system, user, schema, **kwargs):
                self.system = system
                return json.dumps(plan(), ensure_ascii=False)
        for goal, outputs, observed in (("AND", (False, True, True, True), "OR"), ("OR", (False, False, False, True), "AND")):
            with self.subTest(goal=goal):
                provider = Provider()
                generate_response(parse_request(redstone_request(goal, outputs)), KnowledgeRetriever(load_documents()), provider, llm_enabled=True)
                self.assertIn(f"matches {observed}, not the goal {goal}", provider.system)
                example = json.loads(provider.system.split("aligned to these observations: ", 1)[1].split(" Hypotheses and predictions", 1)[0])
                self.assertEqual([1, 2], example["hypotheses"][0]["evidenceRows"])
                self.assertEqual(goal == "OR", example["hypotheses"][0]["test"]["predictedOutput"])

    def test_model_plan_renders_hypothesis_evidence_and_test_without_replacing_measurements(self) -> None:
        class Provider:
            def generate_structured(self, system, user, schema, **kwargs):
                return json.dumps(plan(), ensure_ascii=False)
        request = parse_request(redstone_request())
        response = generate_response(request, KnowledgeRetriever(load_documents()), Provider(), llm_enabled=True)
        self.assertEqual("generated", response.llm_status)
        self.assertIn("가설 1 (미검증)", response.answer)
        self.assertIn("관측 근거: A=0 B=1 예상=1 관측=0", response.answer)
        self.assertIn("확인 실험: A=1 B=0", response.answer)
        self.assertEqual((request.redstone.output,), response.targets)
        self.assertEqual({**plan(), "generationAttempts": 1}, response.to_dict()["reasoning"])

    def test_invalid_evidence_and_experiment_schema_are_rejected(self) -> None:
        mutations = [lambda value: value["hypotheses"][0].update(evidenceRows=[99]),
                     lambda value: value["hypotheses"][0].update(evidenceRows=[0]),
                     lambda value: value["hypotheses"][0].update(components=[99]),
                     lambda value: value["hypotheses"][0].update(evidenceRows=[True]),
                     lambda value: value["hypotheses"][0]["test"].update(a=1),
                     lambda value: value["hypotheses"][0]["test"].update(action="레버를 끄고 켜며 관측하세요."),
                     lambda value: value.update(hypotheses=[]),
                     lambda value: value.update(unexpected="field")]
        for mutate in mutations:
            value = deepcopy(plan())
            mutate(value)
            with self.subTest(value=value), self.assertRaises(ReasoningValidationError):
                validate_reasoning(json.dumps(value), parse_request(redstone_request()))

    def test_match_does_not_allow_invented_fault_hypotheses(self) -> None:
        request = parse_request(redstone_request(outputs=(False, True, True, True)))
        with self.assertRaises(ReasoningValidationError):
            validate_reasoning(json.dumps(plan()), request)

    def test_failed_plan_gets_one_model_revision_with_remaining_deadline(self) -> None:
        from unittest.mock import patch
        class Provider:
            def __init__(self):
                self.timeouts = []
            def generate_structured(self, system, user, schema, **kwargs):
                self.timeouts.append(kwargs["timeout_seconds"])
                invalid = plan()
                invalid["hypotheses"][0]["components"] = [99]
                return json.dumps(invalid if len(self.timeouts) == 1 else plan())
        provider = Provider()
        with patch("mineassist_backend.reasoning.monotonic", side_effect=[0, 0, 10]):
            response = generate_response(parse_request(redstone_request()), KnowledgeRetriever(load_documents()), provider, llm_enabled=True)
        self.assertEqual("generated", response.llm_status)
        self.assertEqual([60, 50], provider.timeouts)
        self.assertEqual(2, response.reasoning["generationAttempts"])

    def test_intent_comes_from_model_and_requires_a_question_when_ambiguous(self) -> None:
        class Provider:
            def generate_structured(self, system, user, schema):
                return json.dumps({"goal": "OR", "interpretation": "하나 이상 켜지면 켜지는 동작으로 이해했습니다.", "clarifyingQuestion": ""})
        self.assertEqual("OR", infer_goal("자연어 목표", Provider(), enabled=True)["goal"])
        self.assertEqual("UNKNOWN", infer_goal("자연어 목표", Provider(), enabled=False)["goal"])

    def test_invalid_model_intent_never_becomes_an_automatic_goal(self) -> None:
        class Provider:
            def generate(self, system, user):
                return json.dumps({"goal": "XOR", "interpretation": "임의 목표", "clarifyingQuestion": ""})
        response = infer_goal("하나만 켜질 때", Provider(), enabled=True)
        self.assertEqual("UNKNOWN", response["goal"])
        self.assertEqual("unavailable", response["llmStatus"])
