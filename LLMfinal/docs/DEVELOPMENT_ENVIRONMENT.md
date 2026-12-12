# 개발 환경과 실행 방법 (최종 제출 기준, 2026-12-09)

이 문서만 보고 새 PC에서 MineAssist를 빌드·테스트·실행하고, 4B 미세 조정 모델을 다시 만들 수 있도록 정리했다.
명령의 `C:\Projects\MineAssist`는 저장소를 내려받은 실제 경로로 바꾼다.

## 1. 구성 요약

| 구성 | 위치 | 언어·도구 |
| --- | --- | --- |
| 게임 모드 | `fabric/` | Java 21, Fabric Loom, Gradle |
| AI Backend | `backend/mineassist_backend/` | Python 표준 라이브러리만 사용 (추가 패키지 없음) |
| 지식(RAG) | `knowledge/`, `sources/` | UTF-8 JSON |
| 설치기·삭제기·AI 설치 도우미 | `distribution/` | C# (.NET Framework 4.x `csc`), Python |
| 빌드·평가·지식 수집 스크립트 | `tools/` | Python |
| 미세 조정(QLoRA) | `tools/finetuning/`, `training/` | Python, PyTorch, Transformers, PEFT, bitsandbytes, llama.cpp |
| 문서 | `docs/` | Markdown |

## 2. 사용한 버전

### 게임과 모드

| 항목 | 버전 |
| --- | --- |
| Minecraft Java Edition | 1.21.10 |
| Fabric Loader | 0.17.3 |
| Fabric API | 0.136.0+1.21.10 |
| Fabric Loom | 1.17.20 |
| Gradle (wrapper) | 9.5.1 (`gradlew.bat`가 자동으로 받음) |
| JDK | 21 (toolchain 21, `options.release = 21`). 개발 PC에는 JDK 25도 있으나 빌드 대상은 21 |
| MineAssist 모드 / Backend | 0.28.3 / 0.19.2 |

### AI 실행

| 항목 | 버전·값 |
| --- | --- |
| Python (Backend 실행) | 3.11 이상. 배포 묶음은 내장 Python 3.14.10 사용, 개발 PC는 3.13 |
| Ollama | 0.40.x (개발 PC 0.40.21) |
| 채팅 모델 (권장, 그래픽 메모리 7.5GB 이상) | `qwen3:8b-q4_K_M` (파일 5.2GB, GPU 메모리 약 6.3GB) |
| 채팅 모델 (가벼운 선택) | `mineassist-qwen3-4b:pick-v4-q4_K_M` — Qwen3-4B-Instruct-2507을 직접 QLoRA로 미세 조정한 모델 (파일 2.5GB, GPU 메모리 약 3.9GB) |
| 생성 설정 | temperature 0, 문맥 8,192, 최대 출력 1,024, `truncate: false`, 생각 모드 끔 |

### 미세 조정 (선택, 모델을 다시 만들 때만)

| 항목 | 버전 |
| --- | --- |
| GPU | NVIDIA RTX 4070 SUPER 12GB (개발에 사용) |
| PyTorch | 2.6.0+cu118 |
| transformers / peft / accelerate / bitsandbytes | 4.57.3 / 0.17.1 / 1.10.1 / 0.48.2 (`tools/finetuning/requirements.txt`) |
| 기반 모델 | `Qwen/Qwen3-4B-Instruct-2507` (Apache 2.0) |
| GGUF 변환·양자화 | llama.cpp `convert_hf_to_gguf.py`, `llama-quantize` (Visual Studio 2026 MSVC + CMake로 빌드) |

학습용 패키지는 게임 Backend에 설치하지 않는다. 별도 가상 환경에서만 쓴다.

## 3. 빌드와 테스트

Windows 명령 프롬프트(CMD)에서 실행한다. 첫 빌드는 Minecraft·Fabric 의존성을 내려받으므로 인터넷이 필요하다.

```bat
cd /d "C:\Projects\MineAssist"
verify-project.cmd
```

`verify-project.cmd`는 Python·Backend 설정을 확인한 뒤 `gradlew.bat check build`를 실행한다. 직접 실행하려면 다음과 같다.

```bat
gradlew.bat clean check build --no-daemon --console=plain
```

- `check` = Backend Python 단위 테스트(`backendTest`) + Java 테스트 + 배포 JAR 검사
- 결과 JAR: `fabric\build\libs\mineassist-0.28.3.jar`
- Backend 테스트만: `cd backend` 후 `py -3 -m unittest discover -v`

실제 게임을 띄워 검사하는 테스트(선택):

```bat
gradlew.bat -PclientGameTests :fabric:runClientGameTest --no-daemon --console=plain
```

## 4. 개발 중 실행

