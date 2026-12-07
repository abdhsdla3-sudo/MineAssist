"""Build the Windows installer from the matching JAR and Backend ZIP."""
from __future__ import annotations

import hashlib
import json
import os
import re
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


def verified_download(url: str, digest: str, algorithm: str = "sha256") -> Path:
    target = INPUTS / (digest[:12] + "-" + url.rsplit("/", 1)[-1])
    if target.is_file() and hashlib.new(algorithm, target.read_bytes()).hexdigest() == digest:
        return target
    with urllib.request.urlopen(url, timeout=30) as response:
        data = response.read(24 * 1024 * 1024 + 1)
    if hashlib.new(algorithm, data).hexdigest() != digest:
        raise ValueError(f"배포 파일 체크섬이 일치하지 않습니다: {url}")
    target.write_bytes(data)
    return target


# The fine-tuned 4B (docs/knowledge/MODEL_SIZE_2026-12-06.md) is built locally (tools/finetuning/README.md) and is
# not in the Ollama library, so the shared ZIP carries its GGUF. MINEASSIST_TUNED_MODEL overrides the path.
TUNED_MODEL_DEFAULT = Path("D:/AI/MineAssistTraining/qwen3-4b/gguf/pick-v4-4b-q4_K_M.gguf")


def verified_tuned_model(settings: dict) -> Path:
    path = Path(os.environ.get("MINEASSIST_TUNED_MODEL", TUNED_MODEL_DEFAULT))
    tuned = settings["tunedModel"]
    if not path.is_file() or path.stat().st_size != tuned["bytes"]:
        raise ValueError(f"MineAssist 4B 모델 파일이 없거나 크기가 다릅니다: {path} (MINEASSIST_TUNED_MODEL로 지정)")
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != tuned["sha256"]:
            raise ValueError(f"MineAssist 4B 모델 파일의 SHA-256이 ai-setup.json과 다릅니다: {path}")
    return path


