"""Prepare existing build outputs for GitHub's per-asset limit; never publish."""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
CHUNK = 1536 * 1024 * 1024


def digest(path: Path) -> str:
    with path.open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def prepare(date: str) -> Path:
    # Date is also used in the generated CMD's literal filenames.
    import datetime
    if datetime.date.fromisoformat(date).isoformat() != date:
        raise ValueError('Use YYYY-MM-DD')
    props = dict(line.split('=', 1) for line in (ROOT / 'gradle.properties').read_text(encoding='utf-8').splitlines()
                 if '=' in line and not line.startswith('#'))
    version = props['mod_version']
    dist = ROOT / 'build' / 'distributions'
    source = dist / f'MineAssist-{version}-Windows-x64-공유용.zip'
    out = ROOT / 'build' / 'github-release' / date
    out.mkdir(parents=True, exist_ok=False)
    name = f'MineAssist-{version}-Windows-x64-{date}.zip'
    parts = []
    with source.open('rb') as handle:
        index = 1
        while handle.tell() < source.stat().st_size:
            part = out / f'{name}.{index:03d}'
            remaining = CHUNK
            with part.open('wb') as target:
                while remaining and (block := handle.read(min(8 * 1024 * 1024, remaining))):
                    target.write(block)
                    remaining -= len(block)
            parts.append(part)
            index += 1
    whole_hash = digest(source)
    missing = '\n'.join(f'if not exist "{p.name}" goto missing' for p in parts)
    inputs = '+'.join(f'"{p.name}"' for p in parts)
    command = f'''@echo off
setlocal
cd /d "%~dp0"
{missing}
if exist "{name}" goto verify
echo Joining download parts. Please wait...
copy /b /-y {inputs} "{name}" >nul
if errorlevel 1 goto failed
:verify
echo Checking SHA-256. Please wait...
powershell.exe -NoProfile -Command "$ErrorActionPreference='Stop'; $s=[System.IO.File]::OpenRead('{name}'); try {{ $h=[BitConverter]::ToString([System.Security.Cryptography.SHA256]::Create().ComputeHash($s)).Replace('-','').ToLowerInvariant(); if ($h -ne '{whole_hash}') {{ exit 1 }} }} finally {{ $s.Dispose() }}"
if errorlevel 1 goto failed
echo Verified. Right-click {name} and choose Extract All.
echo Then open the extracted folder and run the setup EXE in the installer folder.
pause
exit /b 0
:missing
echo Download all .001 and .002 files into this folder first.
pause
exit /b 1
:failed
echo Join or verification failed. Check free space and download the parts again.
echo If a ZIP already exists, move it elsewhere before retrying.
pause
exit /b 1
'''
    (out / 'Join-MineAssist.cmd').write_bytes(command.replace('\n', '\r\n').encode('ascii'))
    for path in [ROOT / 'fabric' / 'build' / 'libs' / f'mineassist-{version}.jar',
                 dist / f'mineassist-{version}-windows-x64-setup.exe',
                 *dist.glob('mineassist-backend-*.zip')]:
        shutil.copy2(path, out / path.name)
    guide = f'''MineAssist {version} / Minecraft Java Edition 1.21.10 / 배포 {date}

[권장: 4B 모델 포함 전체 설치 묶음]
1. {name}.001, {name}.002, Join-MineAssist.cmd 세 파일을 같은 폴더에 받으세요.
2. Join-MineAssist.cmd를 더블클릭하세요. Python이나 별도 압축 프로그램은 필요하지 않습니다.
3. 생성된 {name}을 마우스 오른쪽 버튼으로 눌러 '압축 풀기'를 선택하세요.
4. 압축을 푼 폴더의 '간편 설치' 안 setup.exe를 실행하세요.
   ZIP 안에서 직접 실행하거나 설치 EXE만 다른 폴더로 옮기지 마세요.
5. Minecraft Java Edition 1.21.10과 정품 계정이 필요합니다.
   Fabric Loader와 Fabric API, 전용 Python 및 AI 연결 준비는 설치 안내에 따라 진행합니다.
   Ollama 설치와 8B 모델 다운로드에는 인터넷과 추가 저장 공간이 필요합니다.
   미세 조정 4B 모델은 전체 묶음의 'AI 모델' 폴더에 포함돼 있습니다.

합치기·압축 해제에는 다운로드 파일 외에도 수 GB의 여유 공간이 필요합니다.
전체 ZIP SHA-256: {whole_hash}

[8B를 사용할 때: 작은 설치 EXE만 받기]
mineassist-{version}-windows-x64-setup.exe를 받고 8B 모델을 선택할 수 있습니다.
4B를 선택하려면 위 전체 묶음이 필요합니다. 설치 중 추가 파일은 인터넷에서 받습니다.

[수동 설치]
mineassist-{version}.jar는 Fabric 1.21.10의 mods 폴더에 넣는 모드입니다.
Fabric Loader와 해당 버전 Fabric API가 필요합니다. AI 답변에는 백엔드와 Ollama 모델도 필요합니다.
처음 설치하는 분은 전체 묶음의 수동 설치 도우미와 사용 가이드를 이용하세요.
백엔드 ZIP과 GitHub의 Source code ZIP은 mods 폴더에 넣지 마세요.

[검증 범위와 한계]
개발 PC의 자동 검사와 설치기 검증을 기준으로 배포합니다.
깨끗한 다른 PC에서의 최초 설치 검증은 아직 남아 있습니다.
AI 답변은 틀리거나 질문과 관계없을 수 있습니다. 기존 월드를 백업하고 사용하세요.
프로젝트 및 포함 자료의 권리·출처는 전체 묶음의 NOTICE와 LICENSE 안내를 확인하세요.
'''
    (out / 'INSTALL-KO.txt').write_text(guide, encoding='utf-8')
    shutil.copy2(dist / f'MineAssist-{version}-사용 가이드.txt', out / 'USER-GUIDE-KO.txt')
    checks = [f'{digest(p)}  {p.name}' for p in sorted(out.iterdir()) if p.is_file()]
    (out / 'SHA256SUMS.txt').write_text('\n'.join(checks) + '\n', encoding='utf-8')
    if any(p.stat().st_size >= 2 * 1024**3 for p in out.iterdir()):
        raise ValueError('GitHub asset limit exceeded')
    print(out)
    return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--date', required=True)
    prepare(parser.parse_args().date)
