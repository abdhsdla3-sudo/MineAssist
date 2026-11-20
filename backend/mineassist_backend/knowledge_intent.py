"""Select evidence families without turning each question into a fixed answer."""
from __future__ import annotations

import re

BULK_MECHANICS = frozenset({"harvest_tool_requirement", "loot_candidates", "loot_conditions", "enchantment_properties", "ore_generation"})


def is_harvest_question(question: str) -> bool:
    text = question.casefold().replace("채굴 피로", "").replace("채굴피로", "")
    if any(term in text for term in ("회로", "자동화", "공장", "채굴기", "circuit", "factory", "automation")):
        return False
    return any(term in text for term in ("캐려", "캐는", "캘", "캐면", "캐도", "캤", "어떻게 캐", "채굴", "부숴", "부수", "부쉈", "부술", "수확 도구")) or bool(re.search(r"(?:광석|곡괭이).*캐(?:[?!.\s]|$)|\b(mine|mining|harvest|breaking)\b", text))


def is_loot_question(question: str) -> bool:
    compact = re.sub(r"\s+", "", question.casefold())
    # "워든 나오면 어떻게 해?" asks how to handle a mob that appears, not what it drops.
    compact = re.sub(r"나오면(?:어떻게|뭐해|뭘해|도망)", "", compact)
    return any(term in compact for term in ("드롭", "드랍", "전리품", "보상", "떨어뜨", "떨구", "뭐줘", "뭘줘", "무엇을줘", "안줘", "안줌", "나와", "나오", "나왔", "상자내용", "상자에뭐", "상자안에뭐", "어디서얻", "어디서구", "얻는법", "구하는법", "죽이면뭐", "잡으면뭐")) or bool(re.search(r"\b(loot|drops?)\b", question, re.I))


def explicit_loot_question(question: str) -> bool:
    return any(term in question.casefold() for term in ("드롭", "드랍", "전리품", "보상", "떨구", "loot", "drop"))


def is_ore_location_question(question: str) -> bool:
    return any(term in question.casefold() for term in ("어디", "높이", "분포", "많이", "많아", "좌표", "몇 층", "몇층", "y=", "y좌표", "y 좌표", "where", "altitude", "distribution"))


def is_enchantment_question(question: str) -> bool:
    return any(term in question.casefold() for term in ("마법", "인챈", "인첸", "모루", "enchant"))


def allows_evidence(mechanic: str, question: str, keywords: tuple[str, ...]) -> bool:
    if mechanic == "harvest_tool_requirement":
        return is_harvest_question(question)
    if mechanic.startswith("loot_"):
        return is_loot_question(question) or is_harvest_question(question)
    if mechanic == "ore_generation":
        return is_ore_location_question(question)
    if mechanic != "enchantment_properties" or is_enchantment_question(question):
        return True
    # Distinguish an enchantment called 화염 from the unrelated word 화염구.
    for keyword in keywords:
        if re.search(r"[가-힣]", keyword):
            if re.search(r"(?<![가-힣])" + re.escape(keyword) + r"(?=$|\s|[?!.]|은|는|이|가|을|를|의|도|랑|과|와|하고|면|인가|이야|같이)", question):
                return True
        elif re.search(r"(?<![a-z0-9_])" + re.escape(keyword.casefold()) + r"(?![a-z0-9_])", question.casefold()):
            return True
    return False
