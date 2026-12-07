"""Real-play evaluation log: questions asked while actually playing, with the game state and the answer.

Recording is opt-in (MINEASSIST_PLAY_LOG_DIR, set by start-play-log.cmd) because the file keeps the full
request the game sent, including inventory and scanned blocks. Each day goes to <dir>/YYYY-MM-DD.jsonl and
is only ever appended to. What the player did afterwards and whether it worked is written by hand later
with the review command into <dir>/reviews.jsonl (the newest review of an entry wins), so the automatic
record is never edited.

Usage (from the project root, or through play-log.cmd):
  py -3 -X utf8 -m mineassist_backend.play_log list [--all]
  py -3 -X utf8 -m mineassist_backend.play_log show <id>
  py -3 -X utf8 -m mineassist_backend.play_log review <id> [--category C] [--action TEXT] [--result R] [--grade G]
                                                      [--note TEXT] [--screenshot FILE] [--use eval|train|exclude]
  py -3 -X utf8 -m mineassist_backend.play_log export <out.csv>
"""
from __future__ import annotations

import argparse
import csv
import datetime
import json
import os
import secrets
import sys
import threading
from pathlib import Path
from typing import Any

ENV_DIR = "MINEASSIST_PLAY_LOG_DIR"
REVIEWS_FILE = "reviews.jsonl"
ENTRY_VERSION = 1

CATEGORIES = ("서바이벌 입문", "탐험·위험 판단", "레드스톤 입문", "기타")
RESULTS = ("해결", "부분 해결", "해결 안 됨", "시도 안 함")
GRADES = ("정답", "부분정답", "오답", "답 없음")
# The advice after the presentation: keep the first real questions for evaluation only, never for training.
USES = ("eval", "train", "exclude")


class PlayLog:
    def __init__(self, directory: Path, model: dict[str, Any] | None = None) -> None:
        self.directory = Path(directory)
        self.model = model or {}
        self._lock = threading.Lock()

    @classmethod
    def from_environment(cls, model: dict[str, Any] | None = None, environment: dict[str, str] | None = None) -> PlayLog | None:
        value = (os.environ if environment is None else environment).get(ENV_DIR, "").strip()
        return cls(Path(value), model) if value else None

    def record(self, endpoint: str, request: dict[str, Any], result: dict[str, Any] | None, elapsed_seconds: float,
               error: str | None = None) -> str | None:
        """Append one entry. Never raises: a full disk must not break answering the game."""
        now = datetime.datetime.now().astimezone()
        entry_id = now.strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(2)
        entry = {
            "entryVersion": ENTRY_VERSION,
            "id": entry_id,
            "time": now.isoformat(timespec="seconds"),
            "endpoint": endpoint,
            "question": request.get("question") if isinstance(request.get("question"), str) else None,
            "model": self.model,
            "answerFormat": os.environ.get("MINEASSIST_ANSWER_FORMAT", "pick").strip().lower(),
            "elapsedSeconds": round(elapsed_seconds, 3),
            "request": request,
            "result": result,
            **({"error": error} if error else {}),
        }
        line = json.dumps(entry, ensure_ascii=False, separators=(",", ":")) + "\n"
        try:
            with self._lock:
                self.directory.mkdir(parents=True, exist_ok=True)
                with open(self.directory / f"{now:%Y-%m-%d}.jsonl", "a", encoding="utf-8") as handle:
                    handle.write(line)
        except OSError as failure:
            print(f"플레이 기록을 저장하지 못했습니다: {failure}", file=sys.stderr, flush=True)
            return None
        return entry_id

    def status(self) -> dict[str, Any]:
        return {"enabled": True}


# ---- reading and reviewing (offline, run by the player after playing) ----

def load_entries(directory: Path) -> list[dict[str, Any]]:
    entries = []
    for path in sorted(Path(directory).glob("????-??-??.jsonl")):
        entries.extend(_read_jsonl(path))
    return entries


def load_reviews(directory: Path) -> dict[str, dict[str, Any]]:
    reviews: dict[str, dict[str, Any]] = {}
    for review in _read_jsonl(Path(directory) / REVIEWS_FILE):
        if isinstance(review.get("id"), str):
            reviews[review["id"]] = review
    return reviews


def save_review(directory: Path, review: dict[str, Any]) -> None:
    review = {**review, "reviewedAt": datetime.datetime.now().astimezone().isoformat(timespec="seconds")}
    Path(directory).mkdir(parents=True, exist_ok=True)
    with open(Path(directory) / REVIEWS_FILE, "a", encoding="utf-8") as handle:
        handle.write(json.dumps(review, ensure_ascii=False, separators=(",", ":")) + "\n")


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    rows = []
    with open(path, encoding="utf-8") as handle:
        for number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                value = json.loads(line)
            except ValueError:
                # A crash mid-write leaves at most one broken last line; keep the rest readable.
                print(f"{path.name} {number}번째 줄을 읽지 못해 건너뜁니다.", file=sys.stderr)
                continue
            if isinstance(value, dict):
                rows.append(value)
    return rows


