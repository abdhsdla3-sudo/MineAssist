from __future__ import annotations

import json
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from mineassist_backend.embeddings import EmbeddingUnavailableError, OllamaEmbeddingProvider
from mineassist_backend.llm import LLMConfig, LLMUnavailableError, OllamaProvider


class SlowModelHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        self.respond()

    def do_POST(self) -> None:
        self.rfile.read(int(self.headers.get("Content-Length", "0")))
        self.respond()

    def respond(self) -> None:
        body = json.dumps({"model": "test:latest", "done": True, "message": {"role": "assistant", "content": "답변"},
                           "models": [{"name": "test:latest"}], "embeddings": [[1, 0]]}).encode()
        headers = f"HTTP/1.1 200 OK\r\nContent-Length: {len(body) + 20}\r\nX-Slow: ".encode()
        try:
            if self.server.stage == "invalid":
                self.connection.sendall(b"NOT HTTP\r\n\r\n")
                return
            if self.server.stage in {"chunked", "chunked_fast"}:
                self.connection.sendall(b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n")
                if self.server.stage == "chunked":
                    for _ in range(20):
                        if self.server.stopped.wait(0.12):
                            return
                        self.connection.sendall(b"1\r\n \r\n")
                self.connection.sendall(f"{len(body):x}\r\n".encode() + body + b"\r\n0\r\n\r\n")
                return
            self.connection.sendall(headers if self.server.stage == "headers" else headers + b"\r\n\r\n")
            for _ in range(20):
                if self.server.stopped.wait(0.12):
                    return
                self.connection.sendall(b" ")
            self.connection.sendall((b"\r\n\r\n" + b" " * 20 if self.server.stage == "headers" else b"") + body)
        except OSError:
            pass

    def log_message(self, format: str, *args) -> None:
        pass


class TransportDeadlineTest(unittest.TestCase):
    def setUp(self) -> None:
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), SlowModelHandler)
        self.server.stopped = threading.Event()
        self.server.stage = "body"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.config = LLMConfig("ollama", "test", f"http://127.0.0.1:{self.server.server_port}", 1)

    def tearDown(self) -> None:
        self.server.stopped.set()
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def test_generation_deadline_includes_trickling_headers_and_body(self) -> None:
        for stage in ("headers", "body", "chunked"):
            with self.subTest(stage=stage):
                self.server.stage = stage
                started = time.monotonic()
                with self.assertRaises(LLMUnavailableError):
                    OllamaProvider(self.config).generate("system", "question")
                self.assertLess(time.monotonic() - started, 1.7)

    def test_status_deadline_includes_trickling_headers_and_body(self) -> None:
        for stage in ("headers", "body", "chunked"):
            with self.subTest(stage=stage):
                self.server.stage = stage
                started = time.monotonic()
                self.assertEqual("unavailable", OllamaProvider(self.config).status()["availability"])
                self.assertLess(time.monotonic() - started, 1.45)

    def test_embedding_deadline_includes_trickling_headers_and_body(self) -> None:
        for stage in ("headers", "body", "chunked"):
            with self.subTest(stage=stage):
                self.server.stage = stage
                started = time.monotonic()
                with self.assertRaises(EmbeddingUnavailableError):
                    OllamaEmbeddingProvider(self.config).embed(("question",), timeout_seconds=0.75)
                self.assertLess(time.monotonic() - started, 1.45)

    def test_valid_chunked_response_is_not_rejected(self) -> None:
        self.server.stage = "chunked_fast"
        self.assertEqual("답변", OllamaProvider(self.config).generate("system", "question"))
        self.assertEqual("model_loaded", OllamaProvider(self.config).status()["availability"])
        self.assertEqual(((1.0, 0.0),), OllamaEmbeddingProvider(self.config).embed(("question",)))

    def test_malformed_http_response_is_provider_failure(self) -> None:
        self.server.stage = "invalid"
        with self.assertRaises(LLMUnavailableError):
            OllamaProvider(self.config).generate("system", "question")
        self.assertEqual("unavailable", OllamaProvider(self.config).status()["availability"])
        with self.assertRaises(EmbeddingUnavailableError):
            OllamaEmbeddingProvider(self.config).embed(("question",))
