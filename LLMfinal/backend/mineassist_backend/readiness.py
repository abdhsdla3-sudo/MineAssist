from __future__ import annotations

import re

from .models import PlayerSnapshot


def describe_supplies(player: PlayerSnapshot, question: str = "") -> tuple[str, tuple[str, ...], str]:
    supplies = player.supplies
    suggestions = []
    if player.health <= player.max_health / 2:
        suggestions.append("체력이 절반 이하예요. 움직이기 전에 먼저 회복할 방법부터 챙겨 주세요.")
    if supplies is None:
        return "", tuple(suggestions) + ("탐험 전에 음식, 도구, 조명을 챙겼는지 확인해 주세요.",), "이전 버전 모드에서 보낸 정보라 음식·도구를 갖고 있는지는 확인하지 못했어요."
    summary = (
        f" 가방을 보니 먹을 음식 {supplies.consumable_food_count}개, 쓸 수 있는 곡괭이 {supplies.usable_pickaxe_count}개, "
        f"횃불 {supplies.torch_count}개가 있어요."
    )
    missing = []
    if supplies.consumable_food_count == 0:
        missing.append("먹을 음식")
    if supplies.usable_pickaxe_count == 0:
        missing.append("쓸 수 있는 곡괭이")
    # Torches are an Overworld/cave need; in an End trip the missing-torch notice misled models
    # into saying torches protect against endermen.
    if supplies.torch_count == 0 and not re.search(r"엔드|엔더 ?드래곤|end", question.casefold()):
        missing.append("횃불")
    if missing:
        suggestions.append("가방에 " + ", ".join(missing) + "이 보이지 않아요. 가는 곳에 맞춰 챙겨 주세요.")
    if supplies.has_low_durability_pickaxe:
        suggestions.append("내구도가 10% 이하인 곡괭이가 있어요. 수리하거나 예비 곡괭이를 챙겨 주세요.")
    limitation = "음식의 부작용, 곡괭이 등급, 다른 조명과 주변 위험까지는 보지 않았어요. 개수만으로 안전하다고 말할 수는 없어요."
    return summary, tuple(suggestions), limitation
