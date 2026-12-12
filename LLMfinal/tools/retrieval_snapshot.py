"""Snapshot which knowledge documents MineAssist retrieves for every question the project already has.

Runs the real answer path (route → parse → generate_response with the model off) in process, so it is fast
and needs no Ollama, and records the source ids each question gets. Run it before and after a retrieval
change and diff the two files: every question whose sources changed must be looked at, not only the ones
the change was meant to fix.

Usage (from the project root):
  py -3 -X utf8 tools/retrieval_snapshot.py <out.json>
  py -3 -X utf8 tools/retrieval_snapshot.py --diff <before.json> <after.json>
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / "backend"))
import live_answer_eval as live  # noqa: E402
import community_eval  # noqa: E402
from mineassist_backend.llm import LLMConfig, create_provider  # noqa: E402
from mineassist_backend.parser import parse_request  # noqa: E402
from mineassist_backend.rag import KnowledgeRetriever, load_documents  # noqa: E402
from mineassist_backend.response import generate_response  # noqa: E402
from mineassist_backend.router import route_question  # noqa: E402


def cases() -> list[tuple[str, str, dict]]:
    """(case id, question, player) for every question set in the repository, plus real play logs."""
    out = [(f"live/{cid}", question, live.STATES[state]) for cid, _area, state, question in live.S]
    out += [(f"live/{cid}", question, live.STATES["fresh"]) for cid, _area, question, redstone, _blocks in live.R if redstone is None]
    bank = json.loads((ROOT / "sources/eval-question-bank.json").read_text(encoding="utf-8"))
    for question in bank["questions"]:
        for index, text in enumerate(question["variants"]):
            out.append((f"bank/{question['id']}/v{index}", text, live.STATES[question["state"]]))
    for path in sorted((ROOT / "sources").glob("community-questions-*.json")):
        for question in json.loads(path.read_text(encoding="utf-8"))["questions"]:
            out.append((f"community/{question['id']}", question["question"], community_eval.build_player(question["state"])))
    for path in sorted((ROOT / "play-log").glob("????-??-??.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                entry = json.loads(line)
                if entry.get("endpoint") == "/assist" and isinstance(entry.get("request"), dict) and entry["request"].get("redstone") is None:
                    out.append((f"play/{entry['id']}", entry["question"], entry["request"]["player"]))
    return out


def snapshot() -> dict[str, dict]:
    retriever = KnowledgeRetriever(load_documents())
    provider = create_provider(LLMConfig())
    result = {}
    for case_id, question, player in cases():
        if len(question) > 500:  # MineAssist rejects these before searching
            continue
        mode = route_question(question).mode
        request = parse_request(community_eval.build_request(mode, question, player))
        response = generate_response(request, retriever, provider, llm_enabled=False)
        result[case_id] = {"question": question, "mode": mode, "sources": [hit.document.document_id for hit in response.sources]}
    return result


def diff(before_path: Path, after_path: Path) -> None:
    before = json.loads(before_path.read_text(encoding="utf-8"))
    after = json.loads(after_path.read_text(encoding="utf-8"))
    changed = [case for case in after if case in before and before[case]["sources"] != after[case]["sources"]]
    for case in changed:
        print(f"## {case}  {after[case]['question']}")
        print(f"   before: {before[case]['sources']}")
        print(f"   after : {after[case]['sources']}")
    print(f"\n{len(changed)} of {len(after)} questions changed sources")


if __name__ == "__main__":
    if sys.argv[1] == "--diff":
        diff(Path(sys.argv[2]), Path(sys.argv[3]))
    else:
        Path(sys.argv[1]).write_text(json.dumps(snapshot(), ensure_ascii=False, indent=1), encoding="utf-8")
