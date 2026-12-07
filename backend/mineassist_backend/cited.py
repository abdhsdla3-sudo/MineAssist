"""Cited answers: every sentence carries a verbatim quote of its evidence, and code checks the quote.

On the 2026-11-21 fresh questions, 5 of 8 wrong answers had the right knowledge document and the
model reversed or mixed it (docs/knowledge/GAP_FILL_2026-11-21.md). Asking for a copied quote per
sentence lets the backend check, without another model, that the quote really is in the evidence,
that the sentence did not flip a direction word of its quote, and that its numbers come from the
evidence. A passing sentence is still not proven correct: a faithful-looking paraphrase can be wrong.
"""
from __future__ import annotations

import json
import os
import re
from difflib import SequenceMatcher

from .llm import LLMUnavailableError

OBSERVATION = "observation"

CITED_SCHEMA = {
    "type": "object",
    "properties": {
        "sentences": {
            "type": "array", "minItems": 1, "maxItems": 6,
            "items": {
                "type": "object",
                "properties": {"text": {"type": "string"}, "evidence": {"type": "string"}, "source": {"type": "string"}},
                "required": ["text", "evidence", "source"],
            },
        },
    },
    "required": ["sentences"],
}

CITED_RULES = (
    " 출력 형식: JSON {\"sentences\":[{\"text\":답 문장,\"evidence\":근거 원문,\"source\":근거 id}]}. 문장은 3~5개입니다. "
    "evidence에는 그 문장의 근거를 knowledge 항목의 text 또는 assessment.summary에서 연속된 원문 그대로 10~80자 복사하세요. "
    "문서 제목이 아니라 본문 문장을 복사하세요. 요약하거나 단어를 바꾸지 말고, 한글 원문 그대로 복사만 하세요. source에는 그 knowledge의 id를, player·assessment 같은 관측 데이터에서 복사했으면 \"observation\"을 쓰세요. "
    "text는 evidence의 뜻을 바꾸지 말고 플레이어에게 말하듯 해요체로 쉽게 풀어 쓰세요(evidence는 원문 그대로 두고 text만 해요체로). 부정·방향(위/아래, 앞/뒤)·순서·수치를 바꾸지 마세요. "
    "근거 원문을 복사할 수 없는 내용은 쓰지 마세요. 근거가 부족하면 잘 모른다고 솔직히 말하는 문장 하나에 가장 가까운 원문을 붙이세요."
)

# Pairs of opposite direction/quantity words. A sentence that uses one side while its own
# quote uses only the other side reversed the quote (8B wrote "위 블록" for a note block's "아래 블록").
_WORD = r"(?<![가-힣]){}(?:에|에서|으로|로|의|쪽|은|는|이|가|을|를|도|\s|$)"
OPPOSITES = (
    ("위", re.compile(_WORD.format("위")), "아래", re.compile(_WORD.format("아래"))),
    ("앞", re.compile(_WORD.format("앞")), "뒤", re.compile(_WORD.format("뒤"))),
    ("왼쪽", re.compile("왼쪽"), "오른쪽", re.compile("오른쪽")),
    ("늘어남", re.compile(r"늘어|늘린|증가|많아"), "줄어듦", re.compile(r"줄어|줄인|감소|적어")),
    ("높음", re.compile(r"높[은아게다]"), "낮음", re.compile(r"낮[은아게다]")),
    ("먼저", re.compile(r"먼저|이전에|전에"), "나중", re.compile(r"나중|이후에|다음에")),
)
NUMBER = re.compile(r"\d+(?:[.,]\d+)?")
_DROP = re.compile(r"[\s.,!?·'\"“”‘’()\[\]{}:;~\-–—/]")


def answer_format() -> str:
    """"pick" (default since round 5: the model only chooses knowledge sentences), "cited" or "free"; read per call so evaluations can compare them."""
    value = os.environ.get("MINEASSIST_ANSWER_FORMAT", "pick").strip().lower()
    return value if value in {"cited", "free", "pick"} else "pick"


def _norm(value: str) -> str:
    return _DROP.sub("", value).casefold()


def _numbers(value: str) -> set[str]:
    return {number.replace(",", "") for number in NUMBER.findall(value)}


def _locate(needle: str, corpus: dict[str, str]) -> tuple[list[str], str]:
    """Sources containing the quote, and the evidence text actually matched.

    8B sometimes corrupts a few characters while copying in JSON mode ("신号", "고yangi", a stray
    "<tool_call>"), so a quote also counts when one contiguous run of the source covers most of it.
    """
    if len(needle) < 6:  # a bare title or word is not evidence for a sentence
        return [], ""
    exact = [key for key, value in corpus.items() if needle in value]
    if exact:
        return exact, needle
    if len(needle) < 10:
        return [], ""
    for key, value in corpus.items():
        anchor = SequenceMatcher(None, needle, value, autojunk=False).find_longest_match(0, len(needle), 0, len(value))
        if anchor.size < 5:
            continue
        start = max(0, anchor.b - anchor.a - 5)
        window = value[start:start + len(needle) + 10]
        covered = sum(block.size for block in SequenceMatcher(None, needle, window, autojunk=False).get_matching_blocks())
        if covered >= 0.8 * len(needle):
            return [key], window
    return [], ""


def flipped_words(text: str, evidence: str) -> list[str]:
    flips = []
    for left, left_pattern, right, right_pattern in OPPOSITES:
        for said, said_pattern, quoted_pattern, quoted in ((left, left_pattern, right_pattern, right), (right, right_pattern, left_pattern, left)):
            if said_pattern.search(text) and not quoted_pattern.search(text) and quoted_pattern.search(evidence) and not said_pattern.search(evidence):
                flips.append(f"{quoted}→{said}")
    return flips


def verify_cited(raw: str, evidence: dict[str, str]) -> tuple[str, list[dict], list[dict]]:
    """Return (answer, removed sentences, kept citations). evidence maps a source id to its text."""
    try:
        plan = json.loads(raw)
        rows = plan["sentences"]
        if not isinstance(rows, list) or not rows:
            raise ValueError
    except (ValueError, TypeError, KeyError):
        raise LLMUnavailableError("Cited answer is not the requested JSON") from None
    corpus = {key: _norm(value) for key, value in evidence.items()}
    all_numbers = set().union(*(_numbers(value) for value in evidence.values())) if evidence else set()
    kept: list[str] = []
    removed: list[dict] = []
    citations: list[dict] = []
    for row in rows[:6]:
        if not isinstance(row, dict):
            continue
        text = str(row.get("text", "")).strip()
        quote = str(row.get("evidence", "")).strip()
        source = str(row.get("source", "")).strip()
        if not text:
            continue
        checks = []
        found, _ = _locate(_norm(quote), corpus)
        if not found:
            checks.append("cite:quote_not_found")
        else:
            checks += ["cite:flipped:" + flip for flip in flipped_words(text, quote)]
            unsupported = sorted(_numbers(text) - _numbers(quote) - all_numbers)
            checks += ["cite:number:" + number for number in unsupported]
        if checks:
            removed.append({"sentence": text, "checks": checks, "evidence": quote[:200], "source": source[:80]})
            continue
        kept.append(text if re.search(r"[.!?]$", text) else text + ".")
        citations.append({"sentence": text, "evidence": quote[:200], "source": source if source in found else found[0]})
    return " ".join(kept), removed, citations
