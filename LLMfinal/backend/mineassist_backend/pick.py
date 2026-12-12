"""Pick answers: the model only chooses knowledge sentences; code shows them unchanged in the guide voice.

Round 3 (docs/knowledge/GUIDE_VOICE_2026-11-21.md) showed the cited format still lets 8B rewrite a
correct quote into a wrong sentence: a dropped condition ("성급함 II"), a reversed negation (trial
chamber keys) or an added "만". Choosing cannot change meaning. A first version also let the model
write one "bridge" sentence tying the picks to the player's observations; on round 4 most bridges were
wrong ("철 투구를 착용하고 있으므로 시선으로 인한 적대를 방지할 수 있어요"), so the model now only picks.
Observations a guide must mention (low health, supplies, the pickaxe in hand) come from code instead.
"""
from __future__ import annotations

import json
import re

from .guide_voice import guide_sentence, polite
from .korean import normalize_question
from .llm import LLMUnavailableError

PICK_SCHEMA = {
    "type": "object",
    "properties": {
        "picks": {"type": "array", "maxItems": 4, "items": {"type": "string"}},
    },
    "required": ["picks"],
}

PICK_RULES = (
    " 이번에는 답을 직접 쓰지 말고 고르세요. sentences는 미리 검토한 문장 목록이에요. "
    "questionMeaning이 있으면 질문의 줄임말·다른 이름을 풀어 쓴 것이니 함께 보세요. "
    "질문에 직접 답하는 문장의 id를 1~4개, 플레이어가 읽기 좋은 순서로 picks에 넣으세요. 질문과 관련 없는 문장은 고르지 마세요. "
    "질문에 답하는 문장이 하나도 없으면 picks를 빈 배열로 두세요. "
    "JSON {\"picks\": [문장 id]}만 출력하세요."
)

# Guidance written for the model, not for players ("…라고 설명하지 않는다"), and raw data headers.
_NOT_FOR_PLAYERS = re.compile(r"(?:설명|안내|단정|가정|표현|판정|계산)하지\s*않|이\s*(?:문서|자료|항목|태그 자료)|범위\s*밖|별도(?:다|이다|예요|입니다)|^(?:Minecraft\s*)?Java\s*1\.21|(?:설명|안내)한다\.?$|추측하지\s*않|관측하지\s*않았다면|(?:질문|답변)(?:은|에는|에서는)[^.]{0,60}답한다")  # "…를 구분한다" sentences often carry the fact itself, so they stay
_RAW_DATA = re.compile(r"minecraft:|[a-z]{3,}|후보 목록|선택 후보|추첨|백분율|참조 태그")
_SPLIT = re.compile(r"(?<=[.!?])\s+")
MAX_CANDIDATES = 40


def candidate_sentences(sources) -> list[dict]:
    """Player-facing sentences of the retrieved knowledge, each with an id the model can pick."""
    candidates, seen = [], set()
    for doc_index, hit in enumerate(sources, 1):
        document = hit.document
        told = guide_sentence(document)
        if told is not None:
            pieces = [told]
        elif document.document_id.startswith("game_") or document.mechanic.startswith("recipe_"):
            pieces = []
        else:
            pieces = [piece.strip() for piece in _SPLIT.split(document.text) if piece.strip()]
        number = 0
        last = None  # this document's previous candidate
        topic = _topic(pieces[0]) if pieces else None
        for index, piece in enumerate(pieces):
            # "Java 1.21.10 철 농장은 …" states the fact with a version label in front; keep the fact.
            piece = _VERSION_LABEL.sub("", piece)
            if _NOT_FOR_PLAYERS.search(piece) or _RAW_DATA.search(piece) or len(piece) < 8 or piece in seen:
                last = None
                continue
            seen.add(piece)
            if _LEANS_ON_PREVIOUS.match(piece):
                # "하지만 근처에서 상자를 열면…" alone reads as a different rule; keep it with the sentence it qualifies.
                if last is not None:
                    last["text"] = f"{last['text']} {piece}"[:400]
                continue
            if (index and topic and not piece.startswith(topic[1]) and not re.search(re.escape(topic[1]) + r"(?:은|는|이|가)\s", piece)
                    and not _HAS_SUBJECT.search(piece) and _OWN_ACTION.search(piece)):
                # "주민을 공격해 좀비 주민으로 만들 수 있다" picked alone reads as advice to the player:
                # say whose sentence it is ("좀비는 …").
                piece = f"{topic[0]} {piece}"
            number += 1
            last = {"id": f"k{doc_index}-{number}", "text": piece[:300], "source": document.document_id}
            candidates.append(last)
            if len(candidates) >= MAX_CANDIDATES:
                return candidates
    return candidates