def answer_text(entry: dict[str, Any]) -> str:
    result = entry.get("result") or {}
    response = result.get("response")
    if isinstance(response, dict):
        return str(response.get("answer", ""))
    if "interpretation" in result:  # /logic/intent
        return f"[{result.get('goal')}] {result.get('interpretation', '')} {result.get('clarifyingQuestion', '')}".strip()
    return entry.get("error", "")


def llm_status(entry: dict[str, Any]) -> str:
    result = entry.get("result") or {}
    response = result.get("response")
    return str((response or result).get("llmStatus", "error" if entry.get("error") else ""))


def game_state(entry: dict[str, Any]) -> dict[str, Any]:
    """The parts of the request a reviewer needs to judge the answer: where the player was and what they held."""
    request = entry.get("request") or {}
    player = request.get("player") if isinstance(request.get("player"), dict) else {}
    state: dict[str, Any] = {key: player[key] for key in ("dimension", "health", "hunger") if key in player}
    for hand in ("mainHand", "offHand"):
        item = player.get(hand)
        if isinstance(item, dict) and item.get("id") not in (None, "minecraft:air") and item.get("count"):
            state[hand] = item.get("id")
    inventory: dict[str, int] = {}
    for slot in player.get("inventory") or ():
        item = slot.get("item") if isinstance(slot, dict) else None
        if isinstance(item, dict) and isinstance(item.get("id"), str) and isinstance(item.get("count"), int) and item["count"] > 0:
            inventory[item["id"]] = inventory.get(item["id"], 0) + item["count"]
    if inventory:
        state["inventory"] = inventory
    structure = request.get("structure")
    if isinstance(structure, dict):
        target = structure.get("target") or {}
        state["target"] = (target.get("state") or {}).get("blockId") if isinstance(target, dict) else None
        state["blockCount"] = len(structure.get("structureBlocks") or ())
    redstone = request.get("redstone")
    if isinstance(redstone, dict):
        state["redstoneGoal"] = redstone.get("goal")
        state["redstoneObservations"] = redstone.get("observations")
    return state


def _short(text: str, width: int) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= width else text[: width - 1] + "…"


def _default_category(entry: dict[str, Any]) -> str:
    request = entry.get("request") or {}
    if entry.get("endpoint") == "/logic/intent" or request.get("redstone") or "레드스톤" in str(entry.get("question")):
        return "레드스톤 입문"
    return ""


def command_list(directory: Path, show_all: bool) -> None:
    entries, reviews = load_entries(directory), load_reviews(directory)
    shown = entries if show_all else [entry for entry in entries if entry.get("id") not in reviews]
    if not entries:
        print(f"기록이 없습니다: {directory}")
        return
    for entry in shown:
        mark = "✔" if entry.get("id") in reviews else " "
        print(f"{mark} {entry.get('id')}  {_short(entry.get('question') or entry.get('endpoint'), 40)}")
        print(f"      → [{llm_status(entry)}] {_short(answer_text(entry), 70)}")
    print(f"\n전체 {len(entries)}개 · 검토 완료 {sum(1 for entry in entries if entry.get('id') in reviews)}개"
          + ("" if show_all else " (검토 안 된 것만 표시, 모두 보려면 --all)"))


def _find(directory: Path, entry_id: str) -> dict[str, Any]:
    matches = [entry for entry in load_entries(directory) if str(entry.get("id", "")).startswith(entry_id)]
    if len(matches) != 1:
        raise SystemExit(f"'{entry_id}'에 해당하는 기록이 {len(matches)}개입니다. id를 더 길게 입력하세요.")
    return matches[0]


def command_show(directory: Path, entry_id: str) -> None:
    entry = _find(directory, entry_id)
    review = load_reviews(directory).get(entry["id"])
    print(f"id: {entry['id']}\n시간: {entry.get('time')}\n질문: {entry.get('question')}")
    print(f"모델: {entry.get('model', {}).get('model') or '없음'} · 답변 형식: {entry.get('answerFormat')} · "
          f"생성 상태: {llm_status(entry)} · {entry.get('elapsedSeconds')}초")
    print("게임 상태: " + json.dumps(game_state(entry), ensure_ascii=False))
    print("답변:\n" + answer_text(entry))
    if review:
        print("검토: " + json.dumps({key: value for key, value in review.items() if key != "id"}, ensure_ascii=False))