1. Ollama를 설치하고 모델을 받는다: `ollama pull qwen3:8b-q4_K_M`
2. AI Backend를 켠다: 프로젝트 폴더의 `start-ai-backend.cmd` (AI 없이 규칙·지식 답변만 쓰려면 `start-backend.cmd`)
3. 개발 클라이언트를 켠다: `gradlew.bat :fabric:runClient --no-daemon --console=plain`
4. 월드에서 `/ai status`로 연결을 확인하고, `K` 키 또는 `/ai <질문>`으로 질문한다. 회로 질문은 회로를 바라보고 그대로 물으면 주변 부품 배치를 읽어 답한다(예: "레버를 켰는데 왜 램프가 안 켜져?"). 실제 플레이 기록을 남기려면 `start-ai-backend.cmd` 대신 `start-play-log.cmd`를 쓴다.

Backend 주소는 `http://127.0.0.1:8765`, Ollama는 `http://127.0.0.1:11434`로 모두 이 PC 안에서만 통신한다.

## 5. 배포 파일 만들기

```bat
gradlew.bat windowsInstaller --no-daemon --console=plain
```

- 결과: `build\distributions\`에 간편 설치 EXE와 공유 ZIP(`MineAssist-0.28.3-Windows-x64-공유용.zip`)
- 공유 ZIP에는 모드 JAR, Backend, 내장 Python, Fabric Loader 라이브러리, 한국어 사용 가이드, `AI 모델\` 폴더의 미세 조정 4B GGUF가 들어간다.
- 미세 조정 GGUF 위치는 환경 변수 `MINEASSIST_TUNED_MODEL`로 지정한다. 파일이 없으면 빌드가 멈춘다(크기와 SHA-256을 `distribution/ai-setup.json`과 비교).
- GitHub Release용 분할 파일은 `tools/build_github_release.py`로 만든다(Release 파일 하나당 2GB 제한).

## 6. 사용자 설치 (실행물)

1. 공유 ZIP을 풀고 `간편 설치\mineassist-0.28.3-windows-x64-setup.exe`를 실행한다. (Release에서 받은 경우 `.001`/`.002`를 `Join-MineAssist.cmd`로 먼저 합친다.)
2. 설치기가 그래픽 메모리를 읽어 8B 또는 4B를 권장한다. 둘 중 하나를 고르면 Ollama와 모델을 준비하고 실제 생성 검사를 한 뒤 설정을 저장한다.
3. Minecraft 런처에서 Fabric 1.21.10 프로필로 실행한다.

자세한 순서는 `distribution/사용 가이드.txt`와 `GETTING_STARTED.md`에 있다.

## 7. 4B 미세 조정 모델 다시 만들기

저장소 루트의 Windows CMD에서 실행한다. 아래 작업 공간 `D:\AI\MineAssistTraining`은 사용 가능한 경로로 바꾸되, 다운로드와 학습에서 같은 `qwen3-4b` 폴더를 사용한다.
GPU 학습은 CUDA와 BF16을 지원하는 GPU가 필요하다. 아래는 원래 실험의 PyTorch 2.6.0+cu118 환경을 준비하는 예이며 CPU만으로는 학습 스크립트를 실행할 수 없다.

```bat
rem 0) 학습 전용 환경. Backend 실행 환경과 분리한다.
py -3 -m venv D:\AI\MineAssistTraining\venv
D:\AI\MineAssistTraining\venv\Scripts\python.exe -m pip install torch==2.6.0 --index-url https://download.pytorch.org/whl/cu118
D:\AI\MineAssistTraining\venv\Scripts\python.exe -m pip install -r tools\finetuning\requirements.txt

rem 1) 저장된 고정 데이터 검사. 재현할 때 데이터 생성기를 다시 실행하지 않는다.
py -3 -X utf8 tools\finetuning\validate_dataset.py --dataset training\pick-v4

rem 2) 원래 실험 기록의 4B 리비전 다운로드. 학습과 같은 작업 공간을 쓴다.
D:\AI\MineAssistTraining\venv\Scripts\python.exe -X utf8 tools\finetuning\download_model.py --model Qwen/Qwen3-4B-Instruct-2507 --revision cdbee75f17c01a7cc42f958dc650907174af0554 --workspace D:\AI\MineAssistTraining\qwen3-4b

