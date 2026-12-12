"""Rounds of never-seen questions from sources/eval-question-bank.json, so accuracy is re-measured on fresh questions.

A round is frozen (its question ids written to sources/eval-rounds.json) before any answer is generated.
Once its answers are used to change knowledge, prompts or code, mark it consumed; `new` never reuses a
question that appeared in any earlier round. Each question has two phrasings (standard and casual), and a
round can be run several times with a raised temperature, so the report shows how much the answer for
the same question varies, not just one sample.

Usage (from the project root):
  py -3 -X utf8 tools/eval_rounds.py new <count> [seed]
  py -3 -X utf8 tools/eval_rounds.py run <round-id> <out.json> [--format cited|free|none] [--rewrite on|off] [--temperature T] [--repeat K] [--standard-only]
  (--format none runs without the model: the player sees the retrieved knowledge text only)
  py -3 -X utf8 tools/eval_rounds.py report <out.json> [more.json ...]
  py -3 -X utf8 tools/eval_rounds.py consume <round-id> <why>
"""
from __future__ import annotations

import datetime
import json
import os
import random
import re
import subprocess
import sys
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BANK = ROOT / "sources/eval-question-bank.json"
LEDGER = ROOT / "sources/eval-rounds.json"
sys.path.insert(0, str(Path(__file__).resolve().parent))
import live_answer_eval as live  # noqa: E402  (shares states, HTTP helpers and the case runner)
sys.path.insert(0, str(ROOT / "backend"))
from mineassist_backend.guide_voice import plain_sentences  # noqa: E402

# Wording a guide would not say to a player: answer headers, raw recipe fields, tags, ids, "the document says".
ROBOTIC = re.compile(r"확인:|AI 설명:|원본 제작법|유형:|#minecraft:|\(minecraft:|내장 자료|문서|자료(?:에|를|의|에서)|knowledge")


def load_bank() -> dict[str, dict]:
    return {question["id"]: question for question in json.loads(BANK.read_text(encoding="utf-8"))["questions"]}


def load_ledger() -> dict:
    return json.loads(LEDGER.read_text(encoding="utf-8")) if LEDGER.exists() else {"rounds": []}


def save_ledger(ledger: dict) -> None:
    LEDGER.write_text(json.dumps(ledger, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def new_round(count: int, seed: int) -> dict:
    bank, ledger = load_bank(), load_ledger()
    used = {question for round_ in ledger["rounds"] for question in round_["questions"]}
    by_topic = defaultdict(list)
    for question_id, question in bank.items():
        if question_id not in used:
            by_topic[question["topic"]].append(question_id)
    if sum(map(len, by_topic.values())) < count:
        raise SystemExit(f"Only {sum(map(len, by_topic.values()))} unused questions remain; add questions to {BANK.name} before answers are seen.")
    rng = random.Random(seed)
    for ids in by_topic.values():
        rng.shuffle(ids)
    picked, topics = [], sorted(by_topic)
    while len(picked) < count:  # round-robin over topics keeps every round mixed
        for topic in topics:
            if by_topic[topic] and len(picked) < count:
                picked.append(by_topic[topic].pop())
    today = datetime.date.today().isoformat()
    round_ = {"id": f"r{len(ledger['rounds']) + 1}-{today}", "frozen_on": today, "seed": seed,
              "questions": sorted(picked), "status": "frozen", "notes": []}
    ledger["rounds"].append(round_)
    save_ledger(ledger)
    return round_


def find_round(ledger: dict, round_id: str) -> dict:
    for round_ in ledger["rounds"]:
        if round_["id"] == round_id:
            return round_
    raise SystemExit("unknown round " + round_id)


def build_request(mode: str, question: str, state: str) -> dict:
    request = {"schemaVersion": 3, "mode": mode, "question": question, "player": live.STATES[state], "structure": None}
    if mode == "engineering":
        # In game the player looks at some block (here the ground) when asking a concept question.
        request["structure"] = {"target": live.block("TARGET", "minecraft:grass_block", (10, 63, -21), {"snowy": "false"}), "structureBlocks": []}
    return request


def run_round(round_id: str, out: Path, answer_format: str, temperature: float, repeat: int, standard_only: bool, rewrite: str = "off") -> None:
    ledger, bank = load_ledger(), load_bank()
    round_ = find_round(ledger, round_id)
    if round_["status"] == "consumed":
        print(f"warning: {round_id} is consumed; its answers were already used for changes, so this is not a never-seen measurement.", flush=True)
    env = dict(os.environ, MINEASSIST_LLM_PROVIDER="disabled" if answer_format == "none" else "ollama", MINEASSIST_QUERY_REWRITE=rewrite, MINEASSIST_LLM_MODEL=live.MODEL, MINEASSIST_LLM_URL="http://127.0.0.1:11434",
               MINEASSIST_LLM_TIMEOUT="60", MINEASSIST_EMBEDDING_MODEL="", MINEASSIST_ANSWER_FORMAT="cited" if answer_format == "none" else answer_format,
               MINEASSIST_LLM_TEMPERATURE=str(temperature))
    server = subprocess.Popen([sys.executable, "-X", "utf8", "-m", "mineassist_backend", "--port", str(live.PORT)],
                              cwd=ROOT / "backend", env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    results = []
    try:
        print(server.stdout.readline().strip(), flush=True)
        for question_id in round_["questions"]:
            question = bank[question_id]
            variants = question["variants"][:1] if standard_only else question["variants"]
            for variant, text in enumerate(variants):
                for sample in range(repeat):
                    row = live.run_case(f"{question_id}/v{variant}/s{sample}", question["topic"], text,
                                        lambda mode, text=text, state=question["state"]: build_request(mode, text, state))
                    results.append({"questionId": question_id, "variant": variant, "sample": sample, "state": question["state"], **row})
                    print(row["case"], row["outcome"], row["seconds"], flush=True)
    finally:
        server.terminate()
        server.wait(timeout=10)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"round": round_id, "model": live.MODEL, "answerFormat": answer_format, "queryRewrite": rewrite, "temperature": temperature,
                               "repeat": repeat, "variants": 1 if standard_only else 2, "results": results}, ensure_ascii=False, indent=1), encoding="utf-8")
    round_["status"] = "measured" if round_["status"] == "frozen" else round_["status"]
    save_ledger(ledger)


