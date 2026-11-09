"""Build the Windows installer from the matching JAR and Backend ZIP."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
WINDOWS = ROOT / "distribution" / "windows"
OUTPUT = ROOT / "build" / "distributions"
INPUTS = ROOT / "build" / "installer-inputs"
PYTHON_URL = "https://www.python.org/ftp/python/3.14.10/python-3.14.10-embed-amd64.zip"
PYTHON_SHA256 = "90905e64a840557d8c1bc4f5b74db3d7ee85e3ffb217611cac1c7813acea4159"
FABRIC_API_SHA256 = "00328040d3125e10d417f16f8aea64af7271987e9115544bbb0be32bb3d05797"


def verified_download(url: str, digest: str) -> Path:
    target = INPUTS / url.rsplit("/", 1)[-1]
    if target.is_file() and hashlib.sha256(target.read_bytes()).hexdigest() == digest:
        return target
    with urllib.request.urlopen(url, timeout=30) as response:
        data = response.read(24 * 1024 * 1024 + 1)
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"배포 파일 SHA-256이 일치하지 않습니다: {url}")
    target.write_bytes(data)
    return target


def build_installer(jar: Path) -> Path:
    props = dict(line.split("=", 1) for line in (ROOT / "gradle.properties").read_text(encoding="utf-8").splitlines()
                 if line and not line.startswith("#"))
    profile = json.loads((WINDOWS / "fabric-profile.json").read_text(encoding="utf-8"))
    if profile["id"] != f"fabric-loader-{props['loader_version']}-{props['minecraft_version']}":
        raise ValueError("Fabric 프로필을 현재 Minecraft와 Fabric Loader 버전에 맞춰 갱신하세요.")
    profile["id"] = "mineassist-" + profile["id"]

    INPUTS.mkdir(parents=True, exist_ok=True)
    python_zip = verified_download(PYTHON_URL, PYTHON_SHA256)
    api_version = props["fabric_api_version"]
    api = verified_download(
        f"https://maven.fabricmc.net/net/fabricmc/fabric-api/fabric-api/{api_version}/fabric-api-{api_version}.jar",
        FABRIC_API_SHA256,
    )
    runtime_hashes = json.loads((WINDOWS / "runtime-sha256.json").read_text(encoding="utf-8"))
    with zipfile.ZipFile(jar) as mod:
        manifest = mod.read("mineassist/backend-manifest.json")
        if json.loads(mod.read("mineassist/runtime-sha256.json")) != runtime_hashes:
            raise ValueError("JAR의 Python 검사 정보가 배포 묶음과 일치하지 않습니다.")
    backend_version = json.loads(manifest)["backendVersion"]
    backend_zip = OUTPUT / f"mineassist-backend-{backend_version}.zip"

    csc = Path(os.environ["WINDIR"]) / "Microsoft.NET" / "Framework64" / "v4.0.30319" / "csc.exe"
    target = OUTPUT / f"mineassist-{props['mod_version']}-windows-x64-setup.exe"
    with tempfile.TemporaryDirectory(dir=OUTPUT) as folder:
        payload = Path(folder) / "payload.zip"
        with zipfile.ZipFile(payload, "w", zipfile.ZIP_DEFLATED) as archive, \
                zipfile.ZipFile(backend_zip) as backend, zipfile.ZipFile(python_zip) as runtime:
            if backend.read(f"{backend_version}/manifest.json") != manifest:
                raise ValueError("JAR와 Backend ZIP은 같은 빌드에서 만들어야 합니다.")
            for name in backend.namelist():
                archive.writestr("game/mineassist/backend/" + name, backend.read(name))
            if set(runtime.namelist()) != set(runtime_hashes):
                raise ValueError("Python 실행 환경의 파일 목록이 일치하지 않습니다.")
            for name, expected in runtime_hashes.items():
                data = runtime.read(name)
                if hashlib.sha256(data).hexdigest() != expected:
                    raise ValueError(f"Python 파일 SHA-256이 일치하지 않습니다: {name}")
                archive.writestr(f"game/mineassist/backend/{backend_version}/runtime/{name}", data)
            archive.writestr("version.json", json.dumps(profile, separators=(",", ":")))
            archive.write(jar, "game/mods/MineAssist.jar")
            archive.write(api, "game/mods/Fabric-API.jar")

        executable = Path(folder) / target.name
        compile_setup = [str(csc), "/nologo", "/warnaserror+", "/platform:x64", "/codepage:65001", "/utf8output",
                         "/reference:System.Windows.Forms.dll", "/reference:System.IO.Compression.dll",
                         "/reference:System.Web.Extensions.dll", f"/resource:{payload},MineAssist.Payload"]
        source = str(WINDOWS / "Installer.cs")
        subprocess.run([*compile_setup, "/target:winexe", f"/out:{executable}", source], check=True)
        verification = Path(folder) / "verify-installer.exe"
        subprocess.run([*compile_setup, "/target:exe", "/main:InstallerTest", f"/out:{verification}", source,
                        str(WINDOWS / "InstallerTest.cs")], check=True)
        subprocess.run([str(verification), folder], check=True, timeout=60)
        executable.replace(target)
    return target


if __name__ == "__main__":
    print(build_installer(Path(sys.argv[1]).resolve(strict=True)))
