from __future__ import annotations

import unittest

from mineassist_backend.llm import LLMConfig
from mineassist_backend.model_profiles import profile_for, provider_model, with_answer_rules, with_reasoning_rules
from mineassist_backend.parser import parse_request
from mineassist_backend.reasoning import generate_reasoning
from tests.fixtures import redstone_request


class CapturingProvider:
    def __init__(self, model: str) -> None:
        self.config = LLMConfig("ollama", model)
        self.instructions: list[str] = []

    def generate_structured(self, instructions: str, prompt: str, schema: dict, *, timeout_seconds: float | None = None) -> str:
        self.instructions.append(instructions)
        return '{"explanation": "측정한 입력 조합에서 목표와 출력이 일치합니다.", "hypotheses": [], "nextQuestion": "다른 조건을 관측할까요?"}'


class ModelProfileTest(unittest.TestCase):
    def test_base_models_keep_the_tuned_prompts_unchanged(self) -> None:
        for model in ("qwen3:8b-q4_K_M", "qwen3:4b-instruct-2507-q4_K_M", ""):
            self.assertEqual("기본", with_answer_rules("기본", model))
            self.assertEqual("base", with_reasoning_rules("base", model))

    def test_qwen35_gets_its_own_rules(self) -> None:
        self.assertEqual("qwen3.5", profile_for("qwen3.5:9b").name)
        self.assertIn("knowledge에 없는", with_answer_rules("기본", "qwen3.5:9b"))
        self.assertIn("goal is NOT met", with_reasoning_rules("base", "Qwen3.5:9b-q4_K_M"))

    def test_reasoning_prompt_uses_the_provider_model(self) -> None:
        request = parse_request(redstone_request(outputs=(False, True, True, True)))
        for model, expected in (("qwen3.5:9b", True), ("qwen3:8b-q4_K_M", False)):
            provider = CapturingProvider(model)
            self.assertEqual(model, provider_model(provider))
            generate_reasoning(provider, request, "{}")
            self.assertEqual(expected, "goal is NOT met" in provider.instructions[0], model)


if __name__ == "__main__":
    unittest.main()
