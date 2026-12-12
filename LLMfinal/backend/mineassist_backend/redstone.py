"""Compare measured Boolean behavior with a player-confirmed learning goal."""
from __future__ import annotations

import re
from .models import ParsedRequest

REDSTONE_ROLES = frozenset({"LEVER", "REDSTONE_WIRE", "REDSTONE_TORCH", "REPEATER", "COMPARATOR", "REDSTONE_LAMP"})


def is_redstone_context(request: ParsedRequest) -> bool:
    if request.structure is None:
        return False
    if request.redstone is not None:
        return True
    target = request.structure.target.block_id
    target_is_component = any(block.block_id == target and block.role in REDSTONE_ROLES for block in request.structure.blocks)
    return target_is_component or bool(request.structure.blocks) and all(block.role in REDSTONE_ROLES for block in request.structure.blocks)


def expected_output(goal: str, a: bool, b: bool = False) -> bool:
    if goal == "NOT":
        return not a
    if goal == "AND":
        return a and b
    if goal == "OR":
        return a or b
    raise ValueError("Unsupported logic goal")


def assess_redstone(request: ParsedRequest) -> dict | None:
    lesson = request.redstone
    if lesson is None:
        return None
    rows = [{"a": row.a, "b": row.b, "observed": row.output,
             "expected": expected_output(lesson.goal, row.a, row.b)} for row in lesson.observations]
    mismatch = [row for row in rows if row["observed"] != row["expected"]]
    required = 2 if lesson.goal == "NOT" else 4
    complete = len(rows) == required
    matching = []
    if complete:
        candidates = ("NOT",) if lesson.goal == "NOT" else ("AND", "OR")
        matching = [goal for goal in candidates if all(row["observed"] == expected_output(goal, row["a"], row["b"]) for row in rows)]
    summary = f"목표 {lesson.goal}, 입력 조합 {len(rows)}/{required}개를 관측했습니다."
    if mismatch:
        summary += f" 목표와 출력이 다른 조합 {len(mismatch)}개를 확인했습니다."
        for row in mismatch:
            summary += f" A={int(row['a'])}" + ("" if lesson.goal == "NOT" else f", B={int(row['b'])}")
            summary += f"에서 예상 {int(row['expected'])}, 실제 {int(row['observed'])}입니다."
    elif complete:
        summary += " 검사한 모든 입력 조합에서 목표 출력과 일치합니다."
    else:
        summary += " 관측이 부족하므로 목표 동작 충족 여부를 확정하지 않습니다."
    if matching:
        summary += f" 관측한 진리표는 {'/'.join(matching)} 조건과 일치합니다."
    missing = [{"a": a, "b": b} for a in (False, True) for b in ((False,) if lesson.goal == "NOT" else (False, True))
               if not any(row["a"] == a and row["b"] == b for row in rows)]
    return {"goal": lesson.goal, "rows": rows, "complete": complete, "mismatchCount": len(mismatch),
            "matchesObservedTruthTable": matching, "missingInputs": missing, "summary": summary}


def component_context(request: ParsedRequest) -> list[dict]:
    if request.structure is None:
        return []
    names = {"LEVER": "레버", "REDSTONE_WIRE": "레드스톤 가루", "REDSTONE_TORCH": "레드스톤 횃불",
             "REPEATER": "중계기", "COMPARATOR": "비교기", "REDSTONE_LAMP": "레드스톤 램프"}
    blocks = [block for block in request.structure.blocks if block.role in REDSTONE_ROLES]
    return [{"componentIndex": index, "kind": names[block.role], "blockId": block.block_id, "position": {"x": block.position.x, "y": block.position.y, "z": block.position.z},
             "properties": dict(block.properties)} for index, block in enumerate(blocks)]


def explanation_is_grounded(answer: str, request: ParsedRequest) -> bool:
    """Reject obvious repairs of nonexistent parts, not a general factuality proof."""
    observed = {block.role for block in request.structure.blocks}
    # A real recurring error: vanilla lamps do not have an intrinsic wear/failure state.
    for match in re.finditer(r"(?:램프(?:\s*자체)?(?:가|의)?\s*(?:고장|마모|불량)|램프\s*자체(?:의|에)?\s*(?:문제|결함|이상)|lamp\s+(?:itself\s+)?(?:is\s+)?(?:broken|faulty|worn))", answer.casefold()):
        following = answer[match.end():match.end() + 24]
        if not any(negation in following for negation in ("아니", "않", "없", "단정하지")):
            return False
    names = {"REPEATER": ("중계기", "repeater"), "COMPARATOR": ("비교기", "comparator"),
             "REDSTONE_TORCH": ("횃불", "torch")}
    for sentence in re.split(r"[.。\n]", answer.casefold()):
        for role, aliases in names.items():
            if role not in observed and any(alias in sentence for alias in aliases):
                if any(action in sentence for action in ("방향", "잠금", "재배치", "고장", "점검", "확인", "문제")) and "추가" not in sentence:
                    # "횃불 고장의 증거가 아닙니다" denies the fault; only an asserted one is unsupported.
                    if re.search(r"(?:" + "|".join(aliases) + r").{0,12}(?:고장|문제).{0,12}(?:아니|아닙|않|없|단정하지)", sentence):
                        continue
                    return False
    return True
