"""Set up this PC's local Ollama and persist the selected model for the mod."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

TUNED_4B = "mineassist-qwen3-4b:pick-v4-q4_K_M"
# The fine-tuned 4B is the light choice; the stock 4B stays valid for configurations saved before it.
MODELS = (TUNED_4B, "qwen3:4b-instruct-2507-q4_K_M", "qwen3:8b-q4_K_M")


def download_installer(settings: dict, directory: Path) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / "OllamaSetup.exe"
    if target.is_file():
        with target.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() == settings["installerSha256"]:
                return target
    with tempfile.NamedTemporaryFile(dir=directory, suffix=".download", delete=False) as temporary:
        partial = Path(temporary.name)
        try:
            downloaded = 0
            with urllib.request.urlopen(settings["installerUrl"], timeout=60) as response:
                while data := response.read(1024 * 1024):
                    downloaded += len(data)
                    if downloaded > settings["installerBytes"]:
                        raise ValueError("Ollama 설치 파일이 예상 크기를 초과했습니다.")
                    temporary.write(data)
                    if downloaded // (32 * 1024 * 1024) != (downloaded - len(data)) // (32 * 1024 * 1024):
                        print(f"Ollama 다운로드 {downloaded * 100 // settings['installerBytes']}%", flush=True)
            temporary.flush()
            temporary.close()
            with partial.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            if downloaded != settings["installerBytes"] or digest != settings["installerSha256"]:
                raise ValueError("공식 Ollama 설치 파일 검사에 실패했습니다. 다시 실행해 주세요.")
            partial.replace(target)
        finally:
            temporary.close()
            partial.unlink(missing_ok=True)
    return target


def find_tuned_model(settings: dict, game: Path, model_file: Path | None) -> Path:
    """The fine-tuned 4B GGUF ships in the shared ZIP's 'AI 모델' folder, not in the Ollama library."""
    tuned = settings["tunedModel"]
    candidates = [model_file] if model_file is not None else [game / "mineassist" / "models" / tuned["file"]]
    for path in candidates:
        if path.is_file():
            if path.stat().st_size != tuned["bytes"]:
                raise ValueError(f"MineAssist 4B 모델 파일 크기가 다릅니다: {path}")
            print("MineAssist 4B 모델 파일을 검사합니다.", flush=True)
            with path.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != tuned["sha256"]:
                    raise ValueError(f"MineAssist 4B 모델 파일이 손상되었거나 다른 파일입니다: {path}")
            return path.resolve()
    raise ValueError("MineAssist 4B 모델 파일을 찾지 못했습니다. 공유 ZIP의 'AI 모델' 폴더에 있는 "
                     f"{tuned['file']}을 {game / 'mineassist' / 'models'} 폴더에 복사한 뒤 다시 실행하세요.")


def create_tuned_model(executable: Path, settings: dict, gguf: Path, environment: dict) -> None:
    template = (Path(__file__).resolve().parent / "qwen3-4b-pick.Modelfile").read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory() as folder:
        modelfile = Path(folder) / "Modelfile"
        modelfile.write_text(f'FROM "{gguf}"\n' + template, encoding="utf-8")
        subprocess.run([str(executable), "create", settings["tunedModel"]["name"], "-f", str(modelfile)], check=True, env=environment)


