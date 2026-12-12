"""One speaking voice for every answer: a friendly in-game guide talking in 해요체.

Round 2 (docs/knowledge/LLM_ROLE_2026-11-21.md) showed 9 of 45 model answers in plain 한다체, copied from
knowledge sentences, and fixed answers that showed raw knowledge text ("원본 제작법 glass. 유형: 화로…").
This module holds the shared persona, a conservative plain→polite ending converter, and a renderer that
turns a recipe knowledge entry into a sentence a player would hear from a guide.
"""
from __future__ import annotations

import re

PERSONA = (
    "당신은 플레이어 곁에서 함께 모험하는 친절한 마인크래프트 길잡이예요(Java Edition 1.21.10 기준). "
    "옆에서 직접 말해 주듯 모든 문장을 해요체(~해요, ~예요, ~세요)로 쓰세요. '~다.'로 끝나는 문장이나 반말은 쓰지 마세요. "
    "답 문장에는 '문서', '자료', '지식', '검색 결과', '근거에 따르면', 'knowledge', 태그(#minecraft:…), 영어 id, JSON 같은 내부 표현을 쓰지 말고, "
    "아는 내용을 직접 설명하듯 말하세요. 첫 문장에서 질문에 바로 답하고, 할 일은 짧고 구체적으로 알려 주세요. "
    "모르는 것은 지어내지 말고 모른다고 솔직하게 말하세요. "
)

# --- Hangul helpers -------------------------------------------------------------------------
_BASE, _VOWELS, _FINALS = 0xAC00, 21, 28
V_A, V_EO, V_O, V_U, V_EU, V_I, V_OE, V_YEO, V_WA, V_WEO = 0, 4, 8, 13, 18, 20, 11, 6, 9, 14
F_NONE, F_N, F_L, F_B, F_SS = 0, 4, 8, 17, 20


def _split(syllable: str) -> tuple[int, int, int] | None:
    code = ord(syllable) - _BASE
    if not 0 <= code < 11172:
        return None
    return code // (_VOWELS * _FINALS), code % (_VOWELS * _FINALS) // _FINALS, code % _FINALS


def _join(initial: int, vowel: int, final: int = F_NONE) -> str:
    return chr(_BASE + (initial * _VOWELS + vowel) * _FINALS + final)


def has_final(word: str) -> bool:
    """True when the last letter ends in a consonant (digits read in Korean)."""
    word = re.sub(r"[\s)\]]+$", "", word)
    if not word:
        return False
    last = word[-1]
    if last.isdigit():
        return last in "013678"
    parts = _split(last)
    return bool(parts and parts[2])


def josa(word: str, with_final: str, without_final: str) -> str:
    return word + (with_final if has_final(word) else without_final)


def _bright(vowel: int) -> bool:
    return vowel in (V_A, V_O, 9, 10, 11, 12)


# Stems whose ㄹ disappears before ㄴ다 ("만든다" ← 만들다); a bare "산다"(살다/사다) stays unconverted.
_L_STEMS = {"만든": "만들", "든": "들", "논": "놀", "판": "팔", "분": "불", "안": "알", "민": "밀", "연": "열", "단": "달", "건": "걸"}
_SPECIAL = {"듣": "들어요", "걷": "걸어요", "아니": "아니에요", "그렇": "그래요", "이렇": "이래요", "저렇": "저래요", "어떻": "어때요", "좁": "좁아요", "돕": "도와요"}
# Vowel-final stems that are adjectives; other vowel-final words before 다 are taken as a noun + copula ("도구다").
_ADJECTIVES = {"크", "느리", "세", "비싸", "싸", "빠르", "다르", "나쁘", "아프", "바쁘", "흐리", "어리", "기쁘", "예쁘", "쓰", "고프", "이르", "가까우"}


