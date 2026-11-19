from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from .parser import RequestValidationError
from .recipe_intent import is_recipe_question
from .knowledge_intent import is_harvest_question, is_loot_question, is_enchantment_question


@dataclass(frozen=True)
class Route:
    mode: str
    sensor_profile: str
    reason: str

    def to_dict(self) -> dict:
        return {"mode": self.mode, "sensorProfile": self.sensor_profile, "reason": self.reason}


def route_question(question: object) -> Route:
    if not isinstance(question, str) or not question.strip() or len(question) > 500:
        raise RequestValidationError("question must be a non-blank string of up to 500 characters")
    query = unicodedata.normalize("NFKC", question).casefold()
    if is_recipe_question(query):
        return Route("basic", "player", "recipe_question")
    transport = any(word in query for word in ("호퍼", "화로", "용광로", "훈연기", "공급기", "발사기", "분류기", "공장", "자동화", "회로"))
    if is_harvest_question(query) or not transport and (is_loot_question(query) or is_enchantment_question(query)):
        return Route("basic", "player", "game_knowledge_question")
    korean = ("호퍼", "화로", "용광로", "훈연기", "제련기", "공장", "레드스톤", "회로", "분류기", "자동화", "나무통", "배럴", "셜커 상자", "셜커상자", "공급기", "발사기", "드로퍼", "디스펜서", "레버", "논리", "램프", "중계기", "비교기", "관측기", "피스톤", "제작기", "구리 전구", "구리전구", "전동 레일")
    english = r"\b(hopper|furnace|smoker|smelter|factory|redstone|circuit|sorter|automation|barrel|shulker[ _-]?box|dropper|dispenser|lever|lamp|logic|repeater|comparator|observer|piston|crafter|copper bulb|powered rail|and gate|or gate|not gate)\b"
    barrel = re.search(r"(?:^|\s)통(?:으로|에서|에|이|은|을|의|도|\s|$)", query)
    if any(word in query for word in korean) or re.search(english, query) or barrel:
        return Route("engineering", "player_structure", "engineering_keyword")
    return Route("basic", "player", "basic_default")
