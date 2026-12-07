from __future__ import annotations

import csv
import io
import json
import tempfile
import threading
import unittest
from contextlib import redirect_stdout
from http.client import HTTPConnection
from pathlib import Path

from mineassist_backend import play_log
from mineassist_backend.llm import LLMConfig
from mineassist_backend.play_log import PlayLog
from mineassist_backend.server import create_server
from tests.fixtures import engineering_request, item, player_context, redstone_request


class PlayLogServerTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.directory = Path(self.temp.name) / "play-log"
        self.server = create_server(port=0, llm_config=LLMConfig(),
                                    play_log=PlayLog(self.directory, {"provider": "disabled", "model": ""}))
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.temp.cleanup()

    def post(self, path: str, body: dict) -> dict:
        connection = HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        connection.request("POST", path, body=json.dumps(body).encode("utf-8"), headers={"Content-Type": "application/json"})
        response = connection.getresponse()
        payload = json.loads(response.read().decode("utf-8"))
        connection.close()
        return payload

    def test_assist_records_question_state_and_answer(self) -> None:
        request = engineering_request()
        payload = self.post("/assist", request)
        entries = play_log.load_entries(self.directory)
        self.assertEqual(1, len(entries))
        entry = entries[0]
        self.assertEqual("/assist", entry["endpoint"])
        self.assertEqual(request["question"], entry["question"])
        self.assertEqual(request, entry["request"])
        self.assertEqual(payload["response"]["answer"], play_log.answer_text(entry))
        self.assertEqual(payload["response"]["llmStatus"], play_log.llm_status(entry))
        self.assertGreaterEqual(entry["elapsedSeconds"], 0)

    def test_non_assistant_endpoints_and_invalid_requests_are_not_recorded(self) -> None:
        self.post("/analyze", engineering_request())
        self.post("/route", {"question": "지금 동굴 들어가도 돼?"})
        self.post("/assist", {"question": "broken"})
        self.assertEqual([], play_log.load_entries(self.directory))

    def test_logic_intent_is_recorded(self) -> None:
        self.post("/logic/intent", {"question": "레버 둘 중 하나만 켜도 램프가 켜지게 하고 싶어"})
        entry = play_log.load_entries(self.directory)[0]
        self.assertEqual("/logic/intent", entry["endpoint"])
        self.assertIn("UNKNOWN", play_log.answer_text(entry))
        self.assertEqual("레드스톤 입문", play_log._default_category(entry))

    def test_recording_is_off_without_play_log(self) -> None:
        self.assertIsNone(PlayLog.from_environment(environment={}))
        self.assertIsNotNone(PlayLog.from_environment(environment={"MINEASSIST_PLAY_LOG_DIR": str(self.directory)}))


class PlayLogReviewTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.directory = Path(self.temp.name)
        self.log = PlayLog(self.directory, {"model": "qwen3:4b"})

    def tearDown(self) -> None:
        self.temp.cleanup()

    def run_cli(self, *args: str) -> str:
        output = io.StringIO()
        with redirect_stdout(output):
            play_log.main(["--dir", str(self.directory), *args])
        return output.getvalue()

    def test_game_state_summarizes_hands_inventory_and_redstone(self) -> None:
        request = redstone_request()
        player = player_context()
        player["mainHand"] = item("minecraft:stone_pickaxe")
        player["inventory"] = [{"slot": 0, "section": "main", "item": item("minecraft:torch", 5)},
                               {"slot": 1, "section": "main", "item": item("minecraft:torch", 3)}]
        request["player"] = player
        entry_id = self.log.record("/assist", request, {"status": "ok", "response": {"answer": "a", "llmStatus": "disabled"}}, 0.1)
        state = play_log.game_state(play_log.load_entries(self.directory)[0])
        self.assertEqual("minecraft:stone_pickaxe", state["mainHand"])
        self.assertEqual({"minecraft:torch": 8}, state["inventory"])
        self.assertEqual("OR", state["redstoneGoal"])
        self.assertIsNotNone(entry_id)

    def test_review_then_export_joins_latest_review(self) -> None:
        entry_id = self.log.record("/assist", {"question": "나무 얻었는데 이제 뭐 만들어?"},
                                   {"status": "ok", "response": {"answer": "작업대를 만들어요.", "llmStatus": "generated"}}, 1.25)
        self.assertIn("나무 얻었는데", self.run_cli("list"))
        self.run_cli("review", entry_id, "--category", "서바이벌 입문", "--action", "작업대 제작", "--result", "부분 해결",
                     "--grade", "부분정답", "--note", "", "--screenshot", "", "--use", "eval")
        self.run_cli("review", entry_id, "--category", "서바이벌 입문", "--action", "작업대 제작", "--result", "해결",
                     "--grade", "정답", "--note", "곡괭이도 안내", "--screenshot", "2026-11-30_20.01.02.png", "--use", "eval")
        self.assertNotIn("나무 얻었는데", self.run_cli("list"))
        out = self.directory / "out.csv"
        self.run_cli("export", str(out))
        with open(out, encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(1, len(rows))
        self.assertEqual("해결", rows[0]["결과"])
        self.assertEqual("정답", rows[0]["답변 평가"])
        self.assertEqual("qwen3:4b", rows[0]["모델"])
        self.assertEqual("작업대를 만들어요.", rows[0]["답변"])

    def test_review_rejects_unknown_choice(self) -> None:
        entry_id = self.log.record("/assist", {"question": "q"}, None, 0.0, "internal_error")
        with self.assertRaises(SystemExit):
            self.run_cli("review", entry_id, "--category", "기타", "--action", "", "--result", "몰라", "--grade", "오답")

    def test_broken_line_is_skipped(self) -> None:
        self.log.record("/assist", {"question": "q"}, None, 0.0, "internal_error")
        day_file = next(self.directory.glob("*.jsonl"))
        with open(day_file, "a", encoding="utf-8") as handle:
            handle.write('{"id": "half')
        self.assertEqual(1, len(play_log.load_entries(self.directory)))

    def test_record_never_raises_when_directory_is_unwritable(self) -> None:
        blocker = self.directory / "file"
        blocker.write_text("x", encoding="utf-8")
        self.assertIsNone(PlayLog(blocker / "sub").record("/assist", {"question": "q"}, None, 0.0))


if __name__ == "__main__":
    unittest.main()
