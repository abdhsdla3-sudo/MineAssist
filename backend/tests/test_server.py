from __future__ import annotations

import json
import threading
import unittest
from http import HTTPStatus
from http.client import HTTPConnection

from mineassist_backend.server import create_server
from mineassist_backend.llm import LLMConfig
from tests.fixtures import automatic_smelter_request, engineering_request


class ServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = create_server(port=0, llm_config=LLMConfig())
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.port = cls.server.server_port

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def request(self, method: str, path: str, body: bytes | None = None) -> tuple[int, dict]:
        connection = HTTPConnection("127.0.0.1", self.port, timeout=2)
        headers = {"Content-Type": "application/json; charset=utf-8"} if body is not None else {}
        connection.request(method, path, body=body, headers=headers)
        response = connection.getresponse()
        payload = json.loads(response.read().decode("utf-8"))
        connection.close()
        return response.status, payload

    def test_health(self) -> None:
        status, payload = self.request("GET", "/health")
        self.assertEqual(HTTPStatus.OK, status)
        self.assertEqual("ok", payload["status"])
        self.assertEqual("mineassist-backend", payload["service"])
        self.assertEqual(1, payload["apiVersion"])
        self.assertEqual("disabled", payload["llm"]["provider"])
        self.assertFalse(payload["llm"]["configured"])

    def test_echo_preserves_utf8_json(self) -> None:
        request = {"mode": "engineering", "question": "호퍼가 왜 멈췄어?"}
        status, payload = self.request(
            "POST",
            "/echo",
            json.dumps(request, ensure_ascii=False).encode("utf-8"),
        )
        self.assertEqual(HTTPStatus.OK, status)
        self.assertEqual(request, payload["request"])

    def test_invalid_json(self) -> None:
        status, payload = self.request("POST", "/echo", b"{")
        self.assertEqual(HTTPStatus.BAD_REQUEST, status)
        self.assertEqual("invalid_json", payload["code"])

    def test_parse_endpoint(self) -> None:
        request = engineering_request()
        status, payload = self.request(
            "POST",
            "/parse",
            json.dumps(request, ensure_ascii=False).encode("utf-8"),
        )
        self.assertEqual(HTTPStatus.OK, status)
        self.assertEqual("minecraft:hopper", payload["parsed"]["structure"]["targetBlockId"])
        self.assertEqual({"HOPPER": 1}, payload["parsed"]["structure"]["roleCounts"])

    def test_parse_endpoint_reports_validation_error(self) -> None:
        status, payload = self.request("POST", "/parse", b"{}")
        self.assertEqual(HTTPStatus.UNPROCESSABLE_ENTITY, status)
        self.assertEqual("invalid_request", payload["code"])

    def test_graph_endpoint(self) -> None:
        status, payload = self.request(
            "POST",
            "/graph",
            json.dumps(automatic_smelter_request(), ensure_ascii=False).encode("utf-8"),
        )
        self.assertEqual(HTTPStatus.OK, status)
        self.assertEqual(5, len(payload["graph"]["nodes"]))
        self.assertEqual(4, len(payload["graph"]["edges"]))

    def test_analyze_endpoint(self) -> None:
        request = automatic_smelter_request()
        request["structure"]["structureBlocks"][1]["state"]["properties"]["enabled"] = "false"
        status, payload = self.request(
            "POST",
            "/analyze",
            json.dumps(request, ensure_ascii=False).encode("utf-8"),
        )
        self.assertEqual(HTTPStatus.OK, status)
        self.assertEqual(1, payload["analysis"]["issueCount"])
        self.assertEqual("HOPPER_LOCKED", payload["analysis"]["findings"][0]["code"])

    def test_unknown_endpoint(self) -> None:
        status, payload = self.request("GET", "/missing")
        self.assertEqual(HTTPStatus.NOT_FOUND, status)
        self.assertEqual("not_found", payload["code"])

    def test_retrieve_basic_endpoint(self) -> None:
        request = engineering_request()
        request.update(mode="basic", question="횃불을 어떻게 만들어?", structure=None)
        status, payload = self.request("POST", "/retrieve", json.dumps(request, ensure_ascii=False).encode("utf-8"))
        self.assertEqual(HTTPStatus.OK, status)
        self.assertEqual("lexical", payload["retrieval"]["method"])
        self.assertEqual("basic_torch", payload["retrieval"]["documents"][0]["id"])

    def test_retrieve_engineering_uses_actual_findings(self) -> None:
        request = engineering_request()
        request["question"] = "이거 왜 안 돼?"
        request["structure"]["structureBlocks"][0]["state"]["properties"]["enabled"] = "false"
        status, payload = self.request("POST", "/retrieve", json.dumps(request, ensure_ascii=False).encode("utf-8"))
        self.assertEqual(HTTPStatus.OK, status)
        self.assertEqual("engineering_hopper_lock", payload["retrieval"]["documents"][0]["id"])

    def test_assist_endpoint_returns_structured_fallback(self) -> None:
        status, payload = self.request("POST", "/assist", json.dumps(engineering_request()).encode("utf-8"))
        self.assertEqual(HTTPStatus.OK, status)
        self.assertEqual(1, payload["response"]["responseVersion"])
        self.assertEqual("engineering", payload["response"]["mode"])
        self.assertEqual("disabled", payload["response"]["llmStatus"])

    def test_assist_rejects_busy_without_blocking(self) -> None:
        self.server.assistant_slots.acquire()
        self.server.assistant_slots.acquire()
        try:
            status, payload = self.request("POST", "/assist", json.dumps(engineering_request()).encode("utf-8"))
            self.assertEqual(HTTPStatus.TOO_MANY_REQUESTS, status)
            self.assertEqual("assistant_busy", payload["code"])
        finally:
            self.server.assistant_slots.release()
            self.server.assistant_slots.release()

    def test_route_does_not_require_or_receive_world_context(self) -> None:
        status, payload = self.request("POST", "/route", json.dumps({"question": "이 공장 왜 안 돌아가?"}, ensure_ascii=False).encode("utf-8"))
        self.assertEqual(HTTPStatus.OK, status)
        self.assertEqual("engineering", payload["mode"])
        self.assertEqual("player_structure", payload["sensorProfile"])


if __name__ == "__main__":
    unittest.main()
