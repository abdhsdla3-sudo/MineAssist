from __future__ import annotations

import json
import unittest

from mineassist_backend.llm import DisabledProvider
from mineassist_backend.parser import RequestValidationError, parse_request
from mineassist_backend.rag import KnowledgeRetriever, load_documents
from mineassist_backend.response import build_prompt, generate_response
from tests.fixtures import engineering_request


class PartialStructureTest(unittest.TestCase):
    def test_legacy_snapshot_defaults_to_zero_omission_counts(self) -> None:
        request = parse_request(engineering_request())
        self.assertEqual(0, request.structure.omitted_block_count)
        self.assertEqual(0, request.structure.skipped_block_count)

    def test_partial_structure_explains_limits_in_response_and_prompt(self) -> None:
        raw = engineering_request()
        raw["structure"].update(omittedBlockCount=100, skippedBlockCount=5)
        request = parse_request(raw)
        response = generate_response(request, KnowledgeRetriever(load_documents()), DisabledProvider())
        self.assertEqual("no_confirmed_issue", response.cause)
        self.assertTrue(any("100개를 제외" in limitation for limitation in response.limitations))
        self.assertTrue(any("5개는 스캔하지" in limitation for limitation in response.limitations))
        prompt = json.loads(build_prompt(request, response.findings, response.sources))
        self.assertEqual(100, prompt["structure"]["omittedBlockCount"])
        self.assertEqual(5, prompt["structure"]["skippedBlockCount"])
        self.assertEqual(100, request.summary()["structure"]["omittedBlockCount"])

    def test_invalid_omission_counts_are_rejected(self) -> None:
        for field in ("omittedBlockCount", "skippedBlockCount"):
            for value in (None, -1, 2198, True, "1", 0.5):
                with self.subTest(field=field, value=value):
                    raw = engineering_request()
                    raw["structure"][field] = value
                    with self.assertRaises(RequestValidationError):
                        parse_request(raw)


if __name__ == "__main__":
    unittest.main()
