# 다음 업데이트 구현 진행 기록

2026-10-24~25 구현 기록. 사용자 지시대로 mod 0.28.3 / Backend 0.19.2 / MC Java 1.21.10을 유지한다. 기존 태그와 VERIFICATION.md의 과거 검증/hash는 이번 배포물의 증거로 사용하지 않는다.

## 구현 상태

| 작업 | 상태 | 확인 및 남은 경계 |
| --- | --- | --- |
| U1 | 구현 | native 기본명/사용자 이름·수량, inventory 8항목/page, help/dev/ask와 K 도움말. ko/en·긴 emoji·빈 항목·Backend off·페이지/예약어 native 검사 |
| U2 | 재료 renderer 구현 | ID/count→native 번역 Component, unknown ID 보존·tag 입력 거부·고정 좌표/방향 template. 기존 자유 AI 문장 전체의 명칭을 보장하는 변경은 아님 |
| D1 | 구현 | ZIP/manifest/검사 launcher/AI CMD. 한글·공백 임시 설치 경로에서 checkout 없이 검사/health, 손상·누락·버전/경로/코드 주입 검사 |
| D2 | 구현 | 비동기 probe·Windows SP spawn·lock/re-probe·상태/재시도·공유 lease. 같은 빌드의 manifest와 일치하는 묶음만 실행. 수동 서버 재사용·Python/포트 실패·두 manager 경합 검사 |
| B1 | 초기 catalog 구현 | chest/hopper/furnace schema1, 좌표·재료·DAG·hash·권리·정확 버전·증거 gate, immutable 응답. /build/catalog·resolve와 /ai build list. 실제 검증 완료 설계 0개 |
| B2 | 배치/재료 검사 기반 | 명시 위치≤64, 4회전, air/방향/상자 속성/범위·미로드, 분할·취소, component별 보유품. 전체 preflight·바닥/전원/접근성·전역 2-job scheduler는 아직 미연결 |
| B3 | 상태 core만 구현 | owner thread, world/dimension/session/hash/revision token, cursor/이력, fresh check→next, pause/resume preflight, 배치/가동 분리. 실제 SessionManager·select/anchor/check/next 명령·전체 blueprint Java parser는 아직 없음 |
| B4/B5 | 미구현 | 지속 건설 패널/빈 위치 표시, bounded 가동 관측, SavedData·재접속 복원 |
| R1/G1 | 미구현 | 온라인 수집/승격 관리, 화로 전체의 텍스트 생존 건설·수정·가동·저장/재개 종단 간 검증 |

`/ai build list`는 catalog 미리보기이며 현재 설계 없음으로 표시한다. 내부 fixture/상태 테스트를 사용자용 건설 기능 완료로 표현하지 않는다. 합성 승인 JSON은 임시 validator fixture이며 실제 실험 증거로 배포하지 않는다.

## 명칭 방식의 변경

초기 계획의 Backend 이름 사전/언어 캐시를 지금 만들지 않았다. 구조화된 itemId/count를 Java native translatable Component로 렌더링하면 수신 client 언어·리소스팩 및 Minecraft 기본 언어 fallback을 따른다. 번역 문자열 캐시·원시 번역 재배포·추가 packet·기존 schema3 변경을 피한다. unknown ID는 registry 기본 air로 대체하지 않는다. 미래 LLM 설명의 reference 제한은 건설 설명 API와 함께 구현해야 한다.

## 설치·자동 실행 계약