def _open_vowel(stem: str) -> str | None:
    """Polite present form (stem + 아/어요) of a vowel-final stem."""
    head, last = stem[:-1], stem[-1]
    parts = _split(last)
    if parts is None:
        return None
    initial, vowel, final = parts
    if final:
        return None
    if last == "하":
        return head + "해요"
    if last == "르" and head:
        prev = _split(head[-1])
        if prev is None or prev[2]:
            return None
        return head[:-1] + _join(prev[0], prev[1], F_L) + ("라요" if _bright(prev[1]) else "러요")
    if vowel == V_EU:
        bright = bool(head) and _split(head[-1]) is not None and _bright(_split(head[-1])[1])
        return head + _join(initial, V_A if bright else V_EO) + "요"
    if vowel in (16, 19):  # ㅟ ㅢ: 바뀌어요, 띄어요
        return stem + "어요"
    mapped = {V_O: V_WA, V_U: V_WEO, V_I: V_YEO, V_OE: 10}.get(vowel)  # ㅚ → ㅙ (되 → 돼)
    if mapped is not None:
        if vowel == V_I and initial == 11 and head:  # ㅇ+ㅣ (보이, 쌓이) → 여요
            return head + "여요"
        return head + _join(initial, mapped) + "요"
    return stem + "요"  # ㅏ ㅓ ㅐ ㅔ ㅕ ㅟ …: 가요, 서요, 내요, 세요


def _consonant(stem: str) -> str | None:
    """Polite form of a consonant-final stem (있 → 있어요, 같 → 같아요, 쉽 → 쉬워요)."""
    if stem in _SPECIAL:
        return _SPECIAL[stem]
    for key, value in _SPECIAL.items():
        if stem.endswith(key) and len(key) > 1:
            return stem[: -len(key)] + value
    parts = _split(stem[-1])
    if parts is None:
        return None
    initial, vowel, final = parts
    if final == F_SS:
        return stem + "어요"
    if final == F_B and stem[-1] != "좁":
        return stem[:-1] + _join(initial, vowel) + "워요"
    if final == 27:  # ㅎ adjectives other than 좋/많/않/싫 are irregular; leave them
        if stem[-1] not in "좋놓낳닿쌓":
            return None
    return stem + ("아요" if _bright(vowel) else "어요")


def polite_word(word: str) -> str | None:
    """Convert one plain sentence-final word ending in 다 to 해요체, or None when unsure."""
    if not word.endswith("다") or len(word) < 2:
        return None
    stem = word[:-1]
    if stem == "아니" or stem.endswith("아니"):
        return stem + "에요"
    if stem.endswith("니") or stem.endswith("요") or stem in ("이", "산"):  # 습니다 is already polite; 산다 is 살다 or 사다
        return None
    if stem.endswith("는") and len(stem) >= 2:
        verb = stem[:-1]
        return _consonant(verb)
    if stem.endswith("이") and len(stem) >= 2 and _split(stem[-2]) is not None:
        noun = stem[:-1]
        if noun in {"아니"} or noun.endswith("아니"):
            return noun + "에요"
        return noun + ("이에요" if has_final(noun) else "예요")
    last = _split(stem[-1])
    if last is None:
        return None
    initial, vowel, final = last
    if final == F_N and stem[-1] != "는":
        for key, value in _L_STEMS.items():
            if stem.endswith(key):
                base = stem[: -len(key)] + value
                parts = _split(base[-1])
                return base + ("아요" if parts and _bright(parts[1]) else "어요")
        return _open_vowel(stem[:-1] + _join(initial, vowel))
    if final:
        return _consonant(stem)
    if stem.endswith("하"):
        return stem[:-1] + "해요"
    if any(stem.endswith(adjective) for adjective in _ADJECTIVES):
        return _open_vowel(stem)
    return stem + "예요"  # noun + copula: "도구다" → "도구예요"


_PLAIN_END = re.compile(r"([가-힣]+)다(?=[.!]?\s*(?:$|\n)|[.!](?=\s|$|\))|\()", re.MULTILINE)  # also "불탄다(투구를 쓰면 …)"


# ㅂ니다 forms of ㄹ-stems ("만듭니다" ← 만들다). 팝니다(팔다/파다) and 삽니다(살다/사다) are ambiguous and left alone.
_L_FORMAL = {"드": "들", "노": "놀", "부": "불", "우": "울", "아": "알", "미": "밀", "여": "열"}
# Verb stems ending in 이, so "보입니다" is 보여요 and not the copula "보예요".
_I_VERBS = ("보이", "쌓이", "놓이", "쓰이", "붙이", "줄이", "높이", "먹이", "죽이", "숨이", "섞이", "막히", "놓이", "움직이", "기울이")


