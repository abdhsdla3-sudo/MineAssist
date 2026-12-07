"""Sentence-level checks for model answers: known false Minecraft claims and claimed items the player does not have.

The model writes free text after the code's confirmed summary. These checks remove sentences that
state a widely repeated misconception (checked against the 1.21.10 knowledge) or that say the player
"has" an item whose id is not in the observed inventory. They catch known error shapes only; a
sentence that passes is not verified.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

NAMES_FILE = Path(__file__).resolve().parents[2] / "sources" / "game-item-names-ko-1.21.10.json"
NEGATION = re.compile(r"않|없|아니|아닙|못|오해|잘못\s*알려|사실이\s*아|예전|과거|이전\s*버전|더 이상")
_GAP = r"[^.!?\n]{0,%d}"


@dataclass(frozen=True)
class FalseClaim:
    claim_id: str
    pattern: re.Pattern
    correction: str
    unless: re.Pattern


def _claim(claim_id: str, pattern: str, correction: str, unless: str | None = None) -> FalseClaim:
    """unless: text in the same sentence that makes the match a correct statement (default: a negation)."""
    expand = lambda value: value.replace("{G}", _GAP % 25).replace("{g}", _GAP % 12)
    return FalseClaim(claim_id, re.compile(expand(pattern)), correction, re.compile(unless) if unless else NEGATION)


# Each pattern names a claim the 1.21.10 knowledge contradicts. A negation in the same sentence
# ("엔더맨은 광선을 쏘지 않는다") cancels the match unless the claim gives its own `unless`.
FALSE_CLAIMS: tuple[FalseClaim, ...] = (
    _claim("crafting_table_from_logs", r"(?:제작대|작업대){G}원목{G}(?:넣|만들|제작)|원목{G}(?:넣|제작|만들){g}(?:제작대|작업대)", "제작대는 원목이 아니라 판자 4개로 만든다.",
           r"판자|아니|않|못|없"),
    _claim("enderman_beam", r"엔더맨{G}(?:광선|레이저|빔)", "광선을 쏘는 몹은 가디언·엘더 가디언이다. 엔더맨은 근접 공격과 순간이동을 한다."),
    _claim("bread_not_wheat", r"(?:사과|씨앗){G}빵(?:을|도)?\s*(?:만들|제작|구울)|빵(?:은|을)?{g}(?:사과|씨앗)(?:으로|로|을|를)\s*(?:만들|제작)", "빵은 밀 3개로 만든다. 씨앗·사과로는 만들 수 없다.",
           r"않|없|아니|못|심어|심고|키워|키운|재배|밀\s*3|밀을|밀로|밀이"),
    _claim("seeds_from_trees", r"(?:나무|원목|잎){g}(?:부수|부숴|캐|베){G}(?:밀\s*)?씨앗", "밀 씨앗은 풀(잔디)을 부술 때 나온다."),
    _claim("torch_wood_only", r"(?:나무|원목|판자)(?:만|만으로|만\s*있으면){g}횃불|(?:나무|원목)(?:를|을)?\s*(?:베어|베고|캐서|캐고|모아)\s*횃불(?:을|도)?\s*만들", "횃불은 막대기와 석탄 또는 숯이 필요하다.",
           r"않|없|아니|못|석탄|숯"),
    _claim("nether_biome_overworld", r"(?:뒤틀린|진홍빛?)\s*숲{G}오버월드|오버월드{G}(?:뒤틀린|진홍빛?)\s*숲", "뒤틀린 숲·진홍빛 숲은 네더 생물군계다."),
    _claim("zero_tick_pulse_removed", r"0\s*틱\s*(?:펄스|신호){g}(?:제거|삭제|없어|사라)", "0틱 펄스는 남아 있다. 막힌 것은 0틱으로 식물을 키우던 성장 버그다.",
           r"아니|않았|남아\s*있|그대로"),
    _claim("eye_finds_nether_fortress", r"엔더의?\s*눈{G}네더\s*요새|네더\s*요새{G}엔더의?\s*눈", "엔더의 눈은 오버월드의 요새(엔드 차원문)를 찾는다. 네더 요새가 아니다."),
    _claim("blaze_rod_locates_fortress", r"블레이즈\s*막대기?{G}요새{g}(?:위치|찾|파악)|요새{G}블레이즈\s*막대기?{G}(?:위치를?\s*(?:파악|찾|알))", "블레이즈 막대기로 요새 위치를 찾을 수 없다."),
    _claim("poison_kills", r"독{g}(?:죽을\s*수|죽게|사망|목숨을\s*잃)", "Java에서 독은 체력을 1(반 칸) 아래로 줄이지 못한다."),
    _claim("poison_slows_loss", r"독{G}체력\s*감소\s*속도를?\s*늦", "독은 체력을 계속 깎는 효과다.", r"아니|않는다는"),
    _claim("diamond_old_height", r"(?:Y|y|높이)\s*[=:]?\s*(?:11|12)(?![\d.])(?:{G}다이아)|다이아{G}(?:Y|y|높이)\s*[=:]?\s*(?:11|12)(?![\d.])", "1.18 이후 다이아몬드는 Y=-59 부근이 가장 많다. Y=11은 예전 버전 공략이다."),
    _claim("low_pick_diamond", r"(?:나무|돌|금|구리)\s*곡괭이(?:로|으로){G}다이아몬드?(?:\s*광석)?{g}(?:캘\s*수\s*있|채굴할\s*수\s*있|얻을\s*수\s*있)", "다이아몬드 광석은 철 곡괭이 이상이 필요하다."),
    _claim("low_pick_debris", r"(?:나무|돌|금|구리|철)\s*곡괭이(?:로|으로){G}(?:고대\s*잔해|네더라이트){g}(?:캘\s*수\s*있|채굴할\s*수\s*있|얻을\s*수\s*있)", "고대 잔해는 다이아몬드 곡괭이 이상이 필요하다."),
    _claim("bed_other_dimension", r"(?:네더|엔드)(?:에서|의){G}침대{g}(?:잘\s*수\s*있|자면\s*(?:됩|된|안전)|부활\s*지점(?:을|이)?\s*(?:설정|저장)(?:됩|된|할\s*수))", "네더·엔드에서 침대를 쓰면 폭발한다."),
    _claim("water_in_nether", r"네더(?:에서|에){G}물(?:을|은)?{g}(?:부을\s*수\s*있|놓을\s*수\s*있|설치할\s*수\s*있)", "네더에서는 물 양동이의 물이 증발한다."),
    _claim("spawn_chunk_loaded", r"스폰\s*(?:청크|지점\s*(?:근처|주변)(?:의)?\s*청크){G}항상\s*(?:로드|불러|활성)", "1.21.10에는 스폰 청크가 없다. 항상 로드되는 영역이 아니다.",
           r"아니|제거|사라|없어|없다|없습|예전|과거|맞지\s*않|항상\s*(?:로드|불러)(?:되|오)지\s*않"),
    _claim("redstone_range", r"(?:레드스톤|가루|신호){G}(?:16|17|20)\s*칸{g}(?:전달|이동|간다|갑니다|가요|이어)", "레드스톤 가루 신호는 15칸까지 약해지며 전달된다."),
    _claim("hopper_rate", r"호퍼{G}초당\s*(?:1|4|5|8|10|20)(?:\.\d+)?\s*개", "호퍼는 초당 2.5개(8게임 틱에 1개)를 옮긴다."),
    _claim("cramming_limit", r"(?:끼임|cramming){G}(?:8|16|25|32)\s*마리", "엔티티 끼임은 한 칸에 24마리를 넘으면 피해를 준다(기본 maxEntityCramming 24)."),
    _claim("cure_wrong_potion", r"좀비\s*주민{G}(?:재생|치유|힘)의?\s*(?:물약|포션)", "좀비 주민 치료는 나약함 물약을 맞힌 뒤 황금 사과를 먹이는 것이다."),
    _claim("golden_apple_nuggets", r"황금\s*사과{G}금\s*조각", "황금 사과는 금 주괴 8개와 사과로 만든다."),
    _claim("lava_flow_obsidian", r"흐르는\s*용암{G}흑요석", "흐르는 용암에 물이 닿으면 조약돌이다. 흑요석은 물이 용암 원천에 닿을 때 생긴다."),
    _claim("mending_from_table", r"수선{G}마법\s*부여대{g}(?:얻|나옵|나와|붙일\s*수\s*있|부여할\s*수\s*있)", "수선은 마법 부여대에서 나오지 않는 보물 마법이다."),
)

POSSESSION_BEFORE = re.compile(r"(?:보유(?:한|하신|중인|하고\s*있는|하고\s*계신)|가지고\s*있는|갖고\s*있는|소지(?:한|\s*중인)|소유(?:한|\s*중인)|인벤토리(?:의|에\s*있는))\s*(?:(?:연료|음식|아이템|도구|재료|자원|물품)\s*(?:중(?:에서는|에서|엔|에는)?|가운데)?\s*)?(?:\d+\s*개(?:의)?\s*)?$")
POSSESSION_AFTER = re.compile(r"^(?:을|를|이|가|은|는|도)?\s*(?:\d+\s*개(?:를|가|나)?\s*)?(?:이미\s*)?(?:보유|가지고\s*있|갖고\s*있|소지|소유|인벤토리에\s*(?:\d+\s*개(?:가)?\s*)?있)")
NOT_A_CLAIM_AFTER = re.compile(r"^[^.!?\n]{0,8}(?:지\s*않|않|없|다면|으면|면\s|는지|하는지|있는지|해야|하세요|하십시오)")


@dataclass(frozen=True)
class NameTable:
    ids_by_name: dict[str, frozenset[str]]
    pattern: re.Pattern | None


@lru_cache(maxsize=1)
def name_table(path: Path = NAMES_FILE) -> NameTable:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return NameTable({}, None)
    ids_by_name: dict[str, set[str]] = {}
    for item_id, name in data.get("names", {}).items():
        ids_by_name.setdefault(name, set()).add(item_id)
    for item_id, names in data.get("aliases", {}).items():
        for name in names:
            ids_by_name.setdefault(name, set()).add(item_id)
    # Single short words ("돌", "물") are too ambiguous to treat as an item claim.
    usable = sorted((name for name in ids_by_name if len(name) >= 2), key=len, reverse=True)
    pattern = re.compile("|".join(re.escape(name) for name in usable)) if usable else None
    return NameTable({name: frozenset(ids) for name, ids in ids_by_name.items()}, pattern)


def sentences(text: str) -> list[str]:
    return [part for part in re.split(r"(?<=[.!?。])\s+|\n+", text.strip()) if part.strip()]


def false_claims(sentence: str) -> list[FalseClaim]:
    hits = [claim for claim in FALSE_CLAIMS if claim.pattern.search(sentence)]
    return [claim for claim in hits if not claim.unless.search(sentence)]


def unowned_items(sentence: str, owned_ids: set[str], owned_names: set[str] = frozenset()) -> list[str]:
    """Item names the sentence says the player has, but whose ids are not in owned_ids."""
    table = name_table()
    if table.pattern is None:
        return []
    claimed = []
    for match in table.pattern.finditer(sentence):
        name, after, before = match.group(0), sentence[match.end():], sentence[:match.start()]
        by_marker = POSSESSION_BEFORE.search(before) is not None
        by_verb = POSSESSION_AFTER.search(after) is not None
        if not (by_marker or by_verb):
            continue
        tail = after[POSSESSION_AFTER.search(after).end():] if by_verb else after
        if by_verb and NOT_A_CLAIM_AFTER.search(tail):
            continue
        if NEGATION.search(sentence) and re.search(r"보유하지|가지고\s*있지|갖고\s*있지|없", sentence):
            continue
        if name in owned_names or table.ids_by_name.get(name, frozenset()) & owned_ids:
            continue
        claimed.append(name)
    return claimed


def player_items(player) -> tuple[set[str], set[str]]:
    stacks = [player.main_hand, player.off_hand, *(slot.item for slot in player.inventory), *player.equipment.values()]
    stacks = [stack for stack in stacks if stack is not None and stack.item_id != "minecraft:air" and stack.count > 0]
    return {stack.item_id for stack in stacks}, {stack.display_name for stack in stacks}


AREA = re.compile(r"(?<![\d.])(\d+)\s*[x×]\s*(\d+)(?![\d.])")


def unsupported_areas(sentence: str, grounding: str) -> list[str]:
    """"2x2 영역"-style sizes that appear nowhere in the knowledge or summary the model was given."""
    known = {f"{a}x{b}" for a, b in AREA.findall(grounding)}
    return [f"{a}x{b}" for a, b in AREA.findall(sentence) if f"{a}x{b}" not in known and f"{b}x{a}" not in known]


def check_sentence(sentence: str, owned: tuple[set[str], set[str]] | None, grounding: str | None = None) -> list[str]:
    notes = [f"fact:{claim.claim_id}" for claim in false_claims(sentence)]
    if owned is not None:
        notes += [f"unowned:{name}" for name in unowned_items(sentence, *owned)]
    if grounding is not None:
        notes += [f"number:{area}" for area in unsupported_areas(sentence, grounding)]
    return notes


def screen(answer: str, player=None, grounding: str | None = None) -> tuple[str, list[dict]]:
    """Return the answer without flagged sentences, and the removed sentences with their check ids.

    grounding: the knowledge and summary text the model was given; sizes like "2x2" must come from it.
    """
    owned = player_items(player) if player is not None else None
    text, removed = answer, []
    for sentence in sentences(answer):
        notes = check_sentence(sentence, owned, grounding)
        if notes:
            removed.append({"sentence": sentence, "checks": notes})
            text = text.replace(sentence, "", 1)  # keep the rest of the answer, line breaks included
    if removed:
        text = re.sub(r"[ \t]{2,}", " ", re.sub(r"[ \t]+\n|\n[ \t]+", "\n", text)).strip()
    return text, removed
