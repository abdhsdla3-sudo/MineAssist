# 설치와 첫 실행

**Minecraft Java Edition 1.21.10 / Windows 10·11 x64** 기준입니다. Bedrock Edition과 다른 1.21.x 버전은 지원을 확인하지 않았습니다.

## 1. 준비하기

- Minecraft Java Edition을 이용할 수 있는 Microsoft 계정과 [공식 Minecraft Launcher](https://www.minecraft.net/download)를 준비합니다.
- 런처에 로그인해 Java Edition 화면을 한 번 연 뒤 게임과 런처를 닫습니다.
- 인터넷 연결과 약 15~20GB의 여유 공간을 준비합니다. 선택 모델과 기존 설치 여부에 따라 필요한 용량은 달라집니다.

간편 설치에는 전용 Python이 포함돼 있어 Python을 따로 설치할 필요가 없습니다.

## 2. 설치 파일 받기

[최신 Release의 Assets](https://github.com/abdhsdla3-sudo/MineAssist/releases/latest)에서 원하는 방법을 선택하세요. GitHub의 `Source code` ZIP은 설치 파일이 아닙니다.

### 권장: 4B 모델 포함 전체 묶음

다음 세 파일을 **같은 폴더**에 받습니다.

1. `MineAssist-0.28.3-Windows-x64-2026-12-07.zip.001`
2. `MineAssist-0.28.3-Windows-x64-2026-12-07.zip.002`
3. `Join-MineAssist.cmd`

`Join-MineAssist.cmd`를 더블클릭하면 두 파일을 ZIP으로 합치고 파일 검사를 합니다. 생성된 ZIP을 **모두 압축 해제**한 뒤 `간편 설치` 폴더의 `mineassist-0.28.3-windows-x64-setup.exe`를 실행하세요. ZIP 안에서 직접 실행하거나 설치 EXE만 다른 폴더로 옮기지 마세요.

### 8B만 사용할 때

Release의 `mineassist-0.28.3-windows-x64-setup.exe`만 받아 실행할 수도 있습니다. AI 설정에서 8B를 선택하면 미설치 모델을 내려받습니다. 4B를 선택하려면 위 전체 묶음의 모델 파일이 필요합니다.

## 3. 설치와 AI 설정

설치 안내를 진행하면 Fabric Loader·Fabric API·MineAssist·백엔드와 전용 Python을 준비합니다. AI 설정에서도 진행을 선택해 Ollama와 사용할 모델을 준비하고, 실제 답변 생성 검사가 끝날 때까지 기다리세요.

| 모델 | 선택 기준 |
| --- | --- |
| Qwen3 8B | 설치기가 PC 사양을 확인해 권장하며, 모델이 없으면 약 5.2GB를 다운로드합니다. |
| MineAssist 미세 조정 4B | 메모리 부담이 적은 선택지입니다. 전체 묶음에 약 2.5GB의 모델 파일이 포함돼 있습니다. |

Ollama가 없으면 앱 설치도 필요합니다. AI 설정을 건너뛰었다면 설치된 `mineassist\backend\0.19.2` 폴더의 `AI 연결 설정.cmd`로 나중에 진행할 수 있습니다.

## 4. 게임에서 질문하기

공식 런처에서 **MineAssist 1.21.10**을 선택해 실행하고 싱글플레이 월드에 들어갑니다. `K`를 눌러 질문하거나 채팅에 입력하세요.

```text
/ai 지금 동굴에 들어가도 될까?
/ai 레버를 켰는데 왜 램프가 안 켜져?
/ai status
```

회로를 물어볼 때는 해당 회로를 바라보세요. `/ai status`에서 백엔드 연결과 모델 상태를 확인할 수 있습니다. 레드스톤 학습은 K 창의 `레드스톤 학습 안내`에서 시작합니다.

간편 설치는 `%LOCALAPPDATA%\MineAssist\Minecraft`에 별도 게임 폴더를 사용합니다. 기존 월드와 설정은 평소 사용하던 런처 프로필에 남아 있습니다.

## 수동 설치·문제 해결

- 기존 게임에 직접 적용하려면 전체 묶음의 수동 설치 도우미와 `사용 가이드.txt`를 확인하세요. 실행용 JAR와 Fabric API는 해당 인스턴스의 `mods` 폴더에 넣습니다. 백엔드 ZIP이나 `-sources.jar`는 넣지 않습니다.
- 백엔드 연결 성공과 AI 답변 생성 성공은 별개입니다. 연결 문제가 있으면 `/ai status`의 표시와 오류 문구를 함께 확인하세요.
- [설치·명령 상세 안내](docs/reference/INSTALLATION_DETAILS.md) · [배포 사용 가이드](distribution/사용%20가이드.txt) · [문제 제보](https://github.com/abdhsdla3-sudo/MineAssist/issues)
