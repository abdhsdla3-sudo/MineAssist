from __future__ import annotations

import re
from dataclasses import dataclass

from .parser import RequestValidationError
from .recipe_intent import is_recipe_question
from .korean import normalize_question
from .knowledge_intent import is_harvest_question, is_loot_question, is_enchantment_question


@dataclass(frozen=True)
class Route:
    mode: str
    sensor_profile: str
    reason: str

    def to_dict(self) -> dict:
        return {"mode": self.mode, "sensorProfile": self.sensor_profile, "reason": self.reason}


# Redstone parts whose questions need the engineering knowledge (and its structure scan).
# "신호가/신호를" keeps "신호가 나와?" from being read as a loot/drop question; bare "신호" would
# also match 신호기 (beacon), a survival block.
REDSTONE_COMPONENTS = ("신호가", "신호를", "신호는", "신호 세기", "신호세기", "신호 길이", "버튼", "감압판", "표적 블록", "일광 감지기", "스컬크 감지", "소리 블록", "노트 블록",
                       "철사 덫", "덫 상자", "슬라임 블록", "꿀 블록", "감지 레일", "활성화 레일", "준연결", "준 연결",
                       "클럭", "펄스", "플립플롭", "래치", "가로등")


def route_question(question: object) -> Route:
    if not isinstance(question, str) or not question.strip() or len(question) > 500:
        raise RequestValidationError("question must be a non-blank string of up to 500 characters")
    query = normalize_question(question)
    if is_recipe_question(query):
        return Route("basic", "player", "recipe_question")
    # "평화로움" contains 화로 (furnace) and 철공장/금공장 are farm slang (철팜), not item factories.
    parts_query = re.sub(r"평화로|(?:철|금|몹|경험치|화약|주민)\s?공장", " ", query)
    # Villager breeding ("주민 번식 공장", "주민이 교배를 안 해") is about beds, food and villagers, not item transport.
    if re.search(r"주민|villager", query) and re.search(r"번식|교배|브리더|breed", query):
        parts_query = re.sub(r"공장|자동화", " ", parts_query)
    transport = any(word in parts_query for word in ("호퍼", "화로", "용광로", "훈연기", "공급기", "발사기", "분류기", "공장", "자동화", "회로", *REDSTONE_COMPONENTS))
    # "수선 곡괭이… 화로 아이템으로 경험치 받을 때" names a furnace only as an experience source.
    furnace_only = transport and not any(word in parts_query for word in ("호퍼", "공급기", "발사기", "분류기", "공장", "자동화", "회로", *REDSTONE_COMPONENTS))
    if furnace_only and (is_enchantment_question(query) or re.search(r"수선|경험치|mending", query)):
        transport = False
        parts_query = re.sub(r"화로|용광로|훈연기", " ", parts_query)
    if is_harvest_question(query) or not transport and (is_loot_question(query) or is_enchantment_question(query)):
        return Route("basic", "player", "game_knowledge_question")
    # "셜커 상자는 어떻게 얻어?" asks how to obtain an item, not about a storage device being looked at.
    if not transport and "레드스톤" not in query and re.search(r"얻|구하|구해|구할|획득|어디서\s*(?:나|구)", query):
        return Route("basic", "player", "obtain_question")
    korean = ("호퍼", "화로", "용광로", "훈연기", "제련기", "공장", "레드스톤", "회로", "분류기", "자동화", "나무통", "배럴", "셜커 상자", "셜커상자", "공급기", "발사기", "드로퍼", "디스펜서", "레버", "논리", "램프", "중계기", "비교기", "관측기", "피스톤", "제작기", "구리 전구", "구리전구", "전동 레일", *REDSTONE_COMPONENTS)
    english = (r"\b(hopper|furnace|smoker|smelter|factory|redstone|circuit|sorter|automation|barrel|shulker[ _-]?box|dropper|dispenser|lever|lamp|logic|repeater|comparator|observer|piston|crafter|copper bulb|powered rail|and gate|or gate|not gate"
               r"|button|pressure plate|target block|daylight detector|sculk sensor|note block|tripwire|trapped chest|slime block|honey block"
               r"|detector rail|activator rail|quasi[ -]?connectivity|clock circuit|pulse circuit|flip[ -]?flop|latch)\b")
    barrel = re.search(r"(?:^|\s)통(?:으로|에서|에|이|은|을|의|도|\s|$)", query)
    if any(word in parts_query for word in korean) or re.search(english, query) or barrel:
        return Route("engineering", "player_structure", "engineering_keyword")
    return Route("basic", "player", "basic_default")
