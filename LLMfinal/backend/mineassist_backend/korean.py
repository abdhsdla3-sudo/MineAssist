"""Bounded Korean query aliases and official 1.21.10 item-name hints."""
from __future__ import annotations

from functools import lru_cache
import json
from pathlib import Path
import re
import unicodedata

ALIASES = {
    "어케만듬": "어떻게 만들어", "어케만들": "어떻게 만들", "어케": "어떻게", "어캄": "어떻게 해",
    "어떡함": "어떻게 해", "안됨": "안 돼", "안댐": "안 돼", "안돼": "안 돼", "뭐임": "뭐야",
    "다야": "다이아몬드", "다이야": "다이아몬드", "네더요새": "네더 요새", "지옥요새": "네더 요새",
    "엔드포탈": "엔드 차원문", "엔더포탈": "엔드 차원문", "네더포탈": "네더 차원문",
    "리피터": "중계기", "옵저버": "관측기", "컴퍼레이터": "비교기", "크래프팅테이블": "작업대",
    "섬손": "섬세한 손길", "네더와트": "네더 사마귀", "네더 와트": "네더 사마귀",
    "인챈트 테이블": "마법 부여대", "인챈트테이블": "마법 부여대", "인첸트 테이블": "마법 부여대", "인챈트대": "마법 부여대",
    "마부대": "마법 부여대", "인챈트": "마법 부여", "인첸트": "마법 부여",
    "아홀로트": "아홀로틀", "블래이즈": "블레이즈", "철공장": "철 농장", "금공장": "금 농장",
}
# Community posts glue a material or enchantment onto the item ("철주괴", "수선곡괭이"); keywords use the spaced form.
_GLUED = re.compile(r"(철|금|구리|네더라이트)(주괴|블록|블럭)|(수선|효율|행운|내구성|날카로움)(곡괭이|검|도끼|삽|갑옷|장비|도구|책)")
# "위치" is usually "location"; only read it as the witch (Witch, 마녀) when the player talks about fighting it.
_WITCH = re.compile(r"위치(?=(?:는|가|를|은|랑|와|한테)?\s*(?:어떻게\s*)?(?:상대|잡|처치|공격|싸우|싸움|물약|드롭))")


def normalize_question(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).casefold()
    for alias in sorted(ALIASES, key=len, reverse=True):
        text = text.replace(alias, ALIASES[alias])
    text = _WITCH.sub("마녀", text)
    text = _GLUED.sub(lambda match: " ".join(part for part in match.groups() if part), text)
    return re.sub(r"\s+", " ", text).strip()


def context_question_kind(question: str) -> str | None:
    """Recognize open-ended player advice without turning named recipes into advice."""
    text = normalize_question(question)
    if re.search(r"(?:지금|현재|여기|동굴).{0,24}(?:위험|안전)|(?:위험|안전).{0,12}(?:상황|상태|할까|한가)", text):
        return "risk"
    if re.search(r"(?:지금|이제|다음|현재).{0,45}(?:뭐|무엇|뭘).{0,16}(?:좋|하|할|만들)|(?:뭐|무엇|뭘).{0,8}(?:부터|먼저).{0,8}(?:하|할|만들)", text):
        return "next_step"
    return None


@lru_cache(maxsize=1)
def official_names() -> dict[str, str]:
    path = Path(__file__).resolve().parents[2] / "sources/game-item-names-ko-1.21.10.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("minecraft_version") != "1.21.10":
        raise ValueError("Item-name version mismatch")
    return data["names"]


def item_name_hints(player) -> dict[str, str]:
    identifiers = {player.main_hand.item_id, player.off_hand.item_id,
                   *(slot.item.item_id for slot in player.inventory),
                   *(item.item_id for item in player.equipment.values())}
    names = official_names()
    return {identifier: names[identifier] for identifier in sorted(identifiers) if identifier in names and identifier != "minecraft:air"}


def localize_identifiers(text: str) -> str:
    names = official_names()
    # Replace only complete registry IDs; do not rewrite custom item names or
    # guess translations for unknown/modded items.
    def replace(match):
        identifier = match[0]
        if identifier in names:
            return names[identifier]
        # A sentence-ending period is punctuation, not part of the registry ID.
        plain = identifier.rstrip(".")
        return names[plain] + identifier[len(plain):] if plain in names else identifier
    return re.sub(r"(?<![\w:/])minecraft:[a-z0-9_./-]+", replace, text)
