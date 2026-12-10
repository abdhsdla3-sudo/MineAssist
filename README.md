# MineAssist

**현재 게임 상태를 읽고 다음 행동을 안내하는 Minecraft용 로컬 LLM 가이드입니다.**

마인크래프트·서바이벌을 처음 시작한 사람과, 야생은 해 봤지만 레드스톤은 처음 배우는 사람을 위해 만들었습니다.

[최신 설치 파일](https://github.com/abdhsdla3-sudo/MineAssist/releases/latest) · [설치와 첫 실행](GETTING_STARTED.md) · [최종 보고서](docs/report/MineAssist-최종보고서.pdf)

## 핵심 기능

### 서바이벌 가이드

체력·허기·장비·소지품과 주변 상황을 읽어 지금 필요한 준비와 다음 행동을 안내합니다. 게임 안에서 `K`를 누르거나 `/ai <질문>`으로 물어볼 수 있습니다.

- “나무를 얻었는데 이제 무엇을 만들면 돼?”
- “지금 상태로 동굴에 들어가도 될까?”
- “이 다이아몬드를 캐려면 어떤 도구가 필요해?”

### 레드스톤 학습과 문제 해결

주변 부품과 신호 상태를 바탕으로 작동하지 않는 회로에서 확인할 부분을 설명합니다. NOT·AND·OR 학습에서는 원하는 동작과 실제 입출력을 비교하고, 직접 수정한 뒤 다시 측정할 수 있습니다.

- “레버를 켰는데 왜 램프가 안 켜져?”
- “두 레버 중 하나만 켜도 램프가 켜지게 하고 싶어.”

## LLM은 어떻게 사용하나요?

**게임 상태 수집 → 관련 지식 검색(RAG) → 로컬 LLM 판단 → 게임 내 안내**로 이어집니다.

일반 게임 지식 질문에서는 LLM이 검색된 후보 문장 중 질문에 맞는 내용을 선택합니다. 레드스톤에서는 자연어 목표를 해석하고, 관측 결과를 바탕으로 가능한 원인과 점검 방법을 제안합니다. 상태 수집과 진리표 비교는 코드가 담당합니다.

Ollama에서 **Qwen3 8B** 또는 **QLoRA로 미세 조정한 MineAssist 4B**를 실행합니다. 4B는 8B의 문장 선택 결과를 학습한 가벼운 선택지이며, 두 모델의 답변 품질이 동일하다는 뜻은 아닙니다. [모델 비교·학습 기록](docs/knowledge/MODEL_SIZE_2026-12-06.md)

## 설치와 사용

지원 대상은 **Minecraft Java Edition 1.21.10 / Windows 10·11 x64**입니다. 현재 배포는 모드 `0.28.3`, 백엔드 `0.19.2`입니다.

1. [최신 Release](https://github.com/abdhsdla3-sudo/MineAssist/releases/latest)에서 설치 파일을 받습니다.
2. [설치 안내](GETTING_STARTED.md)에 따라 간편 설치와 AI 설정을 진행합니다.
3. 런처에서 **MineAssist 1.21.10**을 실행하고, 싱글플레이 월드에서 `K`로 질문합니다.

간편 설치는 Fabric Loader·Fabric API·백엔드·전용 Python을 준비하며, 선택한 모델의 AI 설정을 돕습니다. 4B 모델 포함 전체 묶음은 `.001`, `.002`와 `Join-MineAssist.cmd`를 함께 받아 합친 뒤 압축을 풀어 사용합니다. Minecraft 정품 계정이 필요하며 최초 설치·다운로드에는 인터넷이 필요합니다.

## 범위와 한계

- AI 답변에는 오류나 질문과 관계없는 내용이 포함될 수 있습니다.
- 레드스톤 학습은 작은 NOT·AND·OR 회로 중심입니다. 모든 회로의 고장 원인을 확정하거나 자동으로 수정하지는 않습니다.
- 싱글플레이를 중심으로 검증했습니다. 다른 게임 버전과 일반 서버 접속은 지원을 확인하지 않았습니다.
- 깨끗한 다른 PC의 최초 설치와 게임 동시 실행 성능 검증은 남아 있습니다. [알려진 문제·추후 작업](https://github.com/abdhsdla3-sudo/MineAssist/issues)

## 보고서와 개발 자료

| 자료 | 내용 |
| --- | --- |
| [최종 보고서 PDF](docs/report/MineAssist-최종보고서.pdf) · [Word](docs/report/MineAssist-최종보고서.docx) | 기획 의도, 구현, 시연, 실험과 한계 |
| [개발 환경과 실행 방법](docs/DEVELOPMENT_ENVIRONMENT.md) | 빌드·테스트·로컬 실행·학습 재현 |
| [모델 경량화·4B 미세 조정](docs/knowledge/MODEL_SIZE_2026-12-06.md) | 모델별 결과와 학습 설정 |
| [세부 구현](docs/reference/IMPLEMENTATION_DETAILS.md) · [설치·명령 상세](docs/reference/INSTALLATION_DETAILS.md) | 부가 기능과 개발 참고 자료 |

제작자 **abdhs3** · 프로젝트 코드 **All-Rights-Reserved**. 포함된 지식·모델의 출처와 별도 라이선스는 [배포 NOTICE](distribution/NOTICE.txt)를 확인하세요.