def save_model(game: Path, model: str) -> None:
    path = game / "config" / "mineassist.json"
    if path.is_symlink() or any(parent.is_symlink() for parent in path.parents):
        raise ValueError("설정 경로에 링크가 있습니다.")
    original = path.read_bytes() if path.exists() else None
    if original is not None and len(original) > 16_384:
        raise ValueError("MineAssist 설정 파일이 너무 큽니다.")
    config = {} if original is None else json.loads(original.decode("utf-8-sig"))
    if not isinstance(config, dict):
        raise ValueError("MineAssist 설정은 JSON 객체여야 합니다.")
    config["ollamaModel"] = model
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".json", delete=False) as temporary:
        temporary_path = Path(temporary.name)
        temporary.write((json.dumps(config, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    try:
        current = path.read_bytes() if path.exists() else None
        if current != original:
            raise ValueError("설치 중 MineAssist 설정이 바뀌었습니다. 다시 실행해 주세요.")
        temporary_path.replace(path)
    finally:
        temporary_path.unlink(missing_ok=True)


def setup(game: Path, *, check_only: bool, model: str | None = None, model_file: Path | None = None) -> None:
    root = Path(__file__).resolve().parent
    sys.path.insert(0, str(root))
    from bundle import validate_bundle
    validate_bundle(root)
    sys.path.insert(0, str(root / "backend"))
    from mineassist_backend.llm import LLMConfig, LLMUnavailableError, OllamaProvider
    from mineassist_backend.rag import load_documents

    settings = json.loads((root / "ai-setup.json").read_text(encoding="utf-8"))
    if model is None:
        config_path = game / "config" / "mineassist.json"
        saved_model = None
        if config_path.is_file():
            if config_path.stat().st_size > 16_384:
                raise ValueError("MineAssist 설정 파일이 너무 큽니다.")
            config = json.loads(config_path.read_text(encoding="utf-8-sig"))
            saved_model = config.get("ollamaModel") if isinstance(config, dict) else None
        model = saved_model if saved_model in MODELS else settings["model"]
    provider = OllamaProvider(LLMConfig("ollama", model, timeout_seconds=60))
    print("MineAssist 로컬 AI 설정 · Minecraft Java Edition 1.21.10", flush=True)
    print(f"내장 지식 자료 {len(load_documents())}개 확인 완료.", flush=True)
    status = provider.status()
    print(f"선택 모델 {model} · 상태 {status['availability']}", flush=True)
    if check_only:
        print("검사만 완료했습니다. 앱 설치·모델 다운로드·답변 생성·설정 변경은 수행하지 않았습니다.")
        return

    print("게임과 MineAssist Backend를 종료한 상태에서 진행하세요.")
    print("Ollama가 없으면 공식 앱을 설치합니다. 선택 모델이 없으면 8B는 약 5.2GB를 다운로드하고, 4B는 공유 ZIP의 모델 파일(약 2.5GB)로 등록합니다.")
    print("앱·모델·다운로드 임시 파일을 위해 약 15~20GB의 여유 공간을 권장합니다.")
    if input("AI 설치와 실제 답변 테스트를 진행하려면 Enter, 취소하려면 N을 입력하세요. ").strip().lower() == "n":
        return

    executable = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Ollama" / "ollama.exe"
    found = shutil.which("ollama")
    ollama_environment = {**os.environ, "OLLAMA_HOST": "127.0.0.1:11434"}
    if not executable.is_file() and found:
        executable = Path(found)
    if status["availability"] == "unavailable":
        if not executable.is_file():
            print("공식 Ollama 설치 프로그램 다운로드 중...", flush=True)
            installer = download_installer(settings, game / "mineassist" / "downloads")
            subprocess.run([str(installer), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/SP-"], check=True)
        if not executable.is_file():
            raise ValueError("Ollama 실행 파일을 찾지 못했습니다. 공식 앱 설치 후 다시 실행하세요.")
        if provider.status()["availability"] == "unavailable":
            startup = subprocess.STARTUPINFO()
            startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startup.wShowWindow = subprocess.SW_HIDE
            subprocess.Popen([str(executable), "serve"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, startupinfo=startup,
                             creationflags=subprocess.CREATE_NEW_PROCESS_GROUP, env=ollama_environment)
        deadline = time.monotonic() + 30
        while provider.status()["availability"] == "unavailable" and time.monotonic() < deadline:
            time.sleep(0.5)
    status = provider.status()
    if status["availability"] == "unavailable":
        raise ValueError("이 PC의 Ollama에 연결하지 못했습니다. Ollama 앱을 실행한 뒤 다시 시도하세요.")
    if status["availability"] == "model_missing":
        if not executable.is_file():
            raise ValueError("Ollama 실행 파일을 찾지 못했습니다. 공식 앱에서 선택 모델을 설치한 뒤 다시 시도하세요.")
        if model == TUNED_4B:
            print("MineAssist 4B 모델을 Ollama에 등록합니다.", flush=True)
            create_tuned_model(executable, settings, find_tuned_model(settings, game, model_file), ollama_environment)
        else:
            print("Qwen3 모델 다운로드 중입니다. 네트워크 속도에 따라 시간이 걸립니다.", flush=True)
            subprocess.run([str(executable), "pull", model], check=True, env=ollama_environment)
    print("실제 모델 답변을 검사합니다. 처음에는 모델 로드에 시간이 걸릴 수 있습니다.", flush=True)
    try:
        answer = provider.generate("한국어 한 문장으로 답하세요.", "마인크래프트 도우미로 사용할 준비가 됐는지 짧게 답하세요.")
    except LLMUnavailableError as error:
        raise ValueError("모델을 준비했지만 실제 답변 생성에 실패했습니다. GPU·메모리 여유와 Ollama 상태를 확인하고 다시 실행하세요.") from error
    save_model(game, model)
    print("실제 생성 답변 확인 완료.", flush=True)
    print(answer, flush=True)
    print("설정을 저장했습니다. 모든 Minecraft·Backend 창을 닫고 다시 실행한 뒤 /ai status로 확인하세요.", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="MineAssist AI 간편 설정")
    parser.add_argument("--game-directory", required=True, type=Path)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--model", choices=MODELS)
    parser.add_argument("--model-file", type=Path, help="MineAssist 4B GGUF (공유 ZIP의 'AI 모델' 폴더)")
    args = parser.parse_args()
    try:
        if not args.game_directory.is_dir():
            raise ValueError("설치한 게임 폴더를 찾지 못했습니다.")
        setup(args.game_directory.resolve(), check_only=args.check, model=args.model, model_file=args.model_file)
        return 0
    except (OSError, ValueError, ImportError, subprocess.SubprocessError) as error:
        print(f"AI 설정을 완료하지 못했습니다. {error}", file=sys.stderr)
        return 1
    finally:
        if not args.check and sys.stdin.isatty():
            input("Enter를 누르면 이 창을 닫습니다. ")


if __name__ == "__main__":
    raise SystemExit(main())
