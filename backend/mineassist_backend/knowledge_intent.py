"""Select evidence families without turning each question into a fixed answer."""
from __future__ import annotations

import re

BULK_MECHANICS = frozenset({"harvest_tool_requirement", "loot_candidates", "loot_conditions", "enchantment_properties", "ore_generation"})

# Endings of a Korean sentence that asks something ("…나요?", "…할까", "…알려줘"), for posts written without "?".
_ASKING_END = re.compile(r"(?:나요|까요|을까|ㄹ까|할까|될까|인가요|건가요|가요|뭐야|뭔가요|어때|어떻게 해|알려\s*줘|알려\s*주세요|있어|없어|돼|되나|되냐|해야\s*돼|해야\s*해)[\s.~]*$")


def asked_part(question: str) -> str:
    """The sentences that actually ask, so background in a long post does not decide what is searched.

    Community posts tell a story first ("…일자굴도 만들어 봤는데", "다이아처럼 분포도가…") and ask at the end.
    A short question ("돌을 부쉈더니 벌레가 나왔어. 뭐야?") is returned unchanged: its first sentence is the subject.
    """
    if len(question) <= 60:
        return question
    sentences = [part.strip() for part in re.split(r"(?<=[?!])|(?<=[.。…])\s+|\n+", question) if part and part.strip()]
    if len(sentences) <= 1:
        return question
    asks = [index for index, sentence in enumerate(sentences) if sentence.rstrip().endswith("?") or _ASKING_END.search(sentence)]
    if not asks:
        asks = [len(sentences) - 1]
    # "뭐가 문제죠?" alone names nothing; the sentence before it says what the problem is about.
    keep = sorted({index for ask in asks for index in ((ask - 1, ask) if len(sentences[ask]) < 15 and ask > 0 else (ask,))})
    return " ".join(sentences[index] for index in keep)


# "다이아 곡괭이로 캐도 안 돼" is about the tool, "다이아처럼 분포도가…" is a comparison: neither asks about diamonds.
_DIAMOND_NOT_SUBJECT = re.compile(r"(?:다이아몬드|다이아)\s*(?:곡괭이|검|칼|도끼|삽|괭이|갑옷|투구|흉갑|레깅스|부츠|신발|장비|도구|무기|블록|블럭)"
                                  r"|(?:다이아몬드|다이아)(?:처럼|같이|보다|만큼)|diamond (?:pickaxe|sword|axe|shovel|hoe|armor|block)")


def names_diamond(question: str) -> bool:
    """True when diamonds themselves (the ore or the item) are what the question is about."""
    text = _DIAMOND_NOT_SUBJECT.sub(" ", question.casefold())
    return "다이아" in text or "diamond" in text


def is_harvest_question(question: str) -> bool:
    text = question.casefold().replace("채굴 피로", "").replace("채굴피로", "")
    if any(term in text for term in ("회로", "자동화", "공장", "채굴기", "circuit", "factory", "automation")):
        return False
    return any(term in text for term in ("캐려", "캐는", "캘", "캐면", "캐도", "캤", "어떻게 캐", "채굴", "부숴", "부수", "부쉈", "부술", "수확 도구")) or bool(re.search(r"(?:광석|곡괭이).*캐(?:[?!.\s]|$)|\b(mine|mining|harvest|breaking)\b", text))


def is_loot_question(question: str) -> bool:
    compact = re.sub(r"\s+", "", question.casefold())
    # "워든 나오면 어떻게 해?" asks how to handle a mob that appears, not what it drops.
    compact = re.sub(r"나오면(?:어떻게|뭐해|뭘해|도망)", "", compact)
    # "느낌표가 나오더니 실패" tells what happened next, not what something drops.
    compact = re.sub(r"나오더니|나오다가|나오길래", "", compact)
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