rem 3) QLoRA 학습과 병합. 기존 run 폴더가 있으면 새 이름을 사용한다.
D:\AI\MineAssistTraining\venv\Scripts\python.exe -X utf8 tools\finetuning\run_pick.py --workspace D:\AI\MineAssistTraining\qwen3-4b --run-name pick-v4-reproduced --dataset training\pick-v4
```

학습 데이터는 457개, 개발 검증 데이터는 43개다. NF4, LoRA r8/alpha16, 최대 길이 4,096, 3에폭 중 개발 손실이 가장 낮은 어댑터를 사용한다. 병합만 다시 할 때는 같은 run 이름에 `--merge-only`를 붙인다.
새 자료를 만들 때만 `build_pick_dataset.py`를 사용하며, `--out`에 기존 `training/pick-v4` 대신 새 폴더를 지정한다. 교사 모델 추론으로 자료를 다시 만들면 고정 학습 자료와 달라질 수 있다.

### GGUF 변환과 재학습 모델 등록

별도로 준비한 llama.cpp의 `convert_hf_to_gguf.py`와 빌드된 `llama-quantize.exe`가 필요하다. 원래 작업 기록은 [인수인계 문서](CODEX_HANDOFF_2026-12-06.md)에 있다. 원래 변환 도구의 정확한 커밋과 학습 환경 전체가 확보된 것은 아니므로, 재학습 GGUF가 배포 파일과 바이트 단위로 같다고 보장하지 않는다.

```bat
rem 경로는 실제 llama.cpp 설치 위치에 맞춘다. 변환기가 요구하는 Python 패키지도 해당 환경에 설치한다.
set LLAMA_CPP=D:\AI\llama.cpp-src
set LLAMA_QUANTIZE=D:\AI\llama.cpp-build\bin\Release\llama-quantize.exe
D:\AI\MineAssistTraining\venv\Scripts\python.exe %LLAMA_CPP%\convert_hf_to_gguf.py D:\AI\MineAssistTraining\qwen3-4b\runs\pick-v4-reproduced\merged --outtype f16 --outfile D:\AI\MineAssistTraining\qwen3-4b\reproduced-f16.gguf
%LLAMA_QUANTIZE% D:\AI\MineAssistTraining\qwen3-4b\reproduced-f16.gguf D:\AI\MineAssistTraining\qwen3-4b\reproduced-q4_K_M.gguf Q4_K_M
```

`distribution/qwen3-4b-pick.Modelfile`을 복사하고 맨 위에 다음 한 줄을 추가한다.

```text
FROM D:/AI/MineAssistTraining/qwen3-4b/reproduced-q4_K_M.gguf
```

복사한 파일을 `D:\AI\MineAssistTraining\qwen3-4b\Modelfile`로 저장한 뒤 등록한다.

```bat
ollama create mineassist-qwen3-4b:reproduced -f D:\AI\MineAssistTraining\qwen3-4b\Modelfile
```

재학습 모델을 사용할 때는 Backend의 `MINEASSIST_LLM_MODEL`에 등록명을 지정한다. `distribution/ai-setup.py`는 기존 배포용 GGUF와 같은 크기·SHA-256을 요구하므로 재학습한 파일의 등록에는 사용하지 않는다.

## 8. 평가 다시 하기

| 평가 | 명령 | 결과 위치 |
| --- | --- | --- |
| 실사용 74문항 자동 채점 | 아래 실사용 평가 명령 참고 | `build\model-size\` |
| 커뮤니티 질문 61개 | `sources\community-questions-heldout-2026-12-06.json` 사용 | `build\community-eval\` |
| 회차 평가 | `py -3 tools\eval_rounds.py` | `docs\knowledge\evidence\rounds\` |

실사용 평가는 프로젝트 경로와 결과 파일을 반드시 전달한다. 현재 실행할 모델은 `MINEASSIST_EVAL_MODEL`로 지정한다. 학습 없이 배포 8B로 검사하는 예:

```bat
if not exist build\model-size mkdir build\model-size
set MINEASSIST_EVAL_MODEL=qwen3:8b-q4_K_M
py -3 -X utf8 tools\live_answer_eval.py . build\model-size\live-reproduced-8b.json
py -3 -X utf8 tools\score_live_answers.py build\model-size\live-reproduced-8b.json --json build\model-size\score-reproduced-8b.json
```

이 명령은 실제 Ollama 모델을 실행한다. 재측정 결과는 원래 실험 결과와 구분해 보관한다. 원래 최신 4B 비교의 원본 답변·판정 CSV는 현재 Git 저장소에 포함되어 있지 않다. 가용 자료와 미확보 자료는 [제출 자료 안내](../SUBMISSION.md)에 명시했다.

판정 중 사람 대신 Claude가 한 것은 모두 "Claude 예비 판정 (AI 평가)"로 표시했다.

## 9. 저장소에 넣지 않는 것

- 모델 가중치(GGUF, safetensors): 용량 때문에 GitHub 저장소에 넣지 않는다. 공유 ZIP과 GitHub Release(분할 파일)로 배포한다.
- `play-log/`(실제 플레이 기록), 개인 월드, 개인 경로, 토큰.
- `build/` 산출물.
