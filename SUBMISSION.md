# LLMfinal 제출 자료 안내

2026-12-12 정리. 프로젝트 이름은 MineAssist다. 제출 경로는 공개 GitHub 저장소 `abdhsdla3-sudo/MineAssist`의 기본 브랜치에 있는 `LLMfinal/`이다. 빌드와 학습 데이터 검사 명령은 해당 폴더 안에서 실행한다.

## 코드와 데이터 위치

| 위치 | 내용 |
| --- | --- |
| `fabric/src/` | Minecraft Java 모드와 Java 검사 코드 |
| `backend/` | Python Backend와 테스트 |
| `knowledge/`, `sources/` | RAG 지식·출처·평가 질문과 기준 자료 |
| `tools/finetuning/` | 데이터 검사·모델 다운로드·QLoRA 학습 코드 |
| `training/pilot-v1/` | 초기 8B 실험 데이터: 학습 96 / 검증 16 / 평가·예비 32 |
| `training/pick-v3/` | 4B 초기 pick 데이터: 학습 495 / 검증 45 |
| `training/pick-v4/` | 배포 4B pick 데이터: 학습 457 / 검증 43 |
| `docs/knowledge/evidence/qlora-pilot-2026-11-24/` | 초기 실험 설정·환경·학습 기록·원본 평가 답변 |
| `docs/report/` | 기존 최종 보고서 PDF·Word와 시연·발표 이미지 |
| `docs/presentation/4B-update/` | 4B 변경 사항 보완 발표 PDF 5장, 슬라이드 이미지·생성 배경·작성 코드 |
| `distribution/` | 설치·AI 설정 도우미 코드와 외부 자료 출처·권리 안내 |

[학습 데이터 안내](training/README.md) · [개발 환경·재현 명령](docs/DEVELOPMENT_ENVIRONMENT.md) · [설치 안내](GETTING_STARTED.md)

## 현재 확보한 것과 미확보 자료

- 초기 8B 실험의 고정 학습·평가 데이터와 원본 실험 기록은 포함되어 있다.
- 4B v3/v4의 고정 학습·검증 데이터, 평가 질문, 학습·평가 코드와 결과 요약 문서는 포함되어 있다.
- 최신 4B 비교 문서가 참조하는 `build/community-eval/community-heldout-2026-12-06-ft4bv4.*`, `build/model-size/live-ft4bv4.json` 등의 원본 답변·판정 파일은 현재 Git 소스에 포함되어 있지 않다. 다른 개발 PC에서 확보하거나 새 평가로 생성해야 한다. 요약표를 이용해 원본 결과를 재구성하지 않았다.
- 학습된 LoRA 어댑터·병합 가중치는 Git 소스에 포함되어 있지 않다. 실행용 4B GGUF는 [기존 GitHub Release](https://github.com/abdhsdla3-sudo/MineAssist/releases/tag/v0.28.3-20261207)의 전체 분할 ZIP에 제공된다. 이번 검증에서 분할 파일 두 개와 추출한 4B GGUF의 SHA-256이 각각 공개 Release와 배포 설정의 값과 일치했다.
- 기존 보고서는 발표 후 변경 사항을 포함한다. 기존 발표 그림은 일부 슬라이드만 있다. [4B 보완 발표 PDF](docs/presentation/4B-update/MineAssist-4B-보완발표.pdf) 5장을 추가했고, 기존 13쪽 뒤에 붙일 수 있도록 14~18쪽으로 번호를 매겼다. 기존 발표 PPTX 전체를 확보하거나 합친 파일은 아니다.

## 검증 범위

기준 소스 커밋은 `35f34503bca39cf16973571d840a59c9ef163c72`이다. 제출본에는 이후 학습 재현 수정과 발표 보완 자료를 포함했다.

- Windows, Java 21 및 Python 3.11에서 `gradlew.bat check build --no-daemon --console=plain` 성공. 백엔드 테스트 365개와 Java·배포 JAR 검사 완료.
- 제출 폴더에서 `gradlew.bat -PclientGameTests -PofflineGameTests :fabric:runClientGameTest --no-daemon --console=plain` 성공. Minecraft 1.21.10 싱글플레이를 실행해 백엔드에 연결되지 않아도 플레이를 계속할 수 있는 경로를 확인했다.
- `pilot-v1`, `pick-v3`, `pick-v4`의 고정 해시·행 수·분리 검사를 통과했다.
- Ollama에 Release의 미세 조정 4B를 등록했다. 원본 4B와 미세 조정 4B 각각으로 `cave-lava` 시나리오의 실제 답변 생성을 확인했다. 자세한 결과는 [원본 4B](docs/reproduction/base-4b-smoke.json)와 [미세 조정 4B](docs/reproduction/tuned-4b-smoke.json)에 있다. 동일한 한 문항의 실행 검사 결과이며, Minecraft 클라이언트에서의 모델 연결은 이번 검사에 포함되지 않았다.
- QLoRA 재학습에는 CUDA와 BF16을 지원하는 GPU가 필요하다. 이 PC에는 해당 GPU가 없어 재학습·GGUF 재변환을 실행하지 못했다. 최신 61문항 성능 비교와 다른 PC의 최초 설치는 이번 실행 검증 범위에 포함되지 않았다.

## 외부 자료와 기여 범위

Java 모드·Python Backend·검색 및 응답 검증·학습 및 평가 도구가 MineAssist 구현 범위다.
Minecraft, Fabric, Ollama, Qwen 등 기반 소프트웨어·모델과 위키·커뮤니티 질문의 출처는 프로젝트 자체 구현과 구분한다.
[배포 NOTICE](distribution/NOTICE.txt)와 각 데이터의 출처 기록을 참고한다.
