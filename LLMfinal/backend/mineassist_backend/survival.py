"""Context hints and bounded vanilla tool facts; no unseen cave or mob detection."""
from __future__ import annotations

import re

from .guide_voice import josa
from .models import ParsedRequest
from .recipe_intent import is_recipe_question
from .knowledge_intent import is_ore_location_question, asked_part, names_diamond
from .korean import context_question_kind

DIMENSIONS = {"minecraft:overworld": ("오버월드",), "minecraft:the_nether": ("네더", "지옥"), "minecraft:the_end": ("엔드", "엔더월드")}
DIAMOND_TOOLS = frozenset({"minecraft:iron_pickaxe", "minecraft:diamond_pickaxe", "minecraft:netherite_pickaxe"})
VANILLA_PICKAXES = DIAMOND_TOOLS | {"minecraft:wooden_pickaxe", "minecraft:stone_pickaxe", "minecraft:copper_pickaxe", "minecraft:golden_pickaxe"}


def question_dimension(question: str, current: str) -> str | None:
    text = question.casefold()
    named = []
    for key, aliases in DIMENSIONS.items():
        english = {"minecraft:overworld": r"\boverworld\b", "minecraft:the_nether": r"\bnether\b", "minecraft:the_end": r"\b(?:the )?end\b"}[key]
        if any(alias in text for alias in aliases) or re.search(english, text):
            named.append(key)
    if len(named) == 1:
        return named[0]
    return None if named else current if current in DIMENSIONS else None


def diamond_mining_question(question: str) -> bool:
    text = asked_part(question).casefold()
    return not is_recipe_question(text) and names_diamond(text) and any(term in text for term in ("캐", "캘", "채굴", "광석", "곡괭", "mine", "ore", "pickaxe"))


def preparation_question(question: str) -> bool:
    return context_question_kind(question) is not None or any(term in question.casefold() for term in ("준비", "가도", "들어가도", "챙", "탐험", "가기 전", "뭐 필요", "뭘 필요", "prepare", "ready"))


def explanation_is_grounded(answer: str) -> bool:
    # Basic snapshots contain no active-effect list. Catch explicit assertions
    # of an observation we did not make, not general advice about effect rules.
    unsupported = (r"(?:현재\s*관측상|관측된)\s*(?:상태\s*)?효과(?:가|는|이)?\s*없",
                   r"(?:체력|허기)[^.!?\n]{0,35}(?:최대|가득)[^.!?\n]{0,25}효과[^.!?\n]{0,8}없")
    return not any(re.search(pattern, answer) for pattern in unsupported)


UNVERIFIED_SUFFICIENCY = re.compile(r"(?:재료|자원)[^.!?\n]{0,6}충분|(?:재료|자원)(?:는|가|를)?\s*모두\s*(?:소유|보유|갖|가지)|(?:바로|즉시)\s*(?:제작|만들)[^.!?\n]{0,4}수\s*있|조건을\s*충족하므로")


# "현재 조명 및 도구가 충분합니다", "네더 탐험을 시작할 수 있습니다": readiness the code never verified.
UNVERIFIED_READINESS = re.compile(r"(?:도구|장비|준비|조명|음식|횃불|갑옷)[^.!?\n]{0,12}충분(?:합니다|하므로|하니|해)"
                                  r"|(?:탐험|출발|진입)(?:을|를)?\s*(?:시작|해도|하셔도)\s*(?:할\s*수\s*있(?:습니다|어요)|됩니다|돼요|되요|좋습니다|좋아요)")

# "체력과 허기가 가득해 안전합니다": the prompt forbids it, but 8B still wrote it (cave-lost, prep-worn-pick).
UNVERIFIED_REASSURANCE = re.compile(r"안전합니다|안전해요|안전한\s*상태(?:입니다|예요)|걱정할\s*필요(?:는|가)?\s*없|걱정\s*안\s*하셔도|위험하지\s*않(?:습니다|아요)|위험(?:은|이)\s*(?:아닙니다|아니에요|없습니다|없어요)")


