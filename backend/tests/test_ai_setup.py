from __future__ import annotations

import hashlib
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
                self.assertEqual(["pull", "qwen3:8b-q4_K_M"], run.call_args.args[0][-2:])
                self.assertEqual("127.0.0.1:11434", run.call_args.kwargs["env"]["OLLAMA_HOST"])
                provider.return_value.generate.assert_called_once()
                save.assert_called_once_with(game, "qwen3:8b-q4_K_M")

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

    def _tuned_case(self, game: Path, gguf: bytes, *, model_file: Path | None):
        archive = builder.build_bundle(ROOT, game / "output")
        with zipfile.ZipFile(archive) as source:
            source.extractall(game)
        bundle = game / "0.19.2"
        settings = json.loads((bundle / "ai-setup.json").read_text(encoding="utf-8"))
        settings["tunedModel"].update(sha256=hashlib.sha256(gguf).hexdigest(), bytes=len(gguf))
        raw = json.dumps(settings).encode("utf-8")
        (bundle / "ai-setup.json").write_bytes(raw)
        manifest = json.loads((bundle / "manifest.json").read_text(encoding="utf-8"))
        manifest["files"]["ai-setup.json"] = hashlib.sha256(raw).hexdigest()
        (bundle / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        executable = game / "ollama.exe"
        executable.write_bytes(b"test-only")
        written = {}
        with patch.object(setup_tool, "__file__", str(bundle / "ai-setup.py")), \
                patch("mineassist_backend.llm.OllamaProvider") as provider, \
                patch.object(setup_tool.shutil, "which", return_value=str(executable)), \
                patch.dict(os.environ, {"LOCALAPPDATA": str(game)}), \
                patch.object(setup_tool, "download_installer") as download, \
                patch.object(setup_tool.subprocess, "run") as run, \
                patch.object(setup_tool, "save_model") as save, \
                patch("builtins.input", return_value=""):
            run.side_effect = lambda command, **kwargs: written.update(modelfile=Path(command[-1]).read_text(encoding="utf-8"))
            provider.return_value.status.return_value = {"availability": "model_missing"}
            provider.return_value.generate.return_value = "준비됐습니다."
            try:
                setup_tool.setup(game, check_only=False, model=setup_tool.TUNED_4B, model_file=model_file)
            finally:
                download.assert_not_called()
            return run, save, written, executable

    def test_tuned_4b_is_created_from_the_verified_shared_file_not_pulled(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            game = Path(folder)
            gguf = game / "공유 폴더" / "AI 모델" / "model.gguf"
            gguf.parent.mkdir(parents=True)
            gguf.write_bytes(b"GGUF test weights")
            run, save, written, executable = self._tuned_case(game, gguf.read_bytes(), model_file=gguf)
            self.assertEqual([str(executable), "create", setup_tool.TUNED_4B, "-f"], run.call_args.args[0][:4])
            self.assertTrue(written["modelfile"].startswith(f'FROM "{gguf.resolve()}"\n'))
            self.assertIn("TEMPLATE", written["modelfile"])
            save.assert_called_once_with(game, setup_tool.TUNED_4B)

    def test_tuned_4b_falls_back_to_game_models_folder_and_rejects_a_changed_file(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            game = Path(folder)
            copied = game / "mineassist" / "models" / "MineAssist-Qwen3-4B-pick-v4-Q4_K_M.gguf"
            copied.parent.mkdir(parents=True)
            copied.write_bytes(b"GGUF test weights")
            run, save, _, _ = self._tuned_case(game, b"GGUF test weights", model_file=None)
            self.assertEqual("create", run.call_args.args[0][1])
            copied.write_bytes(b"GGUF test weightz")
            with self.assertRaisesRegex(ValueError, "손상되었거나"):
                self._tuned_case(game, b"GGUF test weights", model_file=None)
            copied.unlink()
            with self.assertRaisesRegex(ValueError, "AI 모델"):
                self._tuned_case(game, b"GGUF test weights", model_file=None)

    def test_tuned_4b_names_match_the_windows_helpers(self) -> None:
        settings = json.loads((ROOT / "distribution" / "ai-setup.json").read_text(encoding="utf-8"))
        tuned = settings["tunedModel"]
        self.assertEqual(setup_tool.TUNED_4B, tuned["name"])
        installer = (ROOT / "distribution" / "windows" / "Installer.cs").read_text(encoding="utf-8")
        self.assertIn(f'Model4B = "{tuned["name"]}"', installer)
        self.assertIn(f'Model4BFile = "{tuned["file"]}"', installer)
        uninstaller = (ROOT / "distribution" / "windows" / "Uninstaller.cs").read_text(encoding="utf-8")
        self.assertIn('{ "' + '", "'.join(setup_tool.MODELS) + '" }', uninstaller)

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
