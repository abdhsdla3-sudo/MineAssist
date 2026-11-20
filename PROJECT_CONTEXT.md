# MineAssist 프로젝트 컨텍스트

작업을 시작하기 전에 읽는 요약이다. 기능 목록과 빌드 방법은 [README](README.md), 현재 구현·검증 현황은 [프로젝트 중간점검](docs/presentation/PROJECT_STATUS_2026-11-20.md)에 있다.

## 목표

MineAssist는 Minecraft Java Edition의 실제 플레이어·월드 상태와 버전에 맞는 게임 지식을 로컬 LLM에 전달해, 서바이벌 초보자의 질문과 레드스톤 학습자의 회로 점검을 돕는 게임 내 AI 가이드다.

```text
게임 내 질문 → 필요한 상태만 수집 → 구조화·결정론적 분석 → 지식 검색(RAG) → LLM 설명 → 근거 검사 → 게임에 표시
```

## 현재 기준

| 항목 | 값 |
| --- | --- |
| 대상 게임 | Minecraft Java Edition 1.21.10, Fabric Loader 0.17.3, Fabric API 0.136.0+1.21.10, Java 21 |
| 버전 | 모드 0.28.3, Python Backend 0.19.2 |
| 기본 LLM | Ollama `qwen3:8b-q4_K_M` (생각 모드 끔, temperature 0, 문맥 8,192). 그래픽 메모리 8GB 미만 PC는 `qwen3:4b-instruct-2507-q4_K_M` |
| 모델 선택 근거 | [로컬 모델 비교](docs/knowledge/MODEL_COMPARISON_2026-11-20.md), [답변 성능 평가](docs/knowledge/PERFORMANCE_2026-11-20.md) |
| 배포 | Windows x64 간편 설치 EXE와 공유 ZIP (`tools/build_windows_installer.py`). 설치기가 PC 사양을 읽어 8B/4B를 권장 |

## 사용자 인터페이스

- `/ai <질문>`과 `K` 질문 창: 질문을 Intent Router가 Basic(생존·아이템·준비 상태) 또는 Engineering(호퍼·화로·컨테이너·레드스톤)으로 분기한다.
- `/ai logic`: 입력·출력을 지정해 NOT·AND·OR 목표와 실측 진리표를 비교하고, 수정 후 다시 검사한다.
- `/ai status`, `/ai context`, `/ai cancel`. 개발용 `/basic`, `/eng`.

## 구성

```text
Minecraft (Fabric 모드: 상태 수집·명령·HUD)
  → localhost HTTP + JSON (127.0.0.1:8765)
  → Python Backend (parser · graph · rules · RAG · LLM · 응답 검증)
  → Ollama (127.0.0.1:11434)
```

| 경로 | 내용 |
| --- | --- |
| `fabric/` | Fabric 모드. common/server 쪽이 실제 상태를 수집하고 client 쪽은 HUD·화면만 담당 |
| `backend/mineassist_backend/` | Backend. 모델별 프롬프트 규칙은 `model_profiles.py` |
| `knowledge/` | RAG 지식(출처 포함 UTF-8 JSON) |
| `sources/` | 지식 수집 출처 목록과 실사용 질문 채점 기준 |
| `designs/` | 검증된 건설 설계 catalog (현재 0개) |
| `distribution/` | 설치기·AI 설치 도우미·삭제 프로그램 소스와 사용 가이드 |
| `tools/` | 빌드·지식 수집·실측 평가 스크립트 |
| `docs/` | 설계·지식·발표 문서. 과거 기록은 `docs/history/` |

## 데이터와 분석 원칙

- 전체 월드를 LLM에 보내지 않고, 질문에 필요한 상태만 수집한다. 매 tick 전체 스캔이나 분석을 하지 않는다.
- 확실한 mechanics는 Rule Engine이 결정론적으로 판단하고, LLM은 설명과 가설만 맡는다. 관측값·규칙 진단은 모델 답변이 덮어쓰지 못한다.
- Java Edition과 Bedrock, 버전별 mechanics를 섞지 않는다.
- Backend나 LLM이 꺼져 있어도 게임은 정상 동작하고, 답변은 규칙·지식 fallback으로 바뀐다.
- 모델이 틀리면 프롬프트보다 먼저 입력(검색 문서, 지식 문장, 고정 안내)을 고친다. 모델 답변은 `temperature 0`에서도 입력이 바뀌면 함께 바뀌고, 같은 입력이라도 실행마다 문장이 달라질 수 있다. 수정 후에는 실사용 질문 74문항을 다시 실측하고, 1~2문항 차이는 실행 간 변동으로 본다.

## 작업 원칙

- 작업 전에 현재 구조와 `git status`를 확인한다.
- 기존 구현 패턴을 따르고, 추측으로 Minecraft API를 쓰지 않는다. Mixin과 새 dependency는 최소화한다.
- 변경 후 가능한 테스트와 빌드를 실행한다 (`verify-project.cmd` 또는 `gradlew.bat check build`).
- 모델 다운로드, 설치, 커밋·push는 사용자가 요청할 때만 한다.
- 소스 버전은 파일 복제가 아니라 Git commit·branch·tag로 관리한다.
- 빌드 산출물은 `build/`(배포물은 `build/distributions/`)에 생기며 Git에 넣지 않는다. 오래 보관할 자료는 저장소 밖 `../MineAssist-보관/`에 둔다.

## 과거 기록

- [Phase 1~20 구현 기록 (2026-10)](docs/history/IMPLEMENTATION_LOG_2026-10.md)
- [v0.28.3 첫 배포 검증 기록 (2026-10-24)](docs/history/VERIFICATION_2026-10-24.md)
- [다음 단계(건설 기능) 계획과 진행](docs/next-stage/PROGRESS.md)
