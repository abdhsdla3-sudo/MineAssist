# MineAssist Backend 설치 묶음

Windows Python 3.11 이상과 MineAssist 모드 JAR가 별도로 필요합니다. Python·Ollama·모델을 설치하거나 다운로드하지 않습니다. 건설 기능은 catalog 관리 API만 제공하며 게임 내 단계별 건설 명령은 아직 없습니다.

위 조건은 기본 Backend ZIP의 실행 조건입니다. Windows x64 공유 묶음과 간편 설치기는 전용 Python을 포함합니다. 설치 중 AI 설정을 선택하거나 `AI 연결 설정.cmd`를 실행하면 공식 Ollama 앱과 선택 모델도 준비할 수 있습니다. 앱 설치 프로그램은 고정 버전의 SHA-256과 크기를 확인한 뒤 실행하며 실제 모델 답변 검사 후 게임 폴더의 `config\mineassist.json`에 `ollamaModel`을 저장합니다. 게임·Backend를 종료하고 설정한 다음 다시 실행하세요. `AI 연결 설정.cmd --check`는 설치나 생성 없이 상태만 확인합니다.

신뢰하는 프로젝트 배포 경로에서 받은 ZIP만 사용하세요. manifest의 SHA-256은 파일 손상 검사이며 배포자 신원을 인증하지 않습니다. 출처를 모르는 bundle.py나 CMD는 실행하지 마세요.

## 설치와 실행

ZIP의 버전 폴더 전체를 게임 설치 폴더의 `mineassist\backend\` 아래에 압축 해제합니다. 실제 구조는 `mineassist\backend\0.19.2\manifest.json`, `backend\mineassist_backend`, `knowledge`입니다. Backend ZIP을 mods 폴더에 넣지 않습니다. 모드 JAR만 mods에 넣습니다.

동일한 빌드에서 생성된 모드 JAR와 Backend ZIP을 함께 사용합니다. 버전 문자열이 같아도 파일 구성이 다르면 자동 실행이 차단됩니다. 모드는 자신에게 포함된 manifest와 설치 파일을 비교한 뒤 실행합니다. 설정이 없으면 Windows 싱글플레이를 시작할 때 정상 기존 서버를 재사용하거나 설치한 묶음을 비동기로 시작합니다. 묶음이 없으면 K 창에서 설치 필요 상태를 표시하며 게임을 계속할 수 있습니다.

수동 실행이 필요하면 설치한 버전 폴더에서 CMD를 열어 실행합니다.

```bat
start-backend.cmd --check
start-backend.cmd
```

검사 실패 시 실행을 중단합니다. 정상 수동 실행한 창은 유지하고 종료할 때 Ctrl+C를 누릅니다. 기본 주소는 `http://127.0.0.1:8765`이며 이미 정상 Backend가 실행 중이면 그 서버를 사용하고 새 창을 실행하지 않습니다. 포트 충돌로 다른 프로그램을 종료하지 마세요.

모드가 자동 실행한 Backend만 client lease를 사용합니다. 게임 창들이 모두 사용을 중단하고 분석 작업도 끝난 뒤 60초 유휴 시간이 지나면 스스로 종료합니다. 비정상 종료한 창의 lease는 30초 뒤 만료되므로 종료에 최대 약 90초 이상 걸릴 수 있습니다. 수동으로 실행한 Backend와 Ollama 프로세스는 모드가 종료하지 않습니다. 원격 멀티플레이 접속 시 자동 실행하지 않습니다.

자동 실행을 끄거나 설치 위치를 명시하려면 게임 폴더의 `config\mineassist.json`에 UTF-8 JSON을 작성합니다. 상대 경로나 네트워크 경로는 실행 위치로 사용하지 않습니다. 다음은 자동 실행을 끄는 예시입니다.

```json
{"autoStartBackend": false}
```

별도 로컬 위치는 `backendDirectory`에 절대 경로를 지정합니다. Windows 역슬래시는 JSON에서 `\\`로 적습니다. 설정을 바꿨으면 게임을 다시 시작합니다. K 창의 재시도는 싱글플레이에서만 동작합니다.

선택한 로컬 Ollama를 사용하려면 `start-ai-backend.cmd`를 실행할 수 있습니다. 같은 모델을 미리 직접 설치해 두어야 하며 기존 Backend와 동시에 같은 포트를 사용하지 않습니다. 또는 같은 CMD에서 다음 설정 후 실행합니다.

```bat
set "MINEASSIST_LLM_PROVIDER=ollama"
set "MINEASSIST_LLM_MODEL=qwen3:8b-q4_K_M"
start-backend.cmd
```

## 업데이트와 복구

실행 중 파일을 덮어쓰지 않습니다. 새 버전은 별도 버전 폴더에 설치하고 `--check` 성공 후 사용합니다. 이전 폴더는 보존합니다. 실패하면 새 창을 종료하고 이전 버전의 CMD를 다시 실행합니다. 같은 버전의 재설치가 필요하면 실행을 종료한 뒤 기존 폴더를 백업하고 깨끗한 폴더에 압축 해제하세요. 손상 파일을 manifest에서 제외해서 검사를 우회하지 마세요.

개발 저장소·Gradle 캐시·개인 월드에 접근할 필요가 없습니다. manifest의 건설 스키마 1과 health의 build.catalog.v1 capability는 catalog 조회/해석 계약이며 전체 건설 기능의 완성을 의미하지 않습니다. 검증 완료 설계는 현재 0개입니다.

새 AI 설정은 PC의 그래픽 메모리가 8GB 이상이면 8B, 그보다 작으면 4B를 권장 모델로 미리 선택합니다. 그래픽 메모리를 읽지 못하면 RAM 16GB 이상일 때 8B를 권장합니다. 두 모델 모두 선택할 수 있습니다. 기준은 [로컬 모델 비교](../docs/knowledge/MODEL_COMPARISON_2026-11-20.md)의 측정값(8B 6.3GB, 4B 3.9GB)입니다. 모델 가중치는 ZIP에 포함하지 않고 설치 시 다운로드합니다. 이미 4B를 저장한 사용자는 AI 설치 도우미에서 8B를 선택해야 변경됩니다.
