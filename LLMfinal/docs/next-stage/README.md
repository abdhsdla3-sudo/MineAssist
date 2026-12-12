# MineAssist 다음 업데이트 기획 인계

기획 후 실제 구현 진행 상태는 [PROGRESS.md](PROGRESS.md)를 먼저 확인한다. 아래의 '이번 문서 작업' 기록은 최초 기획 시점의 기록이다.

기존 mod 0.28.3 / Backend 0.19.2 / Minecraft Java 1.21.10을 기준으로 한 **기획·구현 명세**다. 새로운 모드를 별도로 만들거나 런타임 코드를 변경한 작업이 아니다.

## 읽는 순서

1. [PLAN.md](PLAN.md): 현재 구현 근거, 기능 계약, 순서, 완료 기준.
2. [RESEARCH.md](RESEARCH.md): 실제 외부 자료와 확인 수준, 미확인 사항.
3. [IMPLEMENTATION_PROMPTS.md](IMPLEMENTATION_PROMPTS.md): 공통 지시 + U1~G1 작업별 Sol 6.1 인계 프롬프트 11개.
4. [설계 예시](examples/blueprint-draft.json), [세션 예시](examples/session-example.json), [출처 예시](examples/source-draft.json).

예시는 개발용 초안이다. 설계 좌표/재료/단계의 정합성 검사와 실제 생존 모드 건설·작동 검증은 다르다. 일반 사용자 catalog에 복사해서 검증된 설계로 취급하지 않는다.

## 요청한 산출물의 위치

| 요청 항목 | 위치 |
| --- | --- |
| 1. 현재 구현과 부족한 기능의 근거 | PLAN 1 |
| 2. 목표·사용 시나리오·지원/제외 범위 | PLAN 2 |
| 3. 기본 사용성·명칭·자동 실행 | PLAN 3~4 |
| 4. 세션 상태·명령·UI | PLAN 5 |
| 5. 설계/지식 데이터 예시 | PLAN 6/8/9, examples 3개 |
| 6. 규칙·RAG·LLM 역할 | PLAN 7~8 |
| 7. 자동 수집·검토·게임 검증 | PLAN 9, RESEARCH |
| 8. 성능·버전·배포 제약 | PLAN 4/7/8 |
| 9. 작업·의존 관계·검증·완료 기준 | PLAN 10 |
| 10. 작업별 구현 인계 프롬프트 | IMPLEMENTATION_PROMPTS |

## 이번 문서 작업의 검증

2026-10-24 로컬 검사:

- 모든 신규 파일 strict UTF-8 decoding 및 한국어 존재, 깨진 대체 문자/의도치 않은 일본어·한자 없음 확인.
- Markdown 내부 파일 링크 확인.
- JSON 3개 파싱, 블록 ID/좌표 중복·bounds, 4회전 원상복귀, 재료 합계, 단계 의존성 순서·target·설치 coverage 확인.
- 설계↔출처↔후보 세션 참조, 미검증 설계/세션 진행 차단 값, 관측 상한, 작업 프롬프트 11개 확인.
- 로컬 1.21.10 클래스 선언을 읽어 호퍼와 상자 속성 구분 확인. registry 전체 조합/실제 설치·가동 검증은 후속 구현 과제.

런타임 파일·버전·개인 월드는 변경하지 않았다. 빌드·기존 156개 테스트·실제 게임 시험을 이번 문서 작업에서 재실행하지 않았다. 기존 성공 기록은 docs/history/VERIFICATION_2026-10-24.md의 과거 기록이며 신규 건설 기능의 성공 증거가 아니다. 문서만 추가했으므로 이번 작업의 검증은 위 문서/예시 검사다. Git commit/push도 수행하지 않았다.

## 인계 시 결정할 사항

초기 가정은 시스템 Python이 필요한 Backend ZIP, 지정 reviewer의 출처/게임 검토, Windows 싱글플레이 우선이다. Python 없는 exe나 최초 공개부터 multiplayer가 필수라면 PLAN 11의 범위를 먼저 조정한다. 그 외에는 공통 지시와 U1부터 기존 프로젝트에 순차 적용할 수 있다.