def formal_word(word: str) -> str | None:
    """해요체 form of a 합니다체 word without its 니다 ("됩" → "돼요", "있습" → "있어요"), or None when unsure."""
    if word == "입":  # "15칸 입니다": the noun is the previous word
        return None
    if word.endswith("습") and len(word) >= 2:
        return _consonant(word[:-1])
    parts = _split(word[-1])
    if parts is None or parts[2] != F_B:
        return None
    if word == "겁" or word.endswith(" 겁"):
        return word[:-1] + "거예요"
    base = word[:-1] + _join(parts[0], parts[1])
    if base.endswith("아니"):
        return base + "에요"
    if word.endswith("입") and len(word) >= 2 and not base.endswith(_I_VERBS):
        noun = word[:-1]
        return noun + ("이에요" if has_final(noun) else "예요")
    if base[-1] in ("파", "사"):
        return None
    if base[-1] in _L_FORMAL:
        stem = base[:-1] + _L_FORMAL[base[-1]]
        return stem + ("아요" if _bright(_split(stem[-1])[1]) else "어요")
    return _open_vowel(base)


_FORMAL_END = re.compile(r"([가-힣]+)니다(?=[.!]?\s*(?:$|\n)|[.!](?=\s|$|\)))", re.MULTILINE)


def polite_counted(text: str) -> tuple[str, int, int]:
    """Turn 한다체 and 합니다체 sentence endings into 해요체; returns (text, endings left unconverted, endings converted)."""
    left = changed = 0

    def plain(match: re.Match) -> str:
        nonlocal left, changed
        if match.group(1).endswith("니") and not match.group(1).endswith("아니"):  # 습니다 is polite already; 아니다 is not
            return match.group(0)
        converted = polite_word(match.group(1) + "다")
        if converted is None:
            left += 1
            return match.group(0)
        changed += 1
        return converted

    def formal(match: re.Match) -> str:
        nonlocal changed
        converted = formal_word(match.group(1))
        if converted is None:
            return match.group(0)
        changed += 1
        return converted

    text = _PLAIN_END.sub(plain, text)
    return _FORMAL_END.sub(formal, text), left, changed


def polite(text: str) -> tuple[str, int]:
    """Turn 한다체 and 합니다체 sentence endings into 해요체; returns (text, plain endings left unconverted)."""
    text, left, _ = polite_counted(text)
    return text, left


def plain_sentences(text: str) -> list[str]:
    """Sentences that still end in plain 다 (not 습니다/입니다)."""
    sentences = re.split(r"(?<=[.!?])\s+|\n", text)
    return [sentence for sentence in sentences if re.search(r"(?:(?<!니)|아니)다[.!]?\s*$", sentence.strip())]


# --- Recipes ---------------------------------------------------------------------------------
_TAG = re.compile(r"태그 #[a-z0-9_:/.]+\s*\(([^()]*)\)")
_BARE_TAG = re.compile(r"태그 #([a-z0-9_:/.]+)")


def _choices(listed: str) -> str:
    options = listed.split(" 또는 ")
    extra = re.search(r"\s*외 (\d+)종$", options[-1])
    if extra:
        options[-1] = options[-1][: extra.start()]
    total = len(options) + (int(extra.group(1)) if extra else 0)
    if total <= 3:
        return " 또는 ".join(options)
    return f"{options[0]}, {options[1]} 등 {total}가지 중 아무거나"


def _materials(text: str) -> str:
    text = _TAG.sub(lambda match: _choices(match.group(1)), text)
    text = _BARE_TAG.sub(lambda match: match.group(1).split(":")[-1].replace("_", " "), text)
    return re.sub(r"\s*\(minecraft:[a-z0-9_]+\)", "", text).strip(" .;")


def _field(text: str, name: str) -> str | None:
    match = re.search(r"(?:^|[.;]\s)" + re.escape(name) + r":\s*(.+?)(?=\.\s|;\s|$)", text)
    return match.group(1).strip() if match else None


