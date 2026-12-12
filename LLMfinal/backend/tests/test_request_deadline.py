from __future__ import annotations

import json
import socket
import threading
import time
import unittest
from http.client import HTTPConnection
from unittest.mock import patch

from mineassist_backend.llm import LLMConfig
from mineassist_backend.response import generate_response
from mineassist_backend.server import create_server
from tests.fixtures import engineering_request


class RequestDeadlineTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = create_server(port=0, llm_config=LLMConfig())
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def test_slow_header_and_body_cannot_reset_request_deadline(self) -> None:
        for stage in ("headers", "body"):
            with self.subTest(stage=stage), patch("mineassist_backend.server.REQUEST_READ_TIMEOUT", 0.35):
                with socket.create_connection(("127.0.0.1", self.server.server_port), timeout=2) as client:
                    prefix = (f"POST /echo HTTP/1.1\r\nHost: localhost:{self.server.server_port}\r\n"
                              "Content-Type: application/json\r\nContent-Length: 22\r\nX-Slow: ").encode()
                    client.sendall(prefix + (b"\r\n\r\n" if stage == "body" else b""))
                    started = time.monotonic()
                    try:
                        for _ in range(20):
                            time.sleep(0.05)
                            client.sendall(b" ")
                        client.sendall((b"\r\n\r\n" + b" " * 20 if stage == "headers" else b"") + b"{}")
                        response = client.recv(4096)
                    except OSError:
                        response = b""
                    self.assertLess(time.monotonic() - started, 0.9)
                    self.assertNotIn(b"200 OK", response)

    def test_idle_connections_release_all_slots_without_client_shutdown(self) -> None:
        clients = []
        with patch("mineassist_backend.server.REQUEST_READ_TIMEOUT", 0.35):
            try:
                for _ in range(8):
                    client = socket.create_connection(("127.0.0.1", self.server.server_port), timeout=2)
                    client.sendall(b"GET /health HTTP/1.1\r\nX-Slow: ")
                    clients.append(client)
                for client in clients:
                    self.assertEqual(b"", client.recv(1))
                deadline = time.monotonic() + 1.5
                while self.server.connection_slots._value != 8 and time.monotonic() < deadline:
                    time.sleep(0.02)
                self.assertEqual(8, self.server.connection_slots._value)
            finally:
                for client in clients:
                    client.close()

    def test_complete_request_can_finish_analysis_after_read_deadline(self) -> None:
        def slow_analysis(*args, **kwargs):
            time.sleep(0.4)
            return generate_response(*args, **kwargs)

        connection = HTTPConnection("127.0.0.1", self.server.server_port, timeout=2)
        try:
            with patch("mineassist_backend.server.REQUEST_READ_TIMEOUT", 0.15), patch("mineassist_backend.server.generate_response", slow_analysis):
                connection.request("POST", "/assist", json.dumps(engineering_request()).encode(), {"Content-Type": "application/json"})
                response = connection.getresponse()
                self.assertEqual(200, response.status)
                self.assertEqual("ok", json.loads(response.read())["status"])
        finally:
            connection.close()