def _bigrams(text: str) -> set[str]:
    text = re.sub(r"\s+", "", text)
    return {text[index:index + 2] for index in range(len(text) - 1)}


def _explanation(answer: str | None) -> str:
    return (answer or "").split("AI 설명:", 1)[-1]


def report(paths: list[Path]) -> None:
    for path in paths:
        data = json.loads(path.read_text(encoding="utf-8"))
        rows = data["results"]
        outcomes = Counter(row["outcome"] for row in rows)
        removed = Counter(check.split(":")[0] + ":" + check.split(":")[1] if check.count(":") >= 1 else check
                          for row in rows for item in ((row.get("answerChecks") or {}).get("removedSentences") or [])
                          for check in item["checks"])
        kept = sum(len((row.get("answerChecks") or {}).get("citations") or []) for row in rows)
        dropped = sum(len((row.get("answerChecks") or {}).get("removedSentences") or []) for row in rows)
        seconds = sorted(row["seconds"] for row in rows)
        print(f"== {path.name}: round {data['round']}, format {data['answerFormat']}, rewrite {data.get('queryRewrite', 'off')}, temperature {data['temperature']}, "
              f"{data['variants']} phrasing(s) x {data['repeat']} sample(s), {len(rows)} answers")
        print("  outcomes:", dict(outcomes))
        plain = [row for row in rows if plain_sentences(row.get("answer") or "")]
        robotic = [row for row in rows if ROBOTIC.search(row.get("answer") or "")]
        formal = [row for row in rows if re.search(r"니다(?:[.!]|\s*$)", row.get("answer") or "", re.MULTILINE)]
        print(f"  voice: answers with a plain 한다체 sentence {len(plain)}/{len(rows)}, with 합니다체 {len(formal)}/{len(rows)}, with robotic wording {len(robotic)}/{len(rows)}")
        print(f"  seconds: mean {sum(seconds) / len(seconds):.1f}, p95 {seconds[int(len(seconds) * 0.95) - 1]:.1f}, max {seconds[-1]:.1f}")
        if kept or dropped:
            print(f"  cited sentences kept {kept}, removed {dropped} ({dropped / max(1, kept + dropped):.0%}); removed by", dict(removed))
        groups = defaultdict(list)
        for row in rows:
            groups[row["questionId"]].append(row)
        unstable = []
        similarities = []
        for question_id, group in sorted(groups.items()):
            if len(group) < 2:
                continue
            outcomes_seen = {row["outcome"] for row in group}
            sources_seen = {tuple(sorted(row.get("sources") or [])) for row in group}
            pairs = [(left, right) for index, left in enumerate(group) for right in group[index + 1:]]
            scores = []
            for left, right in pairs:
                a, b = _bigrams(_explanation(left.get("answer"))), _bigrams(_explanation(right.get("answer")))
                scores.append(len(a & b) / len(a | b) if a | b else 1.0)
            similarity = sum(scores) / len(scores)
            similarities.append(similarity)
            if len(outcomes_seen) > 1 or len(sources_seen) > 1 or similarity < 0.35:
                unstable.append((question_id, sorted(outcomes_seen), len(sources_seen), similarity))
        if similarities:
            print(f"  same question, different phrasing/sample: mean answer overlap {sum(similarities) / len(similarities):.2f}; "
                  f"{len(unstable)}/{len(similarities)} questions changed outcome, evidence or wording a lot")
            for question_id, outcomes_seen, source_sets, similarity in unstable:
                print(f"    review {question_id}: outcomes {outcomes_seen}, evidence sets {source_sets}, overlap {similarity:.2f}")


def consume(round_id: str, why: str) -> None:
    ledger = load_ledger()
    round_ = find_round(ledger, round_id)
    round_["status"] = "consumed"
    round_["notes"].append(f"{datetime.date.today().isoformat()} consumed: {why}")
    save_ledger(ledger)


def main(argv: list[str]) -> None:
    if not argv:
        raise SystemExit(__doc__)
    command, args = argv[0], argv[1:]
    if command == "new":
        round_ = new_round(int(args[0]), int(args[1]) if len(args) > 1 else 0)
        print(round_["id"], len(round_["questions"]), "questions frozen")
    elif command == "run":
        options = {"--format": "pick", "--rewrite": "off", "--temperature": "0", "--repeat": "1"}
        standard_only = "--standard-only" in args
        args = [arg for arg in args if arg != "--standard-only"]
        positional, index = [], 0
        while index < len(args):
            if args[index] in options:
                options[args[index]] = args[index + 1]
                index += 2
            else:
                positional.append(args[index])
                index += 1
        run_round(positional[0], Path(positional[1]), options["--format"], float(options["--temperature"]), int(options["--repeat"]), standard_only, options["--rewrite"])
    elif command == "report":
        report([Path(path) for path in args])
    elif command == "consume":
        consume(args[0], " ".join(args[1:]))
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