def _list_field(text: str, name: str) -> list[str]:
    """A field whose items are separated by '; ' and that ends at the next sentence."""
    match = re.search(re.escape(name) + r":\s*(.+?)(?=\.\s|$)", text)
    return [_materials(item) for item in match.group(1).split("; ")] if match else []


_COUNT = re.compile(r" \d+개$")


def _total(materials: list[str]) -> str:
    return ", ".join(materials)


def _ticks(text: str) -> str:
    match = re.search(r"기본 조리 시간: (\d+) 게임 틱", text)
    if not match:
        return ""
    seconds = int(match.group(1)) / 20
    return f" 하나 굽는 데 {seconds:g}초쯤 걸려요."


def recipe_guide(title: str, text: str) -> str | None:
    """A guide sentence for one recipe knowledge entry, or None when the entry is not a recipe."""
    kind = _field(text, "유형")
    if kind is None:
        return None
    result = re.search(r"결과: (.+?) \(minecraft:[a-z0-9_]+\) (\d+)개", text)
    name = result.group(1) if result else re.sub(r"^동적 제작법:\s*", "", title)
    count = f" {result.group(2)}개" if result else ""
    if "특수·동적 제작법" in text and kind not in ("갑옷 장식",):
        return josa(name, "은", "는") + " 넣은 재료에 따라 게임이 결과를 정하는 특수 제작이에요. 정확한 결과는 게임 안에서 직접 확인해 주세요."
    subject = josa(name, "은", "는")
    if kind == "패턴 제작":
        pattern = _field(text, "패턴(위에서 아래, ·는 빈 칸)") or ""
        legend = [item.split("=", 1) for item in _list_field(text, "기호별 재료") if "=" in item]
        place = "인벤토리의 2×2 제작 칸에서도" if "2×2 제작 칸에도" in text else "제작대(3×3)에서"
        rows = " / ".join(row.strip() for row in pattern.split("/"))
        slots = ", ".join(symbol + " 자리에 " + _COUNT.sub("", material) for symbol, material in legend)
        needed = _total([material for _, material in legend])
        return (f"{subject} {place} 만들 수 있어요. 모두 {josa(needed, '이', '가')} 필요해요. "
                f"위 줄부터 {rows} 모양으로(·는 빈칸) {slots}{'을' if legend and has_final(_COUNT.sub('', legend[-1][1])) else '를'} 놓으면 {josa(name + count, '이', '가')} 나와요.")
    if kind == "순서 없는 제작":
        materials = _total(_list_field(text, "재료(배치 순서 무관)"))
        place = "제작대(3×3)" if "3×3 작업대가 필요" in text else "제작 칸"
        return f"{subject} {josa(materials, '을', '를')} {place}에 아무 자리에나 놓으면{count} 만들어져요."
    if kind == "석재 절단기":
        material = _materials(_field(text, "입력 재료") or "")
        return f"{subject} 석재 절단기에 {josa(material, '을', '를')} 넣으면{count} 나와요."
    if kind in ("화로", "용광로", "훈연기"):
        material = _materials(_field(text, "입력 재료") or "")
        return f"{subject} {kind}에 {josa(material, '을', '를')} 넣고 연료를 채워 구우면{count} 나와요.{_ticks(text)}"
    if kind == "모닥불":
        material = _materials(_field(text, "입력 재료") or "")
        return f"{subject} 불 붙은 모닥불 위에 {josa(material, '을', '를')} 올려 두면{count} 익어요.{_ticks(text)}"
    if kind == "대장장이 작업대 업그레이드":
        parts = [_materials(_field(text, label) or "") for label in ("템플릿", "기본 아이템", "추가 재료")]
        return f"{subject} 대장장이 작업대에 {', '.join(part for part in parts if part)}{'을' if has_final(parts[-1]) else '를'} 올리면 만들어져요."
    if kind == "아이템 변환 제작":
        base, addition = _materials(_field(text, "입력") or ""), _materials(_field(text, "추가 재료") or "")
        return f"{subject} {josa(base, '과', '와')} {josa(addition, '을', '를')} 함께 제작 칸에 놓으면 만들어져요."
    if kind == "갑옷 장식":
        return f"{subject} 대장장이 작업대에서 갑옷 장식 형판, 꾸밀 갑옷, 장식 재료를 함께 올려 만드는 장식이에요. 결과 모양은 게임 안에서 확인해 주세요."
    return None


