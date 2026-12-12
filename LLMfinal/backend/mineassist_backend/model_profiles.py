"""Per-model prompt additions.

The base prompts in response.py and reasoning.py were tuned on qwen3:8b. Other models make
different kinds of mistakes, so a profile adds rules aimed at that model's measured errors
(docs/knowledge/PERFORMANCE_2026-11-20.md) without changing what the 8B model receives.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ModelProfile:
    name: str
    answer_rules: str = ""
    reasoning_rules: str = ""


BASE = ModelProfile("base")

# Measured on qwen3.5:9b: richer answers, but it adds remembered details that are not in the
# knowledge (wrong tools, invented items, wrong structures), mentions unrelated inventory,
# sometimes mixes in Chinese characters, and once called a mismatching NOT table "normal".
QWEN35 = ModelProfile(
    "qwen3.5",
    answer_rules=(
        "추가 규칙: knowledge 문장에 있는 사실만 쓰세요. knowledge에 없는 아이템·도구·재료·수치·구조물·찾는 방법을 기억으로 덧붙이지 마세요. "
        "확실하지 않은 세부는 빼고 짧게 답하세요. 질문과 관련 없는 보유품·내구도·장비 상태는 말하지 마세요. "
        "한국어 한글로만 쓰고 한자·중국어를 섞지 마세요. 3~4문장, 400자 이내로 답하세요."
    ),
    reasoning_rules=(
        "Model-specific rules: before writing, compare observed with expected in every redstoneAssessment row. "
        "If any row differs, the goal is NOT met: never say the circuit works, is normal, or has no fault. "
        "Use only facts present in the data. Write Korean in Hangul only, with no Chinese characters. "
    ),
)


def profile_for(model: str) -> ModelProfile:
    return QWEN35 if model.strip().lower().startswith("qwen3.5") else BASE


def provider_model(provider: object) -> str:
    config = getattr(provider, "config", None)
    return getattr(config, "model", "") or ""


def with_answer_rules(system_prompt: str, model: str) -> str:
    rules = profile_for(model).answer_rules
    # Put the model's own rules first, ahead of the long shared prompt.
    return f"{rules} {system_prompt}" if rules else system_prompt


def with_reasoning_rules(instructions: str, model: str) -> str:
    rules = profile_for(model).reasoning_rules
    return rules + instructions if rules else instructions
