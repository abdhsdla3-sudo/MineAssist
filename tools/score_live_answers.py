"""Score tools/live_answer_eval.py runs with the fixed rubric in sources/live-qa-rubric.json.

Usage: py -3 -X utf8 tools/score_live_answers.py <run.json> [<run.json> ...] [--json out.json]
Prints per-run grade counts by area, response-time statistics, and cases whose grade
differs between runs (instability). Only the model-written part of an answer is graded.
"""
from __future__ import annotations

import json
import re
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUBRIC = json.loads((ROOT / "sources/live-qa-rubric.json").read_text(encoding="utf-8"))["cases"]
GRADES = ("correct", "partial", "wrong", "no_answer")


def model_text(row: dict) -> str:
    answer = row.get("answer") or ""
    return answer.split("AI 설명:", 1)[1] if "AI 설명:" in answer else answer


def grade(row: dict) -> tuple[str, list[str]]:
    if row.get("area") == "목표 해석":
        return ("correct" if row["outcome"] == "correct_goal" else "wrong"), []
    if row["outcome"] != "generated":
        return "no_answer", [row["outcome"]]
    rule = RUBRIC.get(row["case"])
    if rule is None:
        raise KeyError(f"No rubric for case {row['case']}")
    text = model_text(row)
    notes = [f"forbid:{pattern}" for pattern in rule["forbid"] if re.search(pattern, text)]
    missing = [group[0] for group in rule["must"] if not any(re.search(pattern, text) for pattern in group)]
    notes += [f"missing:{pattern}" for pattern in missing]
    if any(note.startswith("forbid:") for note in notes) or len(missing) == len(rule["must"]):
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
            if row["grade"] != "correct":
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
