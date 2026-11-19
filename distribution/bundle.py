"""Validate a user-installed Backend bundle before importing its server code."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import stat
import sys

BUNDLE_SCHEMA = 1


def _read_backend_version() -> str:
    # Read (never import) __version__: next to this file in an installed bundle, or ../backend in the repository.
    here = Path(__file__).resolve().parent
    for base in (here, here.parent):
        init = base / "backend" / "mineassist_backend" / "__init__.py"
        if init.is_file():
            match = re.search(r'^__version__ = "([0-9]+\.[0-9]+\.[0-9]+)"$', init.read_text(encoding="utf-8"), re.MULTILINE)
            if match is None:
                break
            return match.group(1)
    raise RuntimeError("Backend 버전을 확인할 수 없습니다.")


BACKEND_VERSION = _read_backend_version()
API_VERSION = 1
MAX_FILE_BYTES = 2_097_152
MAX_TOTAL_BYTES = 33_554_432
REQUIRED_FILES = {
    "bundle.py", "start-backend.cmd", "README.md", "NOTICE.txt",
    "backend/mineassist_backend/__init__.py", "backend/mineassist_backend/__main__.py",
    "backend/mineassist_backend/server.py", "knowledge/basic.json", "knowledge/engineering.json",
}


def _unique_object(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("manifest에 중복 키가 있습니다.")
        result[key] = value
    return result


def _is_link(path: Path) -> bool:
    # st_file_attributes also covers Windows junctions on the minimum Python 3.11.
    return path.is_symlink() or bool(getattr(path.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def validate_bundle(root: Path) -> dict:
    if _is_link(root):
        raise ValueError("묶음 경로는 심볼릭 링크일 수 없습니다.")
    root = root.resolve(strict=True)
    manifest_path = root / "manifest.json"
    if _is_link(manifest_path) or manifest_path.stat().st_size > 262_144:
        raise ValueError("manifest 경로 또는 크기가 잘못되었습니다.")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"), object_pairs_hook=_unique_object)
    if not isinstance(manifest, dict) or manifest.get("bundleSchemaVersion") != BUNDLE_SCHEMA:
        raise ValueError("지원하지 않는 묶음 스키마입니다.")
    if manifest.get("backendVersion") != BACKEND_VERSION or manifest.get("apiVersion") != API_VERSION:
        raise ValueError("Backend/API 버전이 일치하지 않습니다.")
    if manifest.get("minimumPython") != "3.11" or manifest.get("buildSchemaVersions") != [1]:
        raise ValueError("지원하지 않는 Python/건설 기능 계약입니다.")
    files = manifest.get("files")
    if not isinstance(files, dict) or not REQUIRED_FILES.issubset(files) or not 1 <= len(files) <= 128:
        raise ValueError("묶음 필수 파일이 누락되었거나 파일 수가 잘못되었습니다.")
    total = 0
    for name, expected in files.items():
        if not isinstance(name, str) or not name or "\\" in name or ":" in name:
            raise ValueError("잘못된 묶음 파일 경로입니다.")
        relative = PurePosixPath(name)
        if relative.is_absolute() or any(part in {".", ".."} for part in name.split("/")) or relative.as_posix() != name:
            raise ValueError("묶음 경로 이탈을 허용하지 않습니다.")
        if name == "manifest.json" or not isinstance(expected, str) or re.fullmatch(r"[0-9a-f]{64}", expected) is None:
            raise ValueError("잘못된 SHA-256 항목입니다.")
        path = root.joinpath(*relative.parts)
        if any(_is_link(parent) for parent in [path, *path.parents] if parent != root and root in parent.parents):
            raise ValueError("묶음 내부 링크를 허용하지 않습니다.")
        if not path.resolve(strict=True).is_relative_to(root) or not path.is_file():
            raise ValueError("묶음 파일이 설치 경로를 벗어납니다.")
        size = path.stat().st_size
        total += size
        if size > MAX_FILE_BYTES or total > MAX_TOTAL_BYTES:
            raise ValueError("묶음 크기 제한을 초과했습니다.")
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(f"파일이 손상되었거나 변경되었습니다: {name}")
    # An unlisted Python module could otherwise be imported by the validated server.
    for path in (root / "backend").rglob("*"):
        if _is_link(path):
            raise ValueError("Backend 내부 링크를 허용하지 않습니다.")
        if path.is_file() and path.suffix.lower() in {".py", ".pyc", ".pyo", ".pyd", ".dll", ".so"} and path.relative_to(root).as_posix() not in files:
            raise ValueError("manifest에 없는 Backend 코드가 있습니다.")
    for directory in ("knowledge", "designs", "sources"):
        for path in (root / directory).rglob("*"):
            if _is_link(path) or path.is_file() and path.suffix.lower() == ".json" and path.relative_to(root).as_posix() not in files:
                raise ValueError("manifest에 없는 지식/설계 자료 또는 링크가 있습니다.")
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description="MineAssist 설치 묶음 검사 및 실행")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--managed-instance")
    args = parser.parse_args()
    try:
        if sys.version_info < (3, 11):
            raise ValueError("Python 3.11 이상이 필요합니다.")
        root = Path(__file__).absolute().parent
        validate_bundle(root)
        sys.dont_write_bytecode = True
        sys.path.insert(0, str(root / "backend"))
        from mineassist_backend.llm import LLMConfig
        from mineassist_backend.rag import load_documents
        LLMConfig.from_environment().validate()
        if not load_documents():
            raise ValueError("지식 문서가 없습니다.")
        if args.check:
            print("묶음·Python·지식·Backend 설정 확인 완료. 서버와 모델은 실행하지 않았습니다.")
            return 0
        from mineassist_backend.server import main as server_main
        sys.argv = [sys.argv[0], "--host", args.host, "--port", str(args.port)]
        if args.managed_instance is not None:
            sys.argv += ["--managed-instance", args.managed_instance]
        server_main()
        return 0
    except (OSError, ValueError, ImportError) as error:
        print(f"MineAssist 묶음을 시작할 수 없습니다: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
