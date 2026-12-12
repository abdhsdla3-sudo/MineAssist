"""Score tools/live_answer_eval.py runs with the fixed rubric in sources/live-qa-rubric.json.

Usage: py -3 -X utf8 tools/score_live_answers.py <run.json> [<run.json> ...] [--json out.json]
Prints per-run grade counts by area, response-time statistics, and cases whose grade
differs between runs (instability). Only the model-written part of an answer is graded.

Grading, strictest first:
- wrong: a rubric forbid pattern, a known false claim (fact_guard.FALSE_CLAIMS), or an item the
  player is said to have but does not (fact_guard.unowned_items) is in the visible answer, or every
  required point is missing. A factual error is never graded partial.
- partial: some required points are missing, no detected factual error.
Review flags do not change the grade; a person or Claude must read them:
- review:name: a "<word> 블록/주괴/..." name found in neither the 1.21.10 item names nor the knowledge.
- review:number: a number that is in none of the cited sources, the code summary, or the question.
- guard: sentences the Backend already removed (answerChecks); the model wrote them, the player did not see them.
Cases without a rubric entry (e.g. held-out questions) are graded on the checks alone: "unrubricated".
"""
from __future__ import annotations

import json
import re
import statistics
import sys
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "tools")]
from mineassist_backend import fact_guard  # noqa: E402
from mineassist_backend.rag import load_documents  # noqa: E402

RUBRIC = json.loads((ROOT / "sources/live-qa-rubric.json").read_text(encoding="utf-8"))["cases"]
GRADES = ("correct", "partial", "wrong", "no_answer", "unrubricated")
NAME_SUFFIX = r"(?:블록|주괴|갑옷|물약|포션|막대기?|가루|광석|조각|곡괭이|양동이|상자|횃불|도끼|삽|괭이|진주|눈)"
NOT_A_NAME_WORD = re.compile(r"(?:을|를|이|가|은|는|의|에|로|와|과|도|만|한|운|인|된|던|할|일|용|형|같은|많은|여러|다른|현재|가장|추가|예비|일반|모든|새|면|고|서|며|여|해|게|지|다|요|니|데|든|나|록|히)$")


@lru_cache(maxsize=1)
def corpus() -> tuple[dict[str, str], str]:
    documents = load_documents()
    by_id = {document.document_id: document.text for document in documents}
    names = set(fact_guard.name_table().ids_by_name)
    text = "\n".join([*(f"{d.title} {d.text} {' '.join(d.keywords)}" for d in documents), *names])
    return by_id, text


def player_stacks(state: str | None) -> list[dict] | None:
    if not state:
        return None
    import live_answer_eval  # noqa: PLC0415 - imported lazily; it defines the synthetic player states
    player = live_answer_eval.STATES[state]
    stacks = [player["mainHand"], player["offHand"], *(slot["item"] for slot in player["inventory"]), *player["equipment"].values()]
    return [stack for stack in stacks if stack["id"] != "minecraft:air" and stack["count"] > 0]


def owned_items(state: str | None):
    stacks = player_stacks(state)
    if stacks is None:
        return None
    return {stack["id"] for stack in stacks}, {stack["displayName"] for stack in stacks}


def review_flags(row: dict, text: str) -> list[str]:
    by_id, everything = corpus()
    flags = []
    for match in re.finditer(r"([가-힣]+)\s([가-힣]*" + NAME_SUFFIX + r")(?![가-힣])", text):
        word, name = match.group(1), match.group(0)
        if not NOT_A_NAME_WORD.search(word) and name not in everything:
            flags.append(f"review:name:{name}")
    grounding = " ".join([*(by_id.get(source, "") for source in row.get("sources") or []), _old_lead(row.get("answer") or ""), row.get("question") or "",
                          *(f"{s['count']} {s['maxDamage'] - s['damage']} {s['maxDamage']}" for s in player_stacks(row.get("state")) or [])])
    grounding = re.sub(r"\s*[x×]\s*", "x", grounding)
    for match in re.finditer(r"(?<![\d.])\d+(?:\.\d+)?(?:\s*[x×]\s*\d+)?(?![\d.])", text):
        number = re.sub(r"\s*[x×]\s*", "x", match.group(0))
        if "x" not in number and float(number) <= 3:
            continue
        if not re.search(r"(?<![\d.])" + re.escape(number) + r"(?![\d])", grounding):
            flags.append(f"review:number:{number}")
    return list(dict.fromkeys(flags))