def drop_unverified_sufficiency(answer: str) -> str:
    """Remove "you already have enough materials" and "you are ready" sentences: the model asserted them without checks."""
    sentences = re.split(r"(?<=[.!?])\s+", answer.strip())
    kept = [sentence for sentence in sentences
            if not (UNVERIFIED_SUFFICIENCY.search(sentence) and re.search(r"현재|보유|가진|갖고|소유", sentence))
            and not (UNVERIFIED_READINESS.search(sentence) and not re.search(r"않|없|아니|단정", sentence))
            and not (UNVERIFIED_REASSURANCE.search(sentence) and re.search(r"현재|체력|허기|장비|보유|가득", sentence))]
    return " ".join(kept) if kept else answer


def retrieval_hints(question: str, current_dimension: str) -> str:
    if is_recipe_question(question):
        return ""
    hints = ["다이아몬드 광석 채굴"] if diamond_mining_question(question) else []
    dimension = question_dimension(question, current_dimension)
    topics = []
    text = question.casefold()
    if is_ore_location_question(text) and names_diamond(text):
        hints.append("다이아몬드 광석 분포")
    if "침대" in text or "잠자" in text or re.search(r"\bbed\b", text):
        topics.append("침대")
    if re.search(r"(?<![가-힣])물(?:\s|$|을|이|은|양동이|써|놓|부)|\bwater\b", text):
        topics.append("물")
    if "정박기" in text or "anchor" in text:
        topics.append("정박기")
    if "좌표" in text:
        topics.append("좌표")
    if any(term in text for term in ("돌아가", "귀환", "집으로", "return")):
        topics.append("귀환")
    if preparation_question(question) or not topics and any(term in text for term in ("여기서 뭐", "여기서는 뭐")):
        topics.append("준비")
    if dimension in DIMENSIONS:
        hints.extend(alias + " " + topic for alias in DIMENSIONS[dimension] for topic in topics)
    return " ".join(hints)


def needs_preparation_checks(question: str, mechanic: str) -> bool:
    if is_recipe_question(question):
        return False
    if preparation_question(question):
        return True
    # A preparation guide found for "엔드에서 알이 오버월드로 갔어" or a fox question that mentions a cave biome
    # does not make it a trip question: the bag summary only belongs to questions about going somewhere.
    return mechanic in {"survival", "cave_preparation", "nether_preparation", "end_preparation"} and any(
        term in question.casefold() for term in ("가려면", "가면", "갈 때", "갈때", "들어갈", "가기", "가는데", "가볼", "갈래", "갈까", "가야", "탐험"))


def focus_mechanics(question: str, current_dimension: str) -> tuple[str, ...]:
    if is_recipe_question(question):
        return ()
    text = question.casefold()
    if is_ore_location_question(text) and names_diamond(text):
        # The mining guide gives the practical height; raw generation data alone reads as a biome list.
        return ("ore_generation", "diamond_distribution", "mining_strategy")
    if diamond_mining_question(text):
        return ("diamond_mining",)
    for terms, mechanics in ((('워든', '비명체', 'warden'), ('cave_warden', 'cave_deep_dark')),
                              (('고대 잔해', 'ancient debris'), ('nether_debris',)),
                              (('가스트', 'ghast'), ('nether_ghast',)), (('블레이즈', 'blaze'), ('nether_blaze',)),
                              (('엔더 드래곤', 'ender dragon'), ('end_dragon', 'end_crystal')),
                              (('엔드 관문', 'end gateway'), ('end_gateway',)),
                              (('화염 저항', '화염저항'), ('nether_fire_resistance',)),
                              (('공허', 'void'), ('end_void',)), (('느린 낙하', '느린낙하'), ('end_slow_falling',))):
        if any(term in text for term in terms):
            return mechanics
    dimension = question_dimension(text, current_dimension)
    if '침대' in text or '잠자' in text or re.search(r'\bbed\b', text):
        return {"minecraft:overworld": ('overworld_bed',), "minecraft:the_nether": ('nether_bed',), "minecraft:the_end": ('end_bed',)}.get(dimension, ('nether_bed', 'end_bed', 'overworld_bed'))
    if re.search(r'(?<![가-힣])물(?:\s|$|을|이|은|양동이|써|놓|부)|\bwater\b', text):
        return {"minecraft:overworld": ('overworld_water',), "minecraft:the_nether": ('nether_water',), "minecraft:the_end": ('end_water',)}.get(dimension, ())
    if '정박기' in text or 'anchor' in text:
        return ('nether_anchor',)
    if any(term in text for term in ('돌아가', '귀환', '집으로', 'return')):
        if dimension == 'minecraft:the_end':
            return ('end_return', 'end_gateway')
        if dimension == 'minecraft:the_nether':
            return ('nether_portal', 'nether_relight')
    if preparation_question(text):
        if '동굴' in text or 'cave' in text:
            return ('cave_preparation',)
        return {"minecraft:the_nether": ('nether_preparation',), "minecraft:the_end": ('end_preparation',)}.get(dimension, ())
    return ()


