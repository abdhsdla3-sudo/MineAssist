from __future__ import annotations

import json
import select
import socket
import threading
import time
import unittest
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from mineassist_backend import cancellation
from mineassist_backend.llm import LLMConfig
from mineassist_backend.server import create_server
from tests.fixtures import engineering_request


class HangingOllamaHandler(BaseHTTPRequestHandler):
    """Accepts /api/chat and never answers until the Backend drops the connection."""
    started = threading.Event()
    dropped = threading.Event()

    def do_GET(self) -> None:
        body = json.dumps({"models": [{"name": "test-model:latest"}]}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:
        self.rfile.read(int(self.headers["Content-Length"]))
        type(self).started.set()
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            readable, _, _ = select.select([self.connection], [], [], 0.1)
            if readable:
                try:
                    if not self.connection.recv(1, socket.MSG_PEEK):
                        break
                except OSError:
                    break
        type(self).dropped.set()
        self.close_connection = True

    def log_message(self, format: str, *args) -> None:
        pass


class CancellationTokenTest(unittest.TestCase):
    def test_cancel_shuts_down_registered_sockets_and_check_raises(self) -> None:
        left, right = socket.socketpair()
        try:
            token = cancellation.Cancellation()
            token.register(left)
            token.cancel()
            self.assertEqual(b"", right.recv(1))
            late_left, late_right = socket.socketpair()
            try:
                token.register(late_left)  # Registered after cancel: shut down at once.
                self.assertEqual(b"", late_right.recv(1))
            finally:
                late_left.close()
                late_right.close()
        finally:
            left.close()
            right.close()

    def test_check_without_request_context_is_a_no_op(self) -> None:
        cancellation.check()


class AbandonedAssistRequestTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.ollama = ThreadingHTTPServer(("127.0.0.1", 0), HangingOllamaHandler)
        cls.ollama.daemon_threads = True
        threading.Thread(target=cls.ollama.serve_forever, daemon=True).start()
        config = LLMConfig("ollama", "test-model", f"http://127.0.0.1:{cls.ollama.server_port}", 30)
        cls.server = create_server(port=0, llm_config=config)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.ollama.shutdown()
        cls.ollama.server_close()
        cls.thread.join(timeout=2)

    def _wait(self, condition, seconds: float) -> bool:
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            if condition():
                return True
            time.sleep(0.05)
        return condition()

    def test_closing_the_game_connection_stops_model_work_and_frees_the_slot(self) -> None:
        HangingOllamaHandler.started.clear()
        HangingOllamaHandler.dropped.clear()
        body = json.dumps(engineering_request()).encode("utf-8")
        client = socket.create_connection(("127.0.0.1", self.server.server_port), timeout=5)
        try:
            client.sendall((f"POST /assist HTTP/1.1\r\nHost: localhost:{self.server.server_port}\r\n"
                            f"Content-Type: application/json\r\nContent-Length: {len(body)}\r\n\r\n").encode("ascii") + body)
            self.assertTrue(HangingOllamaHandler.started.wait(10), "model request never started")
            self.assertEqual(1, self.server.assistant_slots._value)
        finally:
            client.close()  # What /ai cancel does on the Java side.
        started = time.monotonic()
        self.assertTrue(HangingOllamaHandler.dropped.wait(3), "Backend kept the model request open")
        self.assertTrue(self._wait(lambda: self.server.assistant_slots._value == 2, 3), "assistant slot was not released")
        self.assertLess(time.monotonic() - started, 3)

    def test_connected_client_still_waits_for_the_model(self) -> None:
        # Guard against false cancellation: a live client must not be cut off.
        HangingOllamaHandler.started.clear()
        HangingOllamaHandler.dropped.clear()
        connection = HTTPConnection("127.0.0.1", self.server.server_port, timeout=1.5)
        try:
            connection.request("POST", "/assist", body=json.dumps(engineering_request()).encode("utf-8"),
                               headers={"Content-Type": "application/json"})
            self.assertTrue(HangingOllamaHandler.started.wait(10))
            self.assertFalse(HangingOllamaHandler.dropped.wait(1.0), "live request was cancelled")
        finally:
            connection.close()
        self.assertTrue(HangingOllamaHandler.dropped.wait(3))
        self.assertTrue(self._wait(lambda: self.server.assistant_slots._value == 2, 3))


if __name__ == "__main__":
    unittest.main()
