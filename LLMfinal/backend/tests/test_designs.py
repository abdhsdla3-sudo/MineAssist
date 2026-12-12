from __future__ import annotations

from copy import deepcopy
from http.client import HTTPConnection
import json
from pathlib import Path
import tempfile
import threading
import unittest

from mineassist_backend.designs import DesignCatalog, DesignValidationError, content_hash, validate_design, verification_input_hash
from mineassist_backend.llm import LLMConfig
from mineassist_backend.server import create_server

EXAMPLES = Path(__file__).resolve().parents[2] / "docs" / "next-stage" / "examples"


class DesignTest(unittest.TestCase):
    def setUp(self) -> None:
        self.design = json.loads((EXAMPLES / "blueprint-draft.json").read_text(encoding="utf-8"))
        self.source = json.loads((EXAMPLES / "source-draft.json").read_text(encoding="utf-8"))
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.designs = self.root / "designs"
        self.sources = self.root / "sources"
        self.designs.mkdir()
        self.sources.mkdir()

    def write(self) -> None:
        (self.designs / "furnace.json").write_text(json.dumps(self.design, ensure_ascii=False), encoding="utf-8")
        (self.sources / "source.json").write_text(json.dumps(self.source, ensure_ascii=False), encoding="utf-8")

    def catalog(self) -> DesignCatalog:
        self.write()
        return DesignCatalog.load(self.designs, self.sources)

    def synthetic_approval(self) -> None:
        # This is an isolated validator fixture, never a claim that a real game test passed.
        self.design["visibility"] = "public"
        self.design["testedExactVersions"] = ["1.21.10"]
        self.design["review"] = {"state": "GAME_VERIFIED", "gameVerified": True, "reviewer": "test-fixture", "evidenceIds": ["fixture-run"]}
        self.source["status"] = "GAME_VERIFIED"
        self.source["reviewedBy"] = "test-fixture"
        self.source["testedExactVersions"] = ["1.21.10"]
        self.source["rights"] = {"status": "CONFIRMED", "redistributionAllowed": True}
        self.source["evidence"]["gameTestRuns"] = [{"id": "fixture-run", "edition": "java", "minecraftVersion": "1.21.10", "testedOn": "2026-10-24", "reviewer": "test-fixture",
            "verificationInputHash": verification_input_hash(self.design), "rotations": [0, 90, 180, 270], "placementPassed": True, "textBuildPassed": True,
            "correctionPassed": True, "operationPassed": True, "resumePassed": True}]
        self.design["contentHash"] = content_hash(self.design)

    def test_real_draft_validates_but_is_never_recommended(self) -> None:
        validate_design(self.design)
        self.assertEqual([], self.catalog().summaries())
        self.assertIsNone(self.catalog().resolve(self.design["designId"], 1))

    def test_synthetic_approved_contract_resolves_immutable_copies(self) -> None:
        self.synthetic_approval()
        catalog = self.catalog()
        self.assertEqual(1, len(catalog.summaries()))
        resolved = catalog.resolve(self.design["designId"], 1)
        resolved["blocks"].clear()
        self.assertEqual(7, len(catalog.resolve(self.design["designId"], 1)["blocks"]))
        self.assertIsNone(catalog.resolve(self.design["designId"], 2))

    def test_missing_rights_exact_version_reviewer_or_run_blocks_publication(self) -> None:
        self.synthetic_approval()
        saved_design, saved_source = deepcopy(self.design), deepcopy(self.source)
        for category in ("rights", "version", "reviewer", "run", "rotation", "operation", "bedrock"):
            with self.subTest(category=category):
                self.design, self.source = deepcopy(saved_design), deepcopy(saved_source)
                if category == "rights": self.source["rights"]["redistributionAllowed"] = None
                elif category == "version": self.design["testedExactVersions"] = ["1.21.9"]
                elif category == "reviewer": self.design["review"].pop("reviewer")
                elif category == "run": self.source["evidence"]["gameTestRuns"] = []
                elif category == "rotation": self.source["evidence"]["gameTestRuns"][0]["rotations"] = [0]
                elif category == "operation": self.source["evidence"]["gameTestRuns"][0]["operationPassed"] = False
                elif category == "bedrock": self.source["evidence"]["gameTestRuns"][0]["edition"] = "bedrock"
                self.design["contentHash"] = content_hash(self.design)
                self.assertEqual([], self.catalog().summaries())

    def test_geometry_or_instruction_change_invalidates_evidence(self) -> None:
        self.synthetic_approval()
        self.design["steps"][1]["instruction"] = "수정된 설치 설명"
        self.design["contentHash"] = content_hash(self.design)
        self.assertEqual([], self.catalog().summaries())

    def test_review_promotion_keeps_test_inputs_but_changes_release_hash(self) -> None:
        original_input, original_hash = verification_input_hash(self.design), content_hash(self.design)
        self.synthetic_approval()
        self.design["revision"] = 2
        self.assertEqual(original_input, verification_input_hash(self.design))
        self.assertNotEqual(original_hash, content_hash(self.design))

    def test_duplicate_source_or_design_quarantines_both(self) -> None:
        self.synthetic_approval()
        self.write()
        (self.designs / "duplicate.json").write_text(json.dumps(self.design), encoding="utf-8")
        self.assertEqual([], DesignCatalog.load(self.designs, self.sources).summaries())
        (self.designs / "duplicate.json").unlink()
        (self.sources / "duplicate.json").write_text(json.dumps(self.source), encoding="utf-8")
        self.assertEqual([], DesignCatalog.load(self.designs, self.sources).summaries())

    def test_rejects_structural_errors_and_unsupported_features(self) -> None:
        original = deepcopy(self.design)
        cases = [lambda d: d.update(schemaVersion=True), lambda d: d.update(extra="unknown"),
            lambda d: d["blocks"][1]["properties"].update(waterlogged="false"),
            lambda d: d["blocks"][1]["properties"].update(facing="up"),
            lambda d: d["blocks"][1].update(pos=[0.5, 0, 0]), lambda d: d["blocks"][1].update(pos=d["blocks"][0]["pos"]),
            lambda d: d["blocks"][1].update(pos=[64, 64, 64]), lambda d: d["materials"][0].update(count=2),
            lambda d: d["steps"][0].update(dependsOn=["commission"]), lambda d: d["steps"][1].update(targets=["missing"]),
            lambda d: d.update(temporaryBlocks=[{}]), lambda d: d.update(fluids=[{}]), lambda d: d.update(entities=[{}]),
            lambda d: d["commissioning"].update(maxTicks=601), lambda d: d["commissioning"].update(sampleEveryTicks=0),
            lambda d: d["commissioning"]["fuel"].update(itemId="minecraft:stone"), lambda d: d.update(contentHash="sha256:wrong")]
        for index, mutate in enumerate(cases):
            with self.subTest(index=index):
                self.design = deepcopy(original)
                mutate(self.design)
                with self.assertRaises(DesignValidationError): validate_design(self.design)

    def test_malformed_file_isolated_from_other_backend_features(self) -> None:
        (self.designs / "invalid.json").write_text('{"schemaVersion":1,"schemaVersion":2}', encoding="utf-8")
        catalog = DesignCatalog.load(self.designs, self.sources)
        self.assertEqual(1, catalog.rejected_count)
        self.assertEqual([], catalog.summaries())


class CatalogHttpTest(unittest.TestCase):
    def test_empty_catalog_and_invalid_resolve_never_fetch_urls(self) -> None:
        server = create_server(port=0, llm_config=LLMConfig())
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            for method, path, data, expected in (("GET", "/build/catalog", None, 200),
                ("POST", "/build/resolve", {"designId": "https://example.com", "revision": 1}, 422),
                ("POST", "/build/resolve", {"designId": "mineassist:missing", "revision": True}, 422),
                ("POST", "/build/resolve", {"designId": "mineassist:missing", "revision": 1, "url": "https://example.com"}, 422)):
                connection = HTTPConnection("127.0.0.1", server.server_port, timeout=3)
                connection.request(method, path, body=None if data is None else json.dumps(data), headers={"Content-Type": "application/json"})
                response = connection.getresponse()
                payload = json.loads(response.read())
                self.assertEqual(expected, response.status)
                if method == "GET": self.assertEqual([], payload["designs"])
                connection.close()
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)