def _old_lead(answer: str) -> str:
    """Before 2026-11-21 answers began with a "확인:" part (code facts) followed by "AI 설명:"; newer answers have no headers."""
    return answer.split("AI 설명:", 1)[0] if "AI 설명:" in answer else ""


def model_text(row: dict) -> str:
    answer = row.get("answer") or ""
    return answer.split("AI 설명:", 1)[1] if "AI 설명:" in answer else answer


def grade(row: dict) -> tuple[str, list[str]]:
    if row.get("area") == "목표 해석":
        return ("correct" if row["outcome"] == "correct_goal" else "wrong"), []
    if row["outcome"] != "generated":
        return "no_answer", [row["outcome"]]
    text = model_text(row)
    owned = owned_items(row.get("state"))
    errors = [note for sentence in fact_guard.sentences(text) for note in fact_guard.check_sentence(sentence, owned)]
    notes = list(dict.fromkeys(errors))
    notes += [f"guard:{check}" for removed in (row.get("answerChecks") or {}).get("removedSentences", []) for check in removed["checks"]]
    notes += review_flags(row, text)
    rule = RUBRIC.get(row["case"])
    if rule is None:
        return ("wrong" if errors else "unrubricated"), notes
    notes += [f"forbid:{pattern}" for pattern in rule["forbid"] if re.search(pattern, text)]
    missing = [group[0] for group in rule["must"] if not any(re.search(pattern, text) for pattern in group)]
    notes += [f"missing:{pattern}" for pattern in missing]
    if errors or any(note.startswith("forbid:") for note in notes) or len(missing) == len(rule["must"]):
        return "wrong", notes
    return ("partial" if missing else "correct"), notes


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, round(fraction * (len(ordered) - 1)))]


def summarize(path: Path) -> dict:
    run = json.loads(path.read_text(encoding="utf-8"))
    rows = []
    for row in run["results"]:
        result, notes = grade(row)
        rows.append({"case": row["case"], "area": row["area"], "grade": result, "notes": notes, "seconds": row["seconds"],
                     "llmMs": (row.get("timings") or {}).get("llmMs"), "backendMs": (row.get("timings") or {}).get("backendTotalMs")})
    areas: dict[str, dict[str, int]] = {}
    for row in rows:
        areas.setdefault(row["area"], dict.fromkeys(GRADES, 0))[row["grade"]] += 1
    seconds = [row["seconds"] for row in rows]
    llm = [row["llmMs"] / 1000 for row in rows if row["llmMs"]]
    return {"file": str(path), "model": run.get("model"), "cases": len(rows),
            "totals": {g: sum(1 for row in rows if row["grade"] == g) for g in GRADES}, "areas": areas,
            "latency": {"mean": statistics.fmean(seconds), "p50": percentile(seconds, 0.5), "p95": percentile(seconds, 0.95), "max": max(seconds),
                        "llmMean": statistics.fmean(llm) if llm else None},
            "rows": rows}


def main(argv: list[str]) -> None:
    out = None
    if "--json" in argv:
        index = argv.index("--json")
        out = Path(argv[index + 1])
        argv = argv[:index] + argv[index + 2:]
    summaries = [summarize(Path(arg)) for arg in argv]
    for summary in summaries:
        totals, latency = summary["totals"], summary["latency"]
        print(f"\n{summary['file']} [{summary['model']}] {summary['cases']} cases")
        print("  " + "  ".join(f"{g}={totals[g]}" for g in GRADES)
              + f"  | 응답 평균 {latency['mean']:.1f}s p50 {latency['p50']:.1f}s p95 {latency['p95']:.1f}s 최대 {latency['max']:.1f}s"
              + (f" | LLM 평균 {latency['llmMean']:.1f}s" if latency["llmMean"] else ""))
        for area, counts in summary["areas"].items():
            print(f"  {area}: " + " ".join(f"{g}={counts[g]}" for g in GRADES if counts[g]))
        for row in summary["rows"]:
            if row["grade"] != "correct" or row["notes"]:
                print(f"    {row['grade']:9} {row['case']}: {'; '.join(row['notes'])}")
    if len(summaries) > 1:
        by_case: dict[str, list[str]] = {}
        for summary in summaries:
            for row in summary["rows"]:
                by_case.setdefault(row["case"], []).append(row["grade"])
        unstable = {case: grades for case, grades in by_case.items() if len(set(grades)) > 1}
        print(f"\n실행 간 등급이 달라진 문항 {len(unstable)}개")
        for case, grades in unstable.items():
            print(f"  {case}: {' / '.join(grades)}")
    if out:
        out.write_text(json.dumps(summaries, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1:])