def mining_checks(request: ParsedRequest) -> dict | None:
    if request.mode != "basic" or not diamond_mining_question(request.question):
        return None
    player = request.player
    held = player.main_hand
    known = held.item_id in VANILLA_PICKAXES
    usable = lambda item: item.count > 0 and (item.max_damage == 0 or item.damage < item.max_damage)
    candidates = [held, player.off_hand, *(slot.item for slot in player.inventory)]
    suitable = sorted({item.item_id for item in candidates if item.item_id in DIAMOND_TOOLS and usable(item)})
    eligible = held.item_id in DIAMOND_TOOLS and usable(held) if known else False if not held.item_id.endswith("_pickaxe") else None
    return {"assumedTarget": "vanilla diamond ore, inferred from the QUESTION; targeted block is not observed in basic mode",
            "editionVersion": "Java 1.21.10 vanilla", "mainHandId": held.item_id, "mainHandCanHarvestDiamondOre": eligible,
            "observedSuitablePickaxes": suitable, "acceptedVanillaPickaxes": sorted(DIAMOND_TOOLS),
            "scope": "Harvest tool requirement only. No target block, light, nearby lava/mobs, enchantments or modified tool behavior observed."}


def mining_summary(request: ParsedRequest) -> str:
    checks = mining_checks(request)
    if checks is None:
        return ""
    names = {"minecraft:air": "빈손", "minecraft:wooden_pickaxe": "나무 곡괭이", "minecraft:stone_pickaxe": "돌 곡괭이", "minecraft:copper_pickaxe": "구리 곡괭이",
             "minecraft:golden_pickaxe": "금 곡괭이", "minecraft:iron_pickaxe": "철 곡괭이", "minecraft:diamond_pickaxe": "다이아몬드 곡괭이", "minecraft:netherite_pickaxe": "네더라이트 곡괭이"}
    held = names.get(checks["mainHandId"], request.player.main_hand.display_name)
    verdict = checks["mainHandCanHarvestDiamondOre"]
    statement = ("지금 손에 든 " + josa(held, "은", "는") + " 이 조건에 맞아요." if verdict is True
                 else "지금 손에 든 " + josa(held, "으로는", "로는") + " 다이아몬드가 나오지 않아요." if verdict is False
                 else "지금 손에 든 " + held + "의 채굴 성능은 확인하지 못했어요.")
    if checks["mainHandId"] == "minecraft:air":
        statement = "지금 손에는 곡괭이가 없어요."
    return " 다이아몬드 광석이라면 철·다이아몬드·네더라이트 곡괭이로 캐야 다이아몬드가 나와요. " + statement + " 바라보는 블록이나 주변 용암은 제가 볼 수 없으니 직접 확인해 주세요."
