from __future__ import annotations

import json
import math
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from http.client import HTTPConnection

from mineassist_backend.embeddings import EmbeddingUnavailableError, MAX_DIMENSIONS, MAX_EMBEDDING_BYTES, OllamaEmbeddingProvider, normalize_vector
from mineassist_backend.llm import LLMConfig
from mineassist_backend.rag import KnowledgeRetriever, load_documents
from mineassist_backend.server import create_server
from tests.fixtures import engineering_request


class FakeEmbeddingHandler(BaseHTTPRequestHandler):
    result: object = {"model": "test-embed:latest", "embeddings": [[1.0, 0.0]]}
    status = 200
    received: dict = {}
    path_received = ""

    def do_POST(self) -> None:
        type(self).path_received = self.path
        type(self).received = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        result = type(self).result
        body = json.dumps(result(type(self).received) if callable(result) else result).encode("utf-8")
        self.send_response(type(self).status)
        if type(self).status == 302:
            self.send_header("Location", "http://example.com")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except OSError:
            pass

    def log_message(self, format: str, *args) -> None:
        pass


class EmbeddingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), FakeEmbeddingHandler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def setUp(self) -> None:
        FakeEmbeddingHandler.result = {"model": "test-embed:latest", "embeddings": [[1.0, 0.0]]}
        FakeEmbeddingHandler.status = 200
        self.provider = OllamaEmbeddingProvider(LLMConfig("ollama", "test-embed", f"http://127.0.0.1:{self.server.server_port}"))

    def test_utf8_array_input_and_no_silent_truncation(self) -> None:
        self.assertEqual(((1.0, 0.0),), self.provider.embed(("물건이 다음 상자로 안 넘어가",)))
        self.assertEqual("/api/embed", FakeEmbeddingHandler.path_received)
        self.assertEqual(["물건이 다음 상자로 안 넘어가"], FakeEmbeddingHandler.received["input"])
        self.assertFalse(FakeEmbeddingHandler.received["truncate"])

    def test_malformed_vectors_and_model_mismatch(self) -> None:
        invalid = (None, [], {}, {"model": "other", "embeddings": [[1, 0]]})
        for result in invalid:
            with self.subTest(result=result):
                FakeEmbeddingHandler.result = result
                with self.assertRaises(EmbeddingUnavailableError):
                    self.provider.embed(("질문",))
        for vector in ([], [0, 0], [True, 1], ["x", 1], [float("nan"), 1], [float("inf"), 1], [1] * (MAX_DIMENSIONS + 1)):
            with self.subTest(vector=str(vector)[:80]):
                FakeEmbeddingHandler.result = {"model": "test-embed", "embeddings": [vector]}
                with self.assertRaises(EmbeddingUnavailableError):
                    self.provider.embed(("질문",))

    def test_batch_count_and_dimension_mismatch(self) -> None:
        for vectors in ([[1, 0]], [[1, 0], [1, 0, 0]]):
            FakeEmbeddingHandler.result = {"model": "test-embed", "embeddings": vectors}
            with self.assertRaises(EmbeddingUnavailableError):
                self.provider.embed(("첫 문서", "둘째 문서"))

    def test_http_failure_redirect_and_oversized_response(self) -> None:
        for status in (500, 302):
            FakeEmbeddingHandler.status = status
            with self.assertRaises(EmbeddingUnavailableError):
                self.provider.embed(("질문",))
        FakeEmbeddingHandler.status = 200
        FakeEmbeddingHandler.result = {"padding": "x" * MAX_EMBEDDING_BYTES}
        with self.assertRaises(EmbeddingUnavailableError):
            self.provider.embed(("질문",))

    def test_invalid_inputs_and_disabled_config(self) -> None:
        for texts in ((), ("",), ("x" * 32_001,), ("x",) * 33):
            with self.assertRaises(EmbeddingUnavailableError):
                self.provider.embed(texts)
        with self.assertRaises(ValueError):
            OllamaEmbeddingProvider(LLMConfig())

    def test_large_finite_values_normalize_without_overflow(self) -> None:
        vector = normalize_vector([1e308, 1e308])
        self.assertAlmostEqual(1.0, math.fsum(value * value for value in vector))

    def test_backend_http_pipeline_with_explicit_fake_embedding_model(self) -> None:
        FakeEmbeddingHandler.result = lambda payload: {"model": "test-embed", "embeddings": [[1, 0]] * len(payload["input"])}
        server = create_server(port=0, llm_config=LLMConfig(), embedding_config=self.provider.config)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            FakeEmbeddingHandler.result = {"model": "test-embed", "embeddings": [[1, 0]]}
            connection = HTTPConnection("127.0.0.1", server.server_port, timeout=3)
            connection.request("GET", "/health")
            result = json.loads(connection.getresponse().read())
            self.assertEqual("disabled", result["llm"]["availability"])
            self.assertTrue(result["retrieval"]["indexReady"])
            connection.close()
            request = engineering_request()
            request["question"] = "물건이 다음 보관함으로 안 넘어가"
            connection = HTTPConnection("127.0.0.1", server.server_port, timeout=3)
            connection.request("POST", "/retrieve", json.dumps(request).encode("utf-8"), {"Content-Type": "application/json"})
            result = json.loads(connection.getresponse().read())
            self.assertEqual("hybrid", result["retrieval"]["method"])
            self.assertTrue(all(document["category"] == "engineering" for document in result["retrieval"]["documents"]))
            connection.close()
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)