_VERSION_LABEL = re.compile(r"^(?:Minecraft\s*)?Java\s*1\.21(?:\.\d+)?\s+(?=[가-힣])")

# Sentences that only make sense after the one before them.
_LEANS_ON_PREVIOUS = re.compile(r"(?:하지만|그러나|그런데|즉|또한|또|그래서|따라서|반면|이때|이 경우|그러면|대신|단)[,\s]")
# A word marked as subject or topic ("드라운드가", "네더라이트 아이템은"), not "에서는"/"썩은"-like forms.
_HAS_SUBJECT = re.compile(r"(?<![가-힣])(?![가-힣]*(?:에서는|에는|으로는|로는|때는|에게는|와는|과는)\s)"
                          r"(?!(?:썩은|작은|같은|높은|낮은|많은|좋은|넓은|깊은|짧은|붉은|검은|푸른|얕은|좁은|적은|맑은|늙은|젊은|굳은|묽은|다른|모든|이런|그런)\s)"
                          r"[가-힣]{1,10}(?:은|는|이|가)\s")
# Only what the subject itself does gets the subject back. Instructions to the player ("…을 준비한다",
# "…로 독을 없앨 수 있다") would change meaning with a mob in front of them.
_OWN_ACTION = re.compile(r"(?:공격한다|떨어뜨린다|준다|부술 수 있다|만들 수 있다|불탄다|소환한다|쏜다|회복한다|자란다)\.?$")
# "좀비는 …", "철 골렘은 …": the subject a document's first sentence is about.
_TOPIC = re.compile(r"^((?:[가-힣A-Za-z]+\s)?([가-힣A-Za-z]+))(은|는)\s")


def _topic(first_sentence: str) -> tuple[str, str] | None:
    """(the subject with its particle, the word to look for), e.g. ("철 골렘은", "골렘")."""
    match = _TOPIC.match(first_sentence)
    if match is None or re.search(r"(?:에서|에게|으로|로|에)$", match.group(1).split(" ")[0]) or len(match.group(2)) < 2:
        return None
    return match.group(0).strip(), match.group(2)


def pick_prompt(context_json: str, candidates: list[dict]) -> str:
    """The usual context (question, player, checks) with the knowledge replaced by pickable sentences."""
    context = json.loads(context_json)
    context.pop("knowledge", None)
    # Show the model the question with aliases resolved ("위치는 어떻게 상대해?" → "마녀는 …"), or it may
    # not connect the player's word to the sentences that search found with the alias.
    question = str(context.get("question") or "")
    meaning = normalize_question(question)
    if meaning != re.sub(r"\s+", " ", question).strip().casefold():
        context["questionMeaning"] = meaning
    context["sentences"] = [{"id": item["id"], "text": item["text"]} for item in candidates]
    return json.dumps(context, ensure_ascii=False, separators=(",", ":"))


def verify_pick(raw: str, candidates: list[dict]) -> tuple[list[dict], list[dict]]:
    """Return (picked candidates, removed ids). Raises LLMUnavailableError on a reply that is not the JSON."""
    try:
        picks = json.loads(raw)["picks"]
        if not isinstance(picks, list):
            raise ValueError
    except (ValueError, TypeError, KeyError):
        raise LLMUnavailableError("Pick answer is not the requested JSON") from None
    by_id = {item["id"]: item for item in candidates}
    picked, removed = [], []
    for pick in picks[:4]:
        item = by_id.get(str(pick).strip())
        if item is None:
            removed.append({"sentence": str(pick)[:40], "checks": ["pick:unknown_id"]})
        elif item not in picked:
            picked.append(item)
    return picked, removed


def picked_text(picked: list[dict]) -> str:
    return " ".join(polite(item["text"])[0] for item in picked)


NOTHING_PICKED = "그 질문에 딱 맞는 내용은 아직 제가 잘 몰라요. 아이템·몹·블록 이름을 넣어서 조금 더 구체적으로 물어봐 주세요."