def build_installer(jar: Path) -> Path:
    props = dict(line.split("=", 1) for line in (ROOT / "gradle.properties").read_text(encoding="utf-8").splitlines()
                 if line and not line.startswith("#"))
    profile = json.loads((WINDOWS / "fabric-profile.json").read_text(encoding="utf-8"))
    if profile["id"] != f"fabric-loader-{props['loader_version']}-{props['minecraft_version']}":
        raise ValueError("Fabric 프로필을 현재 Minecraft와 Fabric Loader 버전에 맞춰 갱신하세요.")
    profile["id"] = "mineassist-" + profile["id"]

    INPUTS.mkdir(parents=True, exist_ok=True)
    libraries = {}
    for library in profile["libraries"]:
        group, name, version = library["name"].split(":")
        relative = f"{group.replace('.', '/')}/{name}/{version}/{name}-{version}.jar"
        artifact = verified_download(library["url"] + relative, library["sha256"])
        libraries[relative] = artifact
        library["downloads"] = {"artifact": {"path": relative, "url": library["url"] + relative,
            "sha1": hashlib.sha1(artifact.read_bytes()).hexdigest(), "size": artifact.stat().st_size}}
    minecraft = json.loads((WINDOWS / "minecraft-version.json").read_text(encoding="utf-8"))
    if minecraft["id"] != props["minecraft_version"]:
        raise ValueError("Minecraft 배포 정보와 프로젝트 버전이 다릅니다.")
    vanilla = verified_download(minecraft["url"], minecraft["sha1"], "sha1")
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
    korean_patch = json.loads((ROOT / "distribution/korean-chat-patch.json").read_text(encoding="utf-8"))
    if korean_patch["minecraftVersion"] != props["minecraft_version"]:
        raise ValueError("한글 입력 모드의 게임 버전이 다릅니다.")
    korean_jar = verified_download(korean_patch["url"], korean_patch["sha512"], "sha512")
    korean_source = verified_download(korean_patch["sourceUrl"], korean_patch["sourceSha256"])
    with zipfile.ZipFile(korean_jar) as dependency:
        metadata = json.loads(dependency.read("fabric.mod.json"))
        if metadata["id"] != korean_patch["modId"] or metadata["version"] != korean_patch["version"]:
            raise ValueError("한글 입력 모드 정보가 고정된 배포본과 다릅니다.")
        korean_license = dependency.read("LICENSE_Korean Patch")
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
            archive.write(vanilla, f"launcher/versions/{minecraft['id']}/{minecraft['id']}.json")
            for name, library in libraries.items():
                archive.write(library, "launcher/libraries/" + name)
            archive.write(jar, "game/mods/MineAssist.jar")
            archive.write(api, "game/mods/Fabric-API.jar")
            archive.write(korean_jar, "game/mods/" + korean_patch["filename"])
            archive.writestr("game/mineassist/licenses/KoreanChatPatch/LICENSE.txt", korean_license)
            archive.write(korean_source, "game/mineassist/licenses/KoreanChatPatch/corresponding-source.zip")
            archive.writestr("game/mineassist/licenses/KoreanChatPatch/source.json", json.dumps(korean_patch, ensure_ascii=False, indent=2))

        ai_payload = Path(folder) / "ai-backend.zip"
        with zipfile.ZipFile(payload) as source, zipfile.ZipFile(ai_payload, "w", zipfile.ZIP_DEFLATED) as archive:
            for name in source.namelist():
                if name.startswith("game/mineassist/backend/"):
                    archive.writestr(name[5:], source.read(name))
        mod_hash = Path(folder) / "mod-sha256.txt"
        mod_hash.write_text(hashlib.sha256(jar.read_bytes()).hexdigest(), encoding="utf-8")
        compile_ai = [str(csc), "/nologo", "/warnaserror+", "/platform:x64", "/codepage:65001", "/utf8output",
                      "/reference:System.Windows.Forms.dll", "/reference:System.IO.Compression.dll",
                      "/reference:System.Web.Extensions.dll", f"/resource:{ai_payload},MineAssist.AIBackend",
                      f"/resource:{mod_hash},MineAssist.ModHash"]
        if re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", backend_version) is None:
            raise ValueError("Backend 버전 형식이 잘못되었습니다.")
        # Generated so the C# sources never hardcode the Backend folder version.
        version_source = Path(folder) / "BackendInfo.cs"
        version_source.write_text(
            "internal static class BackendInfo\n{\n    public const string Version = \"" + backend_version + "\";\n}\n", encoding="utf-8")
        version_source = str(version_source)
        ai_source = str(WINDOWS / "AISetupLauncher.cs")
        installer_source = str(WINDOWS / "Installer.cs")
        ai_helper = Path(folder) / f"mineassist-{props['mod_version']}-windows-x64-ai-setup.exe"
        subprocess.run([*compile_ai, "/target:winexe", "/main:AISetupLauncher", f"/out:{ai_helper}", ai_source, installer_source, version_source], check=True)
        verify_ai = Path(folder) / "verify-ai-helper.exe"
        subprocess.run([*compile_ai, "/target:exe", "/main:AISetupLauncherTest", f"/out:{verify_ai}",
                        f"/resource:{jar},MineAssist.TestJar", ai_source, installer_source, version_source, str(WINDOWS / "AISetupLauncherTest.cs")], check=True)
        subprocess.run([str(verify_ai), folder], check=True, timeout=60)
        ai_target = OUTPUT / ai_helper.name
        ai_helper.replace(ai_target)
        with zipfile.ZipFile(payload, "a", zipfile.ZIP_DEFLATED) as archive:
            archive.write(ai_target, "game/MineAssist-AI설치및복구.exe")

        removal = Path(folder) / "removal.json"
        with zipfile.ZipFile(payload) as archive:
            files = {name[5:]: hashlib.sha256(archive.read(name)).hexdigest() for name in archive.namelist()
                     if name.startswith(("game/mineassist/backend/", "game/mineassist/licenses/KoreanChatPatch/"))
                     or name in {"game/mods/MineAssist.jar", "game/MineAssist-AI설치및복구.exe", "game/mods/" + korean_patch["filename"]}}
        ai_settings = json.loads((ROOT / "distribution" / "ai-setup.json").read_text(encoding="utf-8"))
        tuned_model = verified_tuned_model(ai_settings)
        files["mineassist/downloads/OllamaSetup.exe"] = ai_settings["installerSha256"]
        files["mineassist/models/" + ai_settings["tunedModel"]["file"]] = ai_settings["tunedModel"]["sha256"]
        removal.write_text(json.dumps({"files": files, "runtime": runtime_hashes}, ensure_ascii=False), encoding="utf-8")
        uninstaller = Path(folder) / f"mineassist-{props['mod_version']}-windows-x64-uninstall.exe"
        compile_removal = [str(csc), "/nologo", "/warnaserror+", "/platform:x64", "/codepage:65001", "/utf8output",
                           "/reference:System.Windows.Forms.dll", "/reference:System.IO.Compression.dll",
                           "/reference:System.Web.Extensions.dll", "/reference:System.Management.dll",
                           f"/resource:{removal},MineAssist.Removal"]
        removal_source = str(WINDOWS / "Uninstaller.cs")
        subprocess.run([*compile_removal, "/target:winexe", f"/out:{uninstaller}", removal_source], check=True)
        with zipfile.ZipFile(payload, "a", zipfile.ZIP_DEFLATED) as archive:
            archive.write(uninstaller, "game/MineAssist-간편삭제.exe")
        verify_removal = Path(folder) / "verify-uninstaller.exe"
        subprocess.run([*compile_removal, "/reference:System.IO.Compression.FileSystem.dll", "/target:exe",
                        "/main:UninstallerTest", f"/out:{verify_removal}", f"/resource:{payload},MineAssist.Payload",
                        removal_source, str(WINDOWS / "UninstallerTest.cs"), str(WINDOWS / "Installer.cs"), version_source], check=True)
        subprocess.run([str(verify_removal), folder], check=True, timeout=60)
        removal_target = OUTPUT / uninstaller.name
        uninstaller.replace(removal_target)

        executable = Path(folder) / target.name
        compile_setup = [str(csc), "/nologo", "/warnaserror+", "/platform:x64", "/codepage:65001", "/utf8output",
                         "/reference:System.Windows.Forms.dll", "/reference:System.IO.Compression.dll",
                         "/reference:System.Web.Extensions.dll", f"/resource:{payload},MineAssist.Payload"]
        source = str(WINDOWS / "Installer.cs")
        subprocess.run([*compile_setup, "/target:winexe", f"/out:{executable}", source, version_source], check=True)
        verification = Path(folder) / "verify-installer.exe"
        subprocess.run([*compile_setup, "/target:exe", "/main:InstallerTest", f"/out:{verification}", source, version_source,
                        str(WINDOWS / "InstallerTest.cs")], check=True)
        subprocess.run([str(verification), folder], check=True, timeout=60)
        executable.replace(target)
        guide = (ROOT / "distribution" / "사용 가이드.txt").read_text(encoding="utf-8")
        if "\ufffd" in guide or any(ord(character) < 32 and character not in "\n\t" for character in guide):
            raise ValueError("공유 가이드의 한국어 인코딩을 확인하세요.")
        guide_bytes = guide.replace("\n", "\r\n").encode("utf-8-sig")
        prefix = f"MineAssist-{props['mod_version']}-공유용/"
        share = OUTPUT / f"MineAssist-{props['mod_version']}-Windows-x64-공유용.zip"
        with zipfile.ZipFile(share, "w", zipfile.ZIP_DEFLATED) as archive, zipfile.ZipFile(payload) as contents:
            archive.writestr(prefix + "사용 가이드.txt", guide_bytes)
            archive.write(target, prefix + "간편 설치/" + target.name)
            archive.write(removal_target, prefix + "간편 삭제/" + removal_target.name)
            for name in contents.namelist():
                if name.startswith("game/"):
                    archive.writestr(prefix + "수동 설치/" + name[5:], contents.read(name))
            # Stored, not deflated: quantized weights barely compress. Installers look for it at ..\AI 모델\.
            archive.write(tuned_model, prefix + "AI 모델/" + ai_settings["tunedModel"]["file"], compress_type=zipfile.ZIP_STORED)
            archive.writestr(prefix + "AI 모델/LICENSE.txt", (ROOT / "distribution" / "qwen3-4b-pick-LICENSE.txt").read_text(encoding="utf-8"))
        with zipfile.ZipFile(share) as archive:
            if archive.testzip() is not None or archive.read(prefix + "사용 가이드.txt") != guide_bytes:
                raise ValueError("공유 ZIP 검사를 통과하지 못했습니다.")
        (OUTPUT / f"MineAssist-{props['mod_version']}-사용 가이드.txt").write_bytes(guide_bytes)
        print(share)
    return target


if __name__ == "__main__":
    print(build_installer(Path(sys.argv[1]).resolve(strict=True)))