class FakeVectors:
    def __init__(self, fail_index: bool = False) -> None:
        self.fail_index = fail_index
        self.fail_query = False
        self.query_vector = (0, 1, 0, 0)
        self.calls: list[tuple[str, ...]] = []

    def embed(self, texts: tuple[str, ...], *, timeout_seconds: float = 2.0):
        self.calls.append(texts)
        if timeout_seconds == 10:
            if self.fail_index:
                raise EmbeddingUnavailableError("test index failure")
            return tuple((1, 0, 0, 0) if "횃불과 조명" in text else (0, 1, 0, 0) if "호퍼와 컨테이너" in text else (0, 0, 1, 0) if "생존과 탐험" in text else (0, 0, 0, 1) for text in texts)
        if self.fail_query:
            raise EmbeddingUnavailableError("test query failure")
        return (self.query_vector,)


class HybridRetrievalTest(unittest.TestCase):
    def setUp(self) -> None:
        self.provider = FakeVectors()
        self.retriever = KnowledgeRetriever(load_documents(), self.provider)

    def test_semantic_match_without_lexical_keyword(self) -> None:
        hits = self.retriever.retrieve("물건이 다음 보관함으로 안 넘어가", "engineering")
        self.assertEqual("engineering_hopper_transfer", hits[0].document.document_id)
        self.assertEqual("hybrid", hits[0].method)

    def test_wrong_category_or_version_never_leaks(self) -> None:
        self.assertEqual((), self.retriever.retrieve("물건이 다음 보관함으로 안 넘어가", "basic"))
        self.assertEqual((), self.retriever.retrieve("물건이 다음 보관함으로 안 넘어가", "engineering", edition="bedrock"))
        self.assertEqual((), self.retriever.retrieve("물건이 다음 보관함으로 안 넘어가", "engineering", minecraft_version="1.20"))

    def test_empty_filter_does_not_embed_player_question(self) -> None:
        count = len(self.provider.calls)
        self.retriever.retrieve("질문", "unknown")
        self.assertEqual(count, len(self.provider.calls))

    def test_failed_query_falls_back_without_disabling_future_queries(self) -> None:
        self.provider.fail_query = True
        hits = self.retriever.retrieve("호퍼 연결", "engineering")
        self.assertEqual("lexical", hits[0].method)
        self.provider.fail_query = False
        self.assertEqual("hybrid", self.retriever.retrieve("호퍼 연결", "engineering")[0].method)

    def test_failed_index_remains_usable_lexically(self) -> None:
        retriever = KnowledgeRetriever(load_documents(), FakeVectors(fail_index=True))
        self.assertEqual("lexical", retriever.status()["method"])
        self.assertFalse(retriever.status()["indexReady"])
        self.assertEqual("basic_torch", retriever.retrieve("횃불", "basic")[0].document.document_id)

    def test_query_dimension_mismatch_falls_back(self) -> None:
        self.provider.query_vector = (1, 0)
        self.assertEqual("lexical", self.retriever.retrieve("횃불", "basic")[0].method)

    def test_weak_semantic_similarity_does_not_invent_a_match(self) -> None:
        self.provider.query_vector = (0.5, 0.5, 0.5, 0.5)
        self.assertEqual((), self.retriever.retrieve("키워드 없는 질문", "basic"))

    def test_documents_are_embedded_once_not_for_each_question(self) -> None:
        index_calls = len(self.provider.calls)
        self.retriever.retrieve("질문 하나", "engineering")
        self.retriever.retrieve("질문 둘", "engineering")
        self.assertEqual(index_calls + 2, len(self.provider.calls))
        self.assertEqual(len(self.retriever.semantic_documents), sum(len(batch) for batch in self.provider.calls[:index_calls]))
        self.assertTrue(all(len(batch) <= 16 for batch in self.provider.calls[:index_calls]))
        self.assertEqual(1, len(self.provider.calls[-1]))


if __name__ == "__main__":
    unittest.main()
