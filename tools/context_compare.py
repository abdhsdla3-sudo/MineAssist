"""Same question, three inputs: question only, question + game state, question + game state + knowledge (MineAssist).

Usage (from the project root, Ollama running qwen3:8b-q4_K_M):
    py -3 -X utf8 tools/context_compare.py docs/presentation/evidence/context-compare-2026-11-25.json

"Question only" and "question + state" call the same local model with the same guide persona but no
knowledge; they are comparison prompts for the presentation, not product paths. The third column is the
real /assist answer (default pick format).
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "tools")]

import live_answer_eval as live  # noqa: E402
from mineassist_backend.guide_voice import PERSONA  # noqa: E402
from mineassist_backend.llm import LLMConfig, create_provider  # noqa: E402
from mineassist_backend.parser import parse_request  # noqa: E402
from mineassist_backend.rag import KnowledgeRetriever, load_documents  # noqa: E402
from mineassist_backend.response import generate_response  # noqa: E402

MODEL = "qwen3:8b-q4_K_M"
CASES = [
    ("지금 동굴에 가도 될까?", ["hungry_hurt", "worn_pick", "iron_kit"]),
    ("이 다이아 캐려면 어떻게 해?", ["day1", "stone_kit", "iron_kit"]),
    ("네더에 물 양동이 가져가면 돼?", ["nether"]),
]


def state_summary(player: dict) -> dict:
    return {
        "dimension": player["dimension"], "health": player["health"], "hunger": player["hunger"], "y": player["y"],
        "mainHand": player["mainHand"]["id"],
        "inventory": {slot["item"]["id"]: slot["item"]["count"] for slot in player["inventory"]},
        "armor": {slot: item["id"] for slot, item in player["equipment"].items() if item["id"] != "minecraft:air"},
    }


def main(out: Path) -> None:
    os.environ.setdefault("MINEASSIST_ANSWER_FORMAT", "pick")
    provider = create_provider(LLMConfig("ollama", MODEL, "http://127.0.0.1:11434", 60.0, 0.0))
    retriever = KnowledgeRetriever(load_documents())
    rows = []
    for question, states in CASES:
        only = provider.generate(PERSONA, question)
        row = {"question": question, "questionOnly": only, "states": []}
        for state in states:
            player = live.STATES[state]
            with_state = provider.generate(PERSONA + " 아래 플레이어 상태를 보고 답하세요.",
                                           json.dumps({"question": question, "player": state_summary(player)}, ensure_ascii=False))
            request = parse_request({"schemaVersion": 3, "mode": "basic", "question": question, "player": player, "structure": None})
            assisted = generate_response(request, retriever, provider, llm_enabled=True)
            row["states"].append({"state": state, "summary": state_summary(player), "questionAndState": with_state,
                                  "mineAssist": assisted.answer, "llmStatus": assisted.llm_status,
                                  "sources": [source["id"] for source in assisted.to_dict().get("sources", [])]})
            print(question, state, "done", flush=True)
        rows.append(row)
    out.write_text(json.dumps({"model": MODEL, "answerFormat": os.environ["MINEASSIST_ANSWER_FORMAT"], "cases": rows},
                              ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