def _ask(label: str, choices: tuple[str, ...] | None, default: str = "") -> str:
    if choices:
        print(f"{label}: " + "  ".join(f"{index}) {choice}" for index, choice in enumerate(choices, 1)))
    while True:
        value = input(f"{label}{f' [{default}]' if default else ''} > ").strip() or default
        if not choices:
            return value
        if value.isdecimal() and 1 <= int(value) <= len(choices):
            return choices[int(value) - 1]
        if value in choices:
            return value
        print("번호나 보기 중 하나를 입력하세요.")


def command_review(directory: Path, entry_id: str, args: argparse.Namespace) -> None:
    entry = _find(directory, entry_id)
    previous = load_reviews(directory).get(entry["id"], {})
    interactive = sys.stdin.isatty() and any(value is None for value in (args.category, args.action, args.result, args.grade))
    if interactive:
        command_show(directory, entry["id"])
        print()
    def pick(value: str | None, label: str, choices: tuple[str, ...] | None, key: str, default: str = "") -> str:
        if value is not None:
            if choices and value not in choices:
                raise SystemExit(f"{label}은(는) 다음 중 하나여야 합니다: {', '.join(choices)}")
            return value
        fallback = previous.get(key, default)
        return _ask(label, choices, fallback) if interactive else fallback
    review = {
        "id": entry["id"],
        "category": pick(args.category, "분류", CATEGORIES, "category", _default_category(entry)),
        "action": pick(args.action, "답변을 보고 실제로 한 행동", None, "action"),
        "result": pick(args.result, "실행 후 결과", RESULTS, "result"),
        "grade": pick(args.grade, "답변 평가(위키·게임으로 확인한 기준)", GRADES, "grade"),
        "note": pick(args.note, "메모(틀린 부분, 없는 부품 언급 등)", None, "note"),
        "screenshot": pick(args.screenshot, "스크린샷 파일 이름", None, "screenshot"),
        "use": pick(args.use, "용도", USES, "use", "eval"),
    }
    save_review(directory, review)
    print(f"{entry['id']} 검토를 저장했습니다.")


EXPORT_COLUMNS = ("id", "시간", "분류", "질문", "모델", "답변 형식", "생성 상태", "응답 시간(초)", "게임 상태", "답변",
                  "실제로 한 행동", "결과", "답변 평가", "메모", "스크린샷", "용도")


def command_export(directory: Path, out: Path) -> None:
    reviews = load_reviews(directory)
    entries = load_entries(directory)
    out.parent.mkdir(parents=True, exist_ok=True)
    # utf-8-sig so Excel opens Korean text correctly.
    with open(out, "w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(EXPORT_COLUMNS)
        for entry in entries:
            review = reviews.get(entry.get("id"), {})
            writer.writerow((entry.get("id"), entry.get("time"), review.get("category") or _default_category(entry),
                             entry.get("question"), (entry.get("model") or {}).get("model", ""), entry.get("answerFormat"),
                             llm_status(entry), entry.get("elapsedSeconds"), json.dumps(game_state(entry), ensure_ascii=False),
                             answer_text(entry), review.get("action", ""), review.get("result", ""), review.get("grade", ""),
                             review.get("note", ""), review.get("screenshot", ""), review.get("use", "")))
    print(f"{len(entries)}개 기록(검토 {sum(1 for entry in entries if entry.get('id') in reviews)}개)을 {out}에 저장했습니다.")


def default_directory() -> Path:
    value = os.environ.get(ENV_DIR, "").strip()
    return Path(value) if value else Path(__file__).resolve().parents[2] / "play-log"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="play-log", description="MineAssist 실제 플레이 기록 보기·검토·내보내기")
    parser.add_argument("--dir", type=Path, default=None, help="기록 폴더 (기본: MineAssist/play-log)")
    commands = parser.add_subparsers(dest="command", required=True)
    listing = commands.add_parser("list", help="검토 안 된 기록 보기")
    listing.add_argument("--all", action="store_true")
    commands.add_parser("show", help="기록 하나 자세히 보기").add_argument("id")
    review = commands.add_parser("review", help="실제로 한 행동과 결과 입력")
    review.add_argument("id")
    review.add_argument("--category")
    review.add_argument("--action")
    review.add_argument("--result")
    review.add_argument("--grade")
    review.add_argument("--note")
    review.add_argument("--screenshot")
    review.add_argument("--use")
    commands.add_parser("export", help="CSV로 내보내기").add_argument("out", type=Path)
    args = parser.parse_args(argv)
    directory = args.dir or default_directory()
    if args.command == "list":
        command_list(directory, args.all)
    elif args.command == "show":
        command_show(directory, args.id)
    elif args.command == "review":
        command_review(directory, args.id, args)
    else:
        command_export(directory, args.out)


if __name__ == "__main__":
    main()