- 같은 빌드의 JAR/ZIP을 함께 사용한다. 같은 버전 문자열이라도 파일 내용이 다르면 자동 실행을 거부한다.
- ZIP의 0.19.2 폴더를 `<gameDir>\mineassist\backend\`에 둔다. Python 3.11+ 별도 필요, 실제 시험은 Python 3.13. exe·Python/모델 자동 설치는 없다.
- 설정: `<gameDir>\config\mineassist.json`의 autoStartBackend/backendDirectory. 사용자 mods·개인 월드·설치 경로에는 자동 복사하지 않는다.
- 타이틀에서는 probe만, spawn은 integrated server 진입 때만 한다. 원격 MP/dedicated server 자동 실행은 지원하지 않는다.
- `/health?readiness=1`은 모델 조회를 생략하며 `/ai status`의 전체 조회는 유지한다. 구 API1 서버는 재사용하고 catalog 미지원이면 Backend 수동 재시작을 안내한다.
- 임의 PID/프로세스 이름 종료는 없다. managed 서버만 lease(TTL30초/10초 갱신)와 assist job을 확인하고 모두 없어진 뒤 60초 유휴 후 스스로 종료한다. 수동 Backend/Ollama는 종료하지 않는다.
- 두 실제 게임 창 동시 시험은 하지 않았다. 두 Java manager/mock process·HTTP 경합, Python fake clock/lease, 실제 게임 한 창의 spawn/유휴 종료를 각각 확인한다.
- 유휴 종료 전에는 Windows에서 Backend 작업 폴더가 잠길 수 있다. 다음 GameTest의 폴더 삭제는 종료 후 진행한다. 개발 중 1회 잠금으로 cleanup이 실패했고 유휴 종료 확인 후 재실행했다.
- stdout/stderr는 자동 실행 시 버린다. K 창에 분류된 실패 사유를 표시하고 상세 원인은 수동 launcher로 확인한다. 질문/월드 원문 로그를 새로 남기지 않는다.

## 검증 범위와 한계

Python 기존 156개에 새 catalog·배포·lifecycle 검사를 추가했다. Java check에는 catalog DTO, trusted manifest, manager 상태/공유 lease, session core 검사가 포함된다. 실제 Client GameTest는 Sodium만 추가한 전용 월드에서 실행한다.

native 배치 fixture는 호퍼/빈 공간·상자 상태·보유품 검사다. 7블록 화로 전체의 수동 생존 건설, 접근성·전원·가동·저장을 증명하지 않는다. FPS/TPS 벤치마크는 하지 않았고 Nether 전환 중 게임 지연 경고가 있는 실행도 있었다. 개인 런처의 배포 JAR 실행은 미검증이다.

언어 reload뿐 아니라 overlay 제거 후 캡처하도록 고쳤다. K 창의 한국어 글꼴/배치를 직접 확인하고 320×240 GUI에서 버튼 경계를 검사한다. UTF-8/JSON/내부 링크 및 최종 test/build/hash는 아래 최종 기록을 따른다.

## 다음 구현

1. 전체 blueprint를 Java에서도 검증·pin하고 SessionManager에 연결한다. core의 Verdict는 client/LLM 입력이 아니라 서버의 실제 검사 결과만 받는다.
2. bounded 전체 preflight와 전역 job budget, B3 명령·stale context를 연결한다.
3. B4 지속 패널/빈 위치 표시, B5 관측·월드 UUID/SavedData 저장·손상 복구를 구현한다. 현재 core View는 저장 포맷이 아니다.
4. 출처/권리 확인과 G1 실제 텍스트 생존 건설·오배치 수정·4회전·가동·재개 후에만 설계를 등록한다. R1은 별도 관리 도구다.

## 최종 검증·배포물 (2026-10-25)

| 검사 | 결과 |
| --- | --- |
| verify-project.cmd | Python 184개, Java/codec/배포 JAR/manager/session 검사와 check/build 통과 |
| managed Backend + Sodium Client GameTest | 자동 실행 READY_OWNED, catalog 없음, 기존 생존/진단·취소·UI/언어·배치 fixture 회귀 통과. managed 서버의 유휴 종료도 확인 |
| Backend off + Sodium Client GameTest | 최종 오프라인 회귀 통과. help/context, catalog 미지원 안내, 요청 실패/재시도 후 게임 동작 유지 |
| 실제 모델 Client GameTest | 미완료/실패. 기존 8765 서버가 연결되지 않아 사전 health 검사에서 ConnectException 및 reachable Backend assertion. 테스트 프로세스 종료 코드 0xC0000409 기록. 모델 생성 단계에는 진입하지 않음 |
| 새 AI Backend 실행 | 별도 AI 서버 시작 명령이 자동 승인 검토에서 blocked by policy로 거부됨. 상세 사유 미제공. 이를 우회해 재실행하지 않았으며 이전 모델 성공 기록을 이번 성공으로 취급하지 않음 |
| 문서·언어 | strict UTF-8, JSON, ko/en key parity, 내부 링크·공백 검사. 로딩 overlay 제거 뒤 K 창 한국어 화면 직접 확인 |

별도 Python lint/typecheck 도구는 구성되어 있지 않아 새 dependency를 추가하지 않았다. Java는 기존 -Xlint:deprecation을 포함한 컴파일/검사를 수행했다. Runtime 버전 파일은 변경하지 않았고 외부 서비스 배포/개인 mods·월드 수정은 하지 않았다.

- 실행 JAR: `fabric/build/libs/mineassist-0.28.3.jar`, 154,566 bytes.
- JAR SHA-256: `6432355EC6441000C51250CD69152EDED37145FB9A56C94641C074C3B6FF6EAD`.
- Backend ZIP: `build/distributions/mineassist-backend-0.19.2.zip`, 47,657 bytes.
- ZIP SHA-256: `D451F4BA82710B5933621CDA23E80A7139D12E8D5A2EEB6026BC738A3835DCBE`.
- 로컬 실행 증거: `fabric/build/verification-next-stage/`, `build/final-next-stage-check.log`, `build/final-offline-gametest.log`. build 산출물·테스트 월드·스크린샷은 Git 제외이며 clean 시 삭제될 수 있다.
