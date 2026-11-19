from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from tests.test_distribution import ROOT, builder, load_tool
from mineassist_backend.llm import LLMUnavailableError

setup_tool = load_tool("mineassist_ai_setup", ROOT / "distribution" / "ai-setup.py")


class AISetupTest(unittest.TestCase):
    def test_missing_selected_8b_uses_existing_ollama_and_saves_only_after_generation(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            game = Path(folder)
            archive = builder.build_bundle(ROOT, game / "output")
            with zipfile.ZipFile(archive) as source:
                source.extractall(game)
            executable = game / "ollama.exe"
            executable.write_bytes(b"test-only")
            with patch.object(setup_tool, "__file__", str(game / "0.19.2" / "ai-setup.py")), \
                    patch("mineassist_backend.llm.OllamaProvider") as provider, \
                    patch.object(setup_tool.shutil, "which", return_value=str(executable)), \
                    patch.dict(os.environ, {"LOCALAPPDATA": str(game)}), \
                    patch.object(setup_tool, "download_installer") as download, \
                    patch.object(setup_tool.subprocess, "run") as run, \
                    patch.object(setup_tool, "save_model") as save, \
                    patch("builtins.input", return_value=""):
                provider.return_value.status.return_value = {"availability": "model_missing"}
                provider.return_value.generate.return_value = "준비됐습니다."
                setup_tool.setup(game, check_only=False, model="qwen3:8b-q4_K_M")
                download.assert_not_called()
                self.assertEqual([str(executable), "pull", "qwen3:8b-q4_K_M"], run.call_args.args[0])
                provider.return_value.generate.assert_called_once()
                save.assert_called_once_with(game, "qwen3:8b-q4_K_M")

    def test_model_setting_preserves_existing_game_preferences(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            game = Path(folder)
            path = game / "config" / "mineassist.json"
            path.parent.mkdir()
            path.write_text(json.dumps({"autoStartBackend": False, "backendDirectory": "C:/Game/backend"}), encoding="utf-8")
            setup_tool.save_model(game, "test-model")
            self.assertEqual({"autoStartBackend": False, "backendDirectory": "C:/Game/backend", "ollamaModel": "test-model"},
                             json.loads(path.read_text(encoding="utf-8")))

    @unittest.skipUnless(os.name == "nt", "Windows Ollama installer flow")
    def test_new_pc_installs_then_pulls_and_verifies_before_saving(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            game = Path(folder)
            bundle_zip = builder.build_bundle(ROOT, game / "output")
            with zipfile.ZipFile(bundle_zip) as archive:
                archive.extractall(game / "backend")
            bundle = game / "backend" / "0.19.2"
            executable = game / "Programs" / "Ollama" / "ollama.exe"
            statuses = ["unavailable", "unavailable", "model_missing", "model_missing"]
            with patch.object(setup_tool, "__file__", str(bundle / "ai-setup.py")), \
                    patch("mineassist_backend.llm.OllamaProvider") as provider, \
                    patch.object(setup_tool, "download_installer", return_value=game / "OllamaSetup.exe") as download, \
                    patch.object(setup_tool.shutil, "which", return_value=None), \
                    patch.dict(os.environ, {"LOCALAPPDATA": str(game)}), \
                    patch.object(setup_tool.subprocess, "run") as run, \
                    patch.object(setup_tool.subprocess, "Popen"), \
                    patch("builtins.input", return_value=""), \
                    patch.object(setup_tool, "save_model") as save:
                # Installation makes the executable available before starting Ollama.
                def installed(*args, **kwargs):
                    executable.parent.mkdir(parents=True, exist_ok=True)
                    executable.write_bytes(b"test-executable")
                run.side_effect = installed
                provider.return_value.status.side_effect = [{"availability": value} for value in statuses]
                provider.return_value.generate.return_value = "준비됐습니다."
                setup_tool.setup(game, check_only=False)
                download.assert_called_once()
                self.assertEqual(2, run.call_count)
                self.assertEqual(["pull", "qwen3:4b-instruct-2507-q4_K_M"], run.call_args.args[0][-2:])
                self.assertEqual("127.0.0.1:11434", run.call_args.kwargs["env"]["OLLAMA_HOST"])
                provider.return_value.generate.assert_called_once()
                save.assert_called_once_with(game, "qwen3:4b-instruct-2507-q4_K_M")

    def test_check_only_never_installs_downloads_generates_or_saves(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            game = Path(folder)
            archive = builder.build_bundle(ROOT, game / "output")
            with zipfile.ZipFile(archive) as source:
                source.extractall(game)
            with patch.object(setup_tool, "__file__", str(game / "0.19.2" / "ai-setup.py")), \
                    patch("mineassist_backend.llm.OllamaProvider") as provider, \
                    patch.object(setup_tool, "download_installer") as download, \
                    patch.object(setup_tool, "save_model") as save:
                provider.return_value.status.return_value = {"availability": "unavailable"}
                setup_tool.setup(game, check_only=True)
                download.assert_not_called()
                provider.return_value.generate.assert_not_called()
                save.assert_not_called()

    def test_installed_model_with_failed_generation_does_not_save_success(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            game = Path(folder)
            archive = builder.build_bundle(ROOT, game / "output")
            with zipfile.ZipFile(archive) as source:
                source.extractall(game)
            with patch.object(setup_tool, "__file__", str(game / "0.19.2" / "ai-setup.py")), \
                    patch("mineassist_backend.llm.OllamaProvider") as provider, \
                    patch("builtins.input", return_value=""), \
                    patch.object(setup_tool, "download_installer") as download, \
                    patch.object(setup_tool, "save_model") as save:
                provider.return_value.status.return_value = {"availability": "model_available"}
                provider.return_value.generate.side_effect = LLMUnavailableError("timeout")
                with self.assertRaisesRegex(ValueError, "실제 답변 생성에 실패"):
                    setup_tool.setup(game, check_only=False)
                download.assert_not_called()
                save.assert_not_called()
