from __future__ import annotations

import json
import threading
import unittest
from http.client import HTTPConnection
from unittest.mock import patch

from mineassist_backend.llm import LLMConfig
from mineassist_backend.server import create_server


class HttpBoundaryTest(unittest.TestCase):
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

    def request(self, method="POST", path="/echo", headers=None):
        connection = HTTPConnection("127.0.0.1", self.port, timeout=2)
        connection.request(method, path, b"{}" if method == "POST" else None,
                           {"Content-Type": "application/json"} if headers is None else headers)
        return self.response(connection)

    def raw_request(self, headers):
        connection = HTTPConnection("127.0.0.1", self.port, timeout=2)
        connection.putrequest("POST", "/echo", skip_host=True)
        for name, value in headers:
            connection.putheader(name, value)
        connection.endheaders(b"{}")
        return self.response(connection)

    def response(self, connection):
        response = connection.getresponse()
        payload = json.loads(response.read())
        self.assertIsNone(response.getheader("Access-Control-Allow-Origin"))
        connection.close()
        return response.status, payload

    def test_native_json_and_direct_health_remain_available(self) -> None:
        self.assertEqual(200, self.request()[0])
        for host in (f"127.0.0.1:{self.port}", f"LOCALHOST:{self.port}"):
            self.assertEqual(200, self.request("GET", "/health", {"Host": host, "Sec-Fetch-Site": "none"})[0])

    def test_browser_origins_are_rejected_before_health_or_routing(self) -> None:
        for origin in ("https://example.invalid", f"http://localhost:{self.port}", "null", ""):
            with self.subTest(origin=origin), patch.object(self.server.llm_provider, "status", side_effect=AssertionError("Must not probe")):
                status, payload = self.request("GET", "/health", {"Origin": origin})
                self.assertEqual((403, "browser_request_forbidden"), (status, payload["code"]))
        with patch("mineassist_backend.server.route_question", side_effect=AssertionError("Must not route")):
            self.assertEqual(403, self.request("POST", "/route", {"Origin": "https://example.invalid", "Content-Type": "text/plain"})[0])

    def test_fetch_metadata_and_preflight_are_rejected(self) -> None:
        for site in ("cross-site", "same-site", "same-origin", "unknown"):
            with self.subTest(site=site):
                self.assertEqual(403, self.request("GET", "/health", {"Sec-Fetch-Site": site})[0])
        self.assertEqual(403, self.request("OPTIONS", "/assist", {"Origin": "https://example.invalid", "Access-Control-Request-Method": "POST"})[0])

    def test_external_wrong_port_and_ambiguous_hosts_are_rejected(self) -> None:
        for host in ("example.invalid", f"example.invalid:{self.port}", "localhost:0", f"localhost:{self.port + 1}",
                     f"user@localhost:{self.port}", f"localhost:{self.port}/path"):
            with self.subTest(host=host):
                self.assertEqual(403, self.request("GET", "/health", {"Host": host})[0])
        base = [("Content-Type", "application/json"), ("Content-Length", "2")]
        self.assertEqual(403, self.raw_request(base)[0])
        self.assertEqual(403, self.raw_request(base + [("Host", f"localhost:{self.port}")] * 2)[0])

    def test_simple_media_types_cannot_reach_json_endpoints(self) -> None:
        for media_type in (None, "text/plain", "application/x-www-form-urlencoded", "multipart/form-data"):
            with self.subTest(media_type=media_type):
                headers = {} if media_type is None else {"Content-Type": media_type}
                status, payload = self.request(headers=headers)
                self.assertEqual((415, "unsupported_media_type"), (status, payload["code"]))
        self.assertEqual(200, self.request(headers={"Content-Type": "Application/JSON; charset=UTF-8"})[0])

    def test_ambiguous_framing_and_huge_lengths_are_rejected(self) -> None:
        base = [("Host", f"localhost:{self.port}"), ("Content-Type", "application/json")]
        for headers, code in (([("Content-Length", "2")] * 2, "invalid_length"),
                              ([("Content-Length", "+2")], "invalid_length"),
                              ([("Content-Length", "-1")], "invalid_length"),
                              ([("Content-Length", "9" * 5000)], "payload_too_large"),
                              ([("Content-Length", "2"), ("Transfer-Encoding", "chunked")], "unsupported_transfer_encoding"),
                              ([], "length_required")):
            with self.subTest(code=code):
                self.assertEqual(code, self.raw_request(base + headers)[1]["code"])
        self.assertEqual(415, self.raw_request(base + [("Content-Type", "text/plain"), ("Content-Length", "2")])[0])
        self.assertEqual(200, self.request("GET", "/health")[0])

    def test_remote_bind_is_rejected_before_loading_models_or_knowledge(self) -> None:
        for host in ("0.0.0.0", "192.168.1.1", "example.invalid", ""):
            with self.subTest(host=host), patch("mineassist_backend.server.KnowledgeRetriever", side_effect=AssertionError("Must not load")):
                with self.assertRaisesRegex(ValueError, "loopback"):
                    create_server(host=host, port=0, llm_config=LLMConfig())
