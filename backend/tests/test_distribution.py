from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
import zipfile
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[2]


def load_tool(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


builder = load_tool("mineassist_bundle_builder", ROOT / "tools" / "build_backend_bundle.py")
launcher = load_tool("mineassist_bundle_launcher", ROOT / "distribution" / "bundle.py")


class DistributionTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory(prefix="MineAssist 한글 설치 ")
        self.addCleanup(self.temporary.cleanup)
        self.directory = Path(self.temporary.name)
        self.archive = builder.build_bundle(ROOT, self.directory / "output")
        with zipfile.ZipFile(self.archive) as archive:
            self.entries = archive.namelist()
            archive.extractall(self.directory / "설치 폴더")
        self.install = self.directory / "설치 폴더" / launcher.BACKEND_VERSION

    def manifest(self) -> dict:
        return json.loads((self.install / "manifest.json").read_text(encoding="utf-8"))

    def write_manifest(self, value: dict) -> None:
        (self.install / "manifest.json").write_text(json.dumps(value), encoding="utf-8")

    def test_bundle_is_repeatable_and_has_no_development_files(self) -> None:
        original = self.archive.read_bytes()
        builder.build_bundle(ROOT, self.archive.parent)
        self.assertEqual(original, self.archive.read_bytes())
        self.assertFalse(any("tests/" in name or "__pycache__" in name or name.endswith(".jar") for name in self.entries))
        manifest = launcher.validate_bundle(self.install)
        self.assertEqual([1], manifest["buildSchemaVersions"])
        command = (self.install / "start-backend.cmd").read_bytes()
        self.assertNotIn(b"\n", command.replace(b"\r\n", b""))

    def test_runs_from_outside_checkout_with_korean_path_and_no_cache(self) -> None:
        environment = {**os.environ, "MINEASSIST_LLM_PROVIDER": "disabled", "MINEASSIST_EMBEDDING_MODEL": ""}
        for _ in range(2):
            result = subprocess.run([sys.executable, "-I", "-X", "utf8", str(self.install / "bundle.py"), "--check"],
                                    cwd=self.directory, env=environment, capture_output=True, text=True, encoding="utf-8", timeout=15)
            self.assertEqual(0, result.returncode, result.stderr)
            self.assertIn("서버와 모델은 실행하지 않았습니다", result.stdout)
            launcher.validate_bundle(self.install)
        self.assertFalse(list(self.install.rglob("*.pyc")))

    def test_rejects_corrupted_and_missing_files(self) -> None:
        path = self.install / "knowledge" / "basic.json"
        original = path.read_bytes()
        path.write_bytes(original + b" ")
        with self.assertRaisesRegex(ValueError, "손상"):
            launcher.validate_bundle(self.install)
        path.unlink()
        with self.assertRaises(OSError):
            launcher.validate_bundle(self.install)

    def test_rejects_wrong_versions_capabilities_and_missing_entries(self) -> None:
        original = self.manifest()
        for key, value in (("backendVersion", "9.0.0"), ("apiVersion", 2), ("minimumPython", "3.9"), ("buildSchemaVersions", [2])):
            with self.subTest(key=key):
                self.write_manifest({**original, key: value})
                with self.assertRaises(ValueError):
                    launcher.validate_bundle(self.install)
        original["files"].pop("knowledge/basic.json")
        self.write_manifest(original)
        with self.assertRaises(ValueError):
            launcher.validate_bundle(self.install)

    def test_rejects_unsafe_paths_and_duplicate_keys(self) -> None:
        original = self.manifest()
        for name in ("../outside.py", "/outside.py", "C:/outside.py", "backend\\evil.py", "backend//evil.py", "./evil.py"):
            with self.subTest(name=name):
                self.write_manifest({**original, "files": {**original["files"], name: "0" * 64}})
                with self.assertRaises(ValueError):
                    launcher.validate_bundle(self.install)
        (self.install / "manifest.json").write_text('{"files":{},"files":{}}', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "중복"):
            launcher.validate_bundle(self.install)

    def test_rejects_unlisted_importable_code_and_bytecode(self) -> None:
        for name in ("unexpected.py", "unexpected.pyc", "unexpected.PYD"):
            with self.subTest(name=name):
                path = self.install / "backend" / name
                path.write_bytes(b"unexpected")
                with self.assertRaisesRegex(ValueError, "없는 Backend 코드"):
                    launcher.validate_bundle(self.install)
                path.unlink()

    def test_rejects_excess_file_size_before_reading(self) -> None:
        with patch.object(launcher, "MAX_FILE_BYTES", 1):
            with self.assertRaisesRegex(ValueError, "크기 제한"):
                launcher.validate_bundle(self.install)

    def test_rejects_unlisted_catalog_or_knowledge_data(self) -> None:
        for directory in ("knowledge", "designs", "sources"):
            with self.subTest(directory=directory):
                path = self.install / directory / "unreviewed.json"
                path.parent.mkdir(exist_ok=True)
                path.write_text('{"status":"GAME_VERIFIED"}', encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "없는 지식/설계 자료"):
                    launcher.validate_bundle(self.install)
                path.unlink()

    def test_corruption_stops_launcher_without_server_start(self) -> None:
        (self.install / "backend" / "mineassist_backend" / "server.py").write_text("raise AssertionError('must not import')", encoding="utf-8")
        result = subprocess.run([sys.executable, "-I", "-X", "utf8", str(self.install / "bundle.py"), "--check"],
                                cwd=self.directory, capture_output=True, text=True, encoding="utf-8", timeout=15)
        self.assertEqual(1, result.returncode)
        self.assertIn("손상", result.stderr)
        self.assertNotIn("AssertionError", result.stderr)

    def test_installed_bundle_serves_health_without_checkout(self) -> None:
        environment = {**os.environ, "MINEASSIST_LLM_PROVIDER": "disabled", "MINEASSIST_EMBEDDING_MODEL": ""}
        log_path = self.directory / "bundle-server.log"
        with log_path.open("w", encoding="utf-8") as log:
            process = subprocess.Popen([sys.executable, "-I", "-X", "utf8", str(self.install / "bundle.py"), "--port", "0"],
                                       cwd=self.directory, env=environment, stdout=log, stderr=log)
            try:
                for _ in range(100):
                    text = log_path.read_text(encoding="utf-8")
                    if "listening on " in text:
                        address = text.split("listening on ", 1)[1].splitlines()[0]
                        break
                    self.assertIsNone(process.poll(), text)
                    time.sleep(0.05)
                else:
                    self.fail("Standalone Backend did not become ready within 5 seconds")
                with urlopen(address + "/health", timeout=3) as response:
                    health = json.load(response)
                self.assertEqual("mineassist-backend", health["service"])
                self.assertEqual(launcher.BACKEND_VERSION, health["version"])
                self.assertEqual("disabled", health["llm"]["availability"])
            finally:
                process.terminate()
                process.wait(timeout=5)
