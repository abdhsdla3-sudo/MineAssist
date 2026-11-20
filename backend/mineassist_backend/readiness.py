from __future__ import annotations

import re

from .models import PlayerSnapshot


def describe_supplies(player: PlayerSnapshot, question: str = "") -> tuple[str, tuple[str, ...], str]:
    supplies = player.supplies
    suggestions = []
    if player.health <= player.max_health / 2:
        suggestions.append("현재 체력이 절반 이하입니다. 이동 전에 회복 가능 여부부터 확인하세요.")
    if supplies is None:
        return "", tuple(suggestions) + ("탐험 전 음식, 도구와 조명 보유 상태를 확인하세요.",), "이전 스냅샷에는 휴대품 속성 정보가 없어 음식·도구 보유 여부를 판정하지 않았습니다."
    summary = (
        f" 소모형 음식 {supplies.consumable_food_count}개, 사용 가능한 곡괭이 {supplies.usable_pickaxe_count}개, "
        f"횃불·영혼 횃불 {supplies.torch_count}개를 확인했습니다."
    )
    missing = []
    if supplies.consumable_food_count == 0:
        missing.append("소모형 음식")
    if supplies.usable_pickaxe_count == 0:
        missing.append("사용 가능한 곡괭이")
    # Torches are an Overworld/cave need; in an End trip the missing-torch notice misled models
    # into saying torches protect against endermen.
    if supplies.torch_count == 0 and not re.search(r"엔드|엔더 ?드래곤|end", question.casefold()):
        missing.append("횃불")
    if missing:
        suggestions.append("이번 휴대품 확인에서 " + ", ".join(missing) + "을 찾지 못했습니다. 필요에 맞춰 준비하세요.")
    if supplies.has_low_durability_pickaxe:
        suggestions.append("내구도가 10% 이하인 곡괭이가 있습니다. 수리나 예비 도구를 검토하세요.")
    limitation = "음식의 부작용, 곡괭이의 채굴 등급, 다른 조명과 주변 위험은 판정하지 않습니다. 수량만으로 안전을 보장하지 않습니다."
    return summary, tuple(suggestions), limitation
