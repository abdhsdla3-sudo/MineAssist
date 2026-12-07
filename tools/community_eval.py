"""Ask MineAssist real community questions (sources/community-questions-*.json) and record what it answers.

The questions are copied from community posts, not written by an AI, so the answers show how MineAssist
handles real beginner wording. Each run starts its own Backend on a spare port (the game's Backend on 8765
can stay up), records every answer in play-log format under play-log/<run-name>/ so `play-log.cmd --dir`
can review it, and writes a JSON + Excel CSV with the source URL next to each answer.

Usage (from the project root):
  py -3 -X utf8 tools/community_eval.py sources/community-questions-hanmapo-2026-12-05.json [--model qwen3:8b-q4_K_M]
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import live_answer_eval as live  # noqa: E402  (player builder, HTTP helpers, case runner; port 8799)


def build_player(state: dict) -> dict:
    items = []
    for spec in state.get("items", []):
        items.append(live.pick(spec[1]) if spec[0] == "pick" else live.stack(*spec))
    return live.player(state.get("dimension", "minecraft:overworld"), state.get("health", 20.0), state.get("hunger", 20),
                       items, y=float(state.get("y", 64)))


def build_request(mode: str, question: str, player: dict) -> dict:
    request = {"schemaVersion": 3, "mode": mode, "question": question, "player": player, "structure": None}
    if mode == "engineering":
        # Same as tools/eval_rounds.py: the player looks at the ground; the circuit in the post's photo is not scanned.
        request["structure"] = {"target": live.block("TARGET", "minecraft:grass_block", (10, 63, -21), {"snowy": "false"}), "structureBlocks": []}
    return request


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("questions", type=Path)
    parser.add_argument("--model", default="qwen3:8b-q4_K_M")
    args = parser.parse_args()
    bank = json.loads(args.questions.read_text(encoding="utf-8"))
    model_tag = args.model.split(":")[1].split("-")[0] if ":" in args.model else args.model
    run_name = f"{args.questions.stem.replace('community-questions-', 'community-')}-{model_tag}"
    log_dir = ROOT / "play-log" / run_name
    out_dir = ROOT / "build" / "community-eval"
    env = dict(os.environ, MINEASSIST_LLM_PROVIDER="ollama", MINEASSIST_LLM_MODEL=args.model, MINEASSIST_LLM_URL="http://127.0.0.1:11434",
               MINEASSIST_LLM_TIMEOUT="60", MINEASSIST_EMBEDDING_MODEL="", MINEASSIST_PLAY_LOG_DIR=str(log_dir))
    server = subprocess.Popen([sys.executable, "-X", "utf8", "-m", "mineassist_backend", "--port", str(live.PORT)],
                              cwd=ROOT / "backend", env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    results = []
    try:
        print(server.stdout.readline().strip(), flush=True)
        health = json.loads(urllib.request.urlopen(live.BASE + "/health", timeout=10).read())
        print("LLM:", health.get("llm"), flush=True)
        for question in bank["questions"]:
            player = build_player(question["state"])
            try:
                row = live.run_case(question["id"], question["topic"], question["question"],
                                    lambda mode, q=question, p=player: build_request(mode, q["question"], p))
            except urllib.error.HTTPError as error:
                # A real post can be longer than MineAssist accepts (500 characters); record that instead of stopping.
                row = {"question": question["question"], "mode": "-", "outcome": f"rejected({error.code})", "seconds": 0, "answer": "", "sources": []}
            results.append({"id": question["id"], "url": question["url"], "posted": question["posted"], "topic": question["topic"],
                            "stateNote": question.get("stateNote", ""), "postVersion": question.get("postVersion", ""), **row})
            print(question["id"], row["mode"], row["outcome"], row["seconds"], flush=True)
    finally:
        server.terminate()
        server.wait(timeout=10)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{run_name}.json").write_text(json.dumps({"questions": str(args.questions.relative_to(ROOT)) if args.questions.is_absolute() else str(args.questions),
                                                          "model": args.model, "results": results}, ensure_ascii=False, indent=1), encoding="utf-8")
    with open(out_dir / f"{run_name}.csv", "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(("id", "분류", "질문", "출처", "게시일", "게시 버전", "질문 경로", "생성 상태", "응답 시간(초)", "답변", "검색 근거", "상태 가정",
                         "답변 평가", "메모"))
        for row in results:
            writer.writerow((row["id"], row["topic"], row["question"], row["url"], row["posted"], row["postVersion"], row["mode"], row["outcome"],
                             row["seconds"], row.get("answer", ""), " ".join(row.get("sources", [])), row["stateNote"], "", ""))
    print(f"\n{len(results)}개 결과: {out_dir / (run_name + '.csv')}\n플레이 기록 형식: {log_dir}")


if __name__ == "__main__":
    main()