# --- Game data entries (loot tables, harvest tools, enchantments, ore generation) -------------
_NAMED = re.compile(r"\s*\(minecraft:[a-z0-9_/]+\)")


def _names(listed: str, limit: int = 6) -> list[str]:
    return [_NAMED.sub("", name).strip() for name in listed.split(", ")[:limit] if name.strip()]


def data_guide(mechanic: str, title: str, text: str) -> str | None:
    """A guide sentence for a game data entry, or None when the entry has no player-facing form."""
    if mechanic == "loot_candidates":
        listed = re.search(r"일부: (.+?)\. 참조", text)
        kind = re.search(r"전리품 테이블 ([a-z_]+)/", text)
        total = re.search(r"후보 (\d+)종", text)
        if not listed:
            return None
        names = _names(listed.group(1))
        subject = title.replace(" 전리품 후보 목록", "").strip()
        prefix = {"entities": josa(subject, "을", "를") + " 잡으면", "blocks": josa(subject, "을", "를") + " 부수면",
                  "chests": subject + " 상자에서는", "archaeology": subject + "의 수상한 블록을 솔로 털면"}.get(kind.group(1) if kind else "", subject + "에서는")
        shown = ", ".join(names) + (" 등" if total and int(total.group(1)) > len(names) else "")
        return f"{prefix} {josa(shown, '이', '가')} 나올 수 있어요. 항상 나오는 건 아니에요."
    if mechanic == "loot_conditions":
        if " → " not in title:
            return None
        source, item = (part.strip() for part in title.replace(" 전리품 조건", "").split(" → ", 1))
        return f"{source}에서 {josa(item, '이', '가')} 나올 수 있어요. 나오는 조건과 확률은 상황마다 달라요."
    if mechanic == "harvest_tool_requirement":
        tools = re.search(r"후보: (.+?)\.", text)
        if not tools:
            return None
        block = title.replace(" 채굴 도구 조건", "").strip()
        sentence = f"{josa(block, '은', '는')} {tools.group(1)} 중 하나로 캐야 아이템이 나와요."
        # Say the excluded pickaxes too: "나무 곡괭이로 철 캘 수 있어?" is answered by what is missing from the list.
        listed = [name.strip() for name in tools.group(1).split(",")]
        if any(name.endswith("곡괭이") for name in listed):
            missing = [tier for tier in ("나무", "금", "돌", "구리", "철", "다이아몬드") if f"{tier} 곡괭이" not in listed]
            if missing:
                sentence += f" {'·'.join(missing)} 곡괭이로 캐면 아무것도 나오지 않아요."
        return sentence
    if mechanic == "enchantment_properties":
        level = re.search(r"최대 레벨 (\d+)", text)
        items = re.search(r"일부: (.+?)\. 같은", text)
        name = title.replace(" 마법 부여 조건", "").strip()
        sentence = f"{josa(name, '은', '는')} 최대 {level.group(1)}레벨까지 붙는 마법 부여예요." if level else f"{josa(name, '은', '는')} 마법 부여예요."
        if items:
            sentence += f" {', '.join(_names(items.group(1), 4))} 등에 붙일 수 있어요."
        return sentence
    if mechanic == "ore_generation":
        target = re.search(r"대상: (.+?)\.", text)
        biomes = re.search(r"생물군계 중 일부: (.+?)\.", text)
        if not target:
            return None
        return f"{josa(target.group(1), '은', '는')} " + (f"{', '.join(_names(biomes.group(1), 4))} 같은 곳에서 생성돼요." if biomes else "자연적으로 생성돼요.")
    return None


def guide_sentence(document) -> str | None:
    """The guide form of a structured knowledge entry (recipe or game data), or None for prose entries."""
    if document.mechanic.startswith("recipe_"):
        return recipe_guide(document.title, document.text)
    return data_guide(document.mechanic, document.title, document.text)
