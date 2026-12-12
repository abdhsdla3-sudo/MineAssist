"""Create the versioned, dependency-free Backend ZIP without touching an install."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import tempfile
import zipfile


def build_bundle(root: Path, output: Path) -> Path:
    package = root / "backend" / "mineassist_backend"
    version_match = re.search(r'^__version__ = "([0-9]+\.[0-9]+\.[0-9]+)"$', (package / "__init__.py").read_text(encoding="utf-8"), re.MULTILINE)
    if version_match is None:
        raise ValueError("Backend 버전을 확인할 수 없습니다.")
    version = version_match.group(1)
    sources = {path.relative_to(root).as_posix(): path for path in package.rglob("*.py")}
    sources.update({path.relative_to(root).as_posix(): path for path in (root / "knowledge").glob("*.json")})
    for directory in ("designs", "sources"):
        sources.update({path.relative_to(root).as_posix(): path for path in (root / directory).glob("*") if path.suffix in {".json", ".md"}})
    sources.update({name: root / "distribution" / name for name in ("bundle.py", "start-backend.cmd", "README.md", "NOTICE.txt", "ai-setup.py", "AI 연결 설정.cmd", "ai-setup.json", "qwen3-4b-pick.Modelfile")})
    sources["start-ai-backend.cmd"] = root / "start-ai-backend.cmd"
    contents = {}
    for name, path in sorted(sources.items()):
        if path.is_symlink() or not path.is_file() or any(parent.is_symlink() for parent in path.parents if parent != root and root in parent.parents):
            raise ValueError(f"묶음 원본 경로가 잘못되었습니다: {name}")
        raw = path.read_bytes()
        raw.decode("utf-8", errors="strict")
        if name.endswith(".cmd"):
            raw = raw.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        contents[name] = raw
    manifest = {"bundleSchemaVersion": 1, "backendVersion": version, "apiVersion": 1,
                "minimumPython": "3.11", "minecraftVersions": ["1.21.10"], "buildSchemaVersions": [1],
                "files": {name: hashlib.sha256(raw).hexdigest() for name, raw in contents.items()}}
    contents["manifest.json"] = (json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
    output.mkdir(parents=True, exist_ok=True)
    target = output / f"mineassist-backend-{version}.zip"
    with tempfile.NamedTemporaryFile(dir=output, suffix=".zip", delete=False) as temporary:
        temporary_path = Path(temporary.name)
    try:
        with zipfile.ZipFile(temporary_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name, raw in sorted(contents.items()):
                info = zipfile.ZipInfo(f"{version}/{name}", date_time=(2026, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o100644 << 16
                archive.writestr(info, raw)
        temporary_path.replace(target)
        (output / "backend-manifest.json").write_bytes(contents["manifest.json"])
    finally:
        temporary_path.unlink(missing_ok=True)
    return target


if __name__ == "__main__":
    project = Path(__file__).resolve().parents[1]
    print(build_bundle(project, project / "build" / "distributions"))
