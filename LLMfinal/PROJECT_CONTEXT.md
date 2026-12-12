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
| 기본 LLM | Ollama `qwen3:8b-q4_K_M` (생각 모드 끔, temperature 0, 문맥 8,192). 그래픽 메모리 7.5GB 미만 PC는 직접 미세 조정한 `mineassist-qwen3-4b:pick-v4-q4_K_M` ([모델 크기·미세 조정](docs/knowledge/MODEL_SIZE_2026-12-06.md)) |
| 모델 선택 근거 | [로컬 모델 비교](docs/knowledge/MODEL_COMPARISON_2026-11-20.md), [답변 성능 평가](docs/knowledge/PERFORMANCE_2026-11-20.md) |
| 커뮤니티 상식 | 농장·레드스톤·흔한 오해 30개 요약을 위키로 검증해 추가 ([커뮤니티 상식 학습](docs/knowledge/COMMUNITY_KNOWLEDGE_2026-11-20.md)) |
| 답변 사실 검사 | Backend가 AI 설명에서 알려진 오개념·없는 보유품·근거 없는 크기·근거 없는 안심 문장을 빼고 표시. 평가는 Claude가 한 AI 평가이며 사람 검토가 아님 ([사실 오류 검사](docs/knowledge/FACT_CHECK_2026-11-20.md), [보강과 새 질문 재측정](docs/knowledge/GAP_FILL_2026-11-21.md)) |
| 근거 인용 답변·회차 평가 | 인용 형식(`MINEASSIST_ANSWER_FORMAT=cited`)에서는 AI 설명의 문장마다 근거 원문을 인용하고 Backend가 원문 일치를 검사한다. 5회차부터 기본값은 아래 고르기 형식이다. 새 질문은 `sources/eval-question-bank.json`에서 `tools/eval_rounds.py`로 회차별로 뽑고, 답을 보고 고친 회차는 consume ([근거 인용과 회차 평가](docs/knowledge/ANSWER_FORMAT_2026-11-21.md)) |
| LLM 역할 비교 | 2회차에서 LLM 없음 9/7/7/0/7, 근거 인용 12/2/3/6/7(정답/부분/회피/오답/답 없음). LLM은 고르기·관측 결합에 쓸모 있지만 원문 뜻을 바꾸는 오류가 있음. 질문 정리(`MINEASSIST_QUERY_REWRITE`)는 효과가 없어 기본 꺼짐 ([LLM 역할 비교](docs/knowledge/LLM_ROLE_2026-11-21.md)) |
| 길잡이 역할·말투 | 모든 답변 프롬프트에 같은 길잡이 역할(해요체, 내부 용어 금지)을 붙인다. `확인:/AI 설명:` 머리말 대신 코드 확인 사항만 첫 줄에 둔다. 남은 `~다./~니다.`는 코드가 해요체로 바꾸고, 제작법은 사람 말 안내문으로 보여 준다. 3회차에서 말투 섞임·기계적 표현이 60개 중 0개였고 정확도는 이전과 같았다. 하지만 LLM 오답이 9개여서 LLM 없음(오답 0)보다 나빴다 ([길잡이 역할과 말투](docs/knowledge/GUIDE_VOICE_2026-11-21.md)) |
| 고르기 답변(기본) | 모델은 답을 쓰지 않고, 검토한 지식 문장 id만 1~4개 고른다. 코드가 그 문장을 그대로 해요체로 보여 준다(`MINEASSIST_ANSWER_FORMAT=pick`이 기본, `cited`/`free`로 이전 방식). 처음 보는 5회차 59개 답에서 고르기는 정답 41·오답 0, 인용은 28·13, AI 없음은 35·2였다(AI 평가). 평균 응답은 0.6초, 인용은 3.8초였다 ([고르기 답변 형식](docs/knowledge/PICK_2026-11-25.md)) |
| 배포 | Windows x64 간편 설치 EXE와 공유 ZIP (`tools/build_windows_installer.py`). 설치기가 PC 사양을 읽어 8B/4B를 권장. 4B는 미세 조정한 MineAssist 4B(`mineassist-qwen3-4b:pick-v4-q4_K_M`)로, GGUF를 공유 ZIP의 'AI 모델' 폴더에 넣어 `ollama create`로 등록 |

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
- 모델이 틀리면 프롬프트보다 먼저 입력(검색 문서, 지식 문장, 고정 안내)을 고친다. 모델 답변은 `temperature 0`에서도 입력이 바뀌면 함께 바뀌고, 같은 입력이라도 실행마다 문장이 달라질 수 있다
- 평가 수치는 "Claude 채점(AI 평가)"으로 표기한다. 사람이 검토하지 않았으면 "사람 채점"이라 쓰지 않는다. 부분 정답 안의 사실 오류는 따로 센다. 처음 보는 질문(`hold-*`)의 답을 보고 지식·프롬프트를 고치지 않는다. 수정 후에는 실사용 질문 98문항(기존 74 + 커뮤니티 상식 24)을 다시 실측하고, 1~2문항 차이는 실행 간 변동으로 본다.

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
