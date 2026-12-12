from __future__ import annotations

import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from mineassist_backend.llm import LLMConfig, LLMUnavailableError, LLMTimeoutError, MAX_RESPONSE_BYTES, OllamaProvider, clean_answer, create_provider


class FakeOllamaHandler(BaseHTTPRequestHandler):
    result: object = {"model": "test-model:latest", "done": True, "message": {"role": "assistant", "content": "호퍼 신호를 확인하세요."}}
    status = 200
    received: dict = {}
    installed: object = {"models": [{"name": "test-model:latest"}]}
    loaded: object = {"models": []}
    get_paths: list[str] = []

    def do_GET(self) -> None:
        type(self).get_paths.append(self.path)
        result = type(self).installed if self.path == "/api/tags" else type(self).loaded
        body = json.dumps(result).encode("utf-8")
        self.send_response(type(self).status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:
        type(self).received = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        body = json.dumps(type(self).result, ensure_ascii=False).encode("utf-8")
        self.send_response(type(self).status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args) -> None:
        pass


class LLMTest(unittest.TestCase):
    def test_transport_timeout_is_distinct_from_missing_model(self):
        from unittest.mock import patch
        from urllib.error import URLError
        provider = OllamaProvider(LLMConfig("ollama", "test-model"))
        for error in (TimeoutError("deadline"), URLError(TimeoutError("deadline"))):
            with self.subTest(error=type(error).__name__), patch.object(provider.opener, "open", side_effect=error):
                with self.assertRaises(LLMTimeoutError):
                    provider.generate("system", "user")

    @classmethod
    def setUpClass(cls) -> None:
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), FakeOllamaHandler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def setUp(self) -> None:
        FakeOllamaHandler.status = 200
        FakeOllamaHandler.result = {"model": "test-model:latest", "done": True, "message": {"role": "assistant", "content": "호퍼 신호를 확인하세요."}}
        FakeOllamaHandler.installed = {"models": [{"name": "test-model:latest"}]}
        FakeOllamaHandler.loaded = {"models": []}
        FakeOllamaHandler.get_paths = []
        self.provider = OllamaProvider(LLMConfig("ollama", "test-model", f"http://127.0.0.1:{self.server.server_port}", 1))

    def test_default_is_disabled_without_download_or_request(self) -> None:
        config = LLMConfig.from_environment({})
        with self.assertRaises(LLMUnavailableError):
            create_provider(config).generate("system", "user")

    def test_local_chat_contract_and_utf8(self) -> None:
        self.assertEqual("호퍼 신호를 확인하세요.", self.provider.generate("근거만 사용", "왜 멈췄어?"))
        self.assertEqual("test-model", FakeOllamaHandler.received["model"])
        self.assertFalse(FakeOllamaHandler.received["stream"])
        self.assertIs(False, FakeOllamaHandler.received["truncate"])
        self.assertEqual(1024, FakeOllamaHandler.received["options"]["num_predict"])
        self.assertEqual(8192, FakeOllamaHandler.received["options"]["num_ctx"])
        self.assertEqual(0, FakeOllamaHandler.received["options"]["temperature"])
        self.assertEqual("2m", FakeOllamaHandler.received["keep_alive"])
        self.assertEqual("왜 멈췄어?", FakeOllamaHandler.received["messages"][1]["content"])

    def test_thinking_is_disabled_only_for_known_thinking_models(self) -> None:
        url = f"http://127.0.0.1:{self.server.server_port}"
        self.provider.generate("근거만 사용", "왜 멈췄어?")
        self.assertNotIn("think", FakeOllamaHandler.received)
        for model in ("qwen3:8b-q4_K_M", "qwen3.5:9b", "hf.co/unsloth/Qwen3-8B-GGUF:Q3_K_M"):
            FakeOllamaHandler.result = {**FakeOllamaHandler.result, "model": model}
            OllamaProvider(LLMConfig("ollama", model, url, 1)).generate("근거만 사용", "왜 멈췄어?")
            self.assertIs(False, FakeOllamaHandler.received["think"], model)

    def test_structured_generation_passes_schema_and_bounded_token_budget(self) -> None:
        schema = {"type": "object", "properties": {"goal": {"type": "string"}}, "required": ["goal"]}
        self.provider.generate_structured("JSON으로 답하세요", "원하는 동작", schema)
        self.assertEqual(schema, FakeOllamaHandler.received["format"])
        self.assertEqual(1024, FakeOllamaHandler.received["options"]["num_predict"])

    def test_status_distinguishes_installed_and_loaded_without_generation(self) -> None:
        self.assertEqual("model_available", self.provider.status()["availability"])
        self.assertEqual(["/api/tags", "/api/ps"], FakeOllamaHandler.get_paths)
        FakeOllamaHandler.loaded = {"models": [{"model": "test-model:latest"}]}
        self.assertEqual("model_loaded", self.provider.status()["availability"])

    def test_status_missing_model_never_loads_or_downloads(self) -> None:
        FakeOllamaHandler.installed = {"models": [{"model": "other-model"}]}
        status = self.provider.status()
        self.assertEqual("model_missing", status["availability"])
        self.assertFalse(status["loaded"])
        self.assertEqual(["/api/tags"], FakeOllamaHandler.get_paths)

    def test_status_handles_failure_and_invalid_lists(self) -> None:
        for models in (None, [], {"models": None}, {"models": [{}]}, {"models": [None]}, {"models": [{"model": ""}]}):
            with self.subTest(models=models):
                FakeOllamaHandler.installed = models
                self.assertEqual("unavailable", self.provider.status()["availability"])
        FakeOllamaHandler.status = 500
        self.assertEqual("unavailable", self.provider.status()["availability"])

    def test_running_list_failure_does_not_erase_installed_state(self) -> None:
        FakeOllamaHandler.loaded = {}
        status = self.provider.status()
        self.assertEqual("model_available", status["availability"])
        self.assertIsNone(status["loaded"])

    def test_disabled_status_does_not_probe(self) -> None:
        self.assertEqual("disabled", create_provider(LLMConfig()).status()["availability"])
        self.assertEqual([], FakeOllamaHandler.get_paths)

    def test_answer_drops_markup_minecraft_cannot_render(self) -> None:
        self.assertEqual("호퍼의 enabled 값이 false입니다.", clean_answer("호퍼의 `enabled` 값이 `false`입니다."))
        self.assertEqual('{"a": "b"}', clean_answer('{"a": "`b`"}'))
        with self.assertRaises(LLMUnavailableError):
            clean_answer("``` ```")

    def test_invalid_or_incomplete_response(self) -> None:
        for result in (None, [], {"done": False}, {"done": True, "message": {"content": ""}}, {"done": True, "message": {"content": "\x00§\t"}}, {"error": "failure"}):
            with self.subTest(result=result):
                FakeOllamaHandler.result = result
                with self.assertRaises(LLMUnavailableError):
                    self.provider.generate("s", "u")

    def test_http_failure_is_isolated(self) -> None:
        FakeOllamaHandler.status = 500
        with self.assertRaises(LLMUnavailableError):
            self.provider.generate("s", "u")

    def test_model_mismatch_wrong_role_and_truncated_answer_are_rejected(self) -> None:
        for replacement in ({"model": "other-model"}, {"model": None}, {"done_reason": "length"}, {"message": {"role": "user", "content": "text"}}):
            with self.subTest(replacement=replacement):
                FakeOllamaHandler.result = {"model": "test-model:latest", "done": True, "message": {"role": "assistant", "content": "답변"}, **replacement}
                with self.assertRaises(LLMUnavailableError):
                    self.provider.generate("s", "u")

    def test_oversized_body_is_rejected(self) -> None:
        FakeOllamaHandler.result = {"padding": "x" * MAX_RESPONSE_BYTES}
        with self.assertRaises(LLMUnavailableError):
            self.provider.generate("s", "u")

    def test_remote_and_ambiguous_urls_are_rejected(self) -> None:
        for url in ("http://example.com", "https://127.0.0.1", "http://127.0.0.1/path", "http://user@localhost", "http://localhost:0", "http://127.0.0.1:bad", "http://127.0.0.1?key=secret"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                LLMConfig("ollama", "test", url).validate()

    def test_evaluation_temperature_comes_from_the_environment(self) -> None:
        self.assertEqual(0.0, LLMConfig.from_environment({}).temperature)
        self.assertEqual(0.7, LLMConfig.from_environment({"MINEASSIST_LLM_TEMPERATURE": "0.7"}).temperature)

    def test_config_rejects_missing_model_and_invalid_timeout(self) -> None:
        for config in (LLMConfig("ollama"), LLMConfig("other"), LLMConfig(timeout_seconds=float("nan")), LLMConfig(timeout_seconds=0),
                       LLMConfig(temperature=-0.1), LLMConfig(temperature=2.0), LLMConfig(temperature=float("nan"))):
            with self.subTest(config=config), self.assertRaises(ValueError):
                create_provider(config)


if __name__ == "__main__":
    unittest.main()
