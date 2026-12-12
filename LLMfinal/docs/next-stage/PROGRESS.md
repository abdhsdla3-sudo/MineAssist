# 다음 업데이트 구현 진행 기록

## 2026-11-18 실제 레드스톤 오배치 관측·설명 개선

mod 0.28.3 / Backend 0.19.2를 유지한다. 지원 부품의 인접 칸을 최대 448개 읽고 중계기·비교기의 입력/출력 포트, 명시적으로 관측한 공기, 현재 주변 신호를 LLM Context에 제공한다. `facing`을 입력 방향으로 해석하며, 미관측 칸을 공기로 만들지 않는다.

관측에 맞는 검색어와 worked-example 프롬프트를 선택한다. 측정 일치, 횃불 없는 NOT, 중계기 포트 반대 배치, 입력 쪽 빈 칸, 그 밖의 불일치를 구분한다. 예시 참조를 관측 인덱스에 맞추는 코드는 LLM의 자율 추론으로 표현하지 않는다. 부품 종류와 참조 불일치, 램프 자체 고장, 일치한 회로의 새 결함, 실제 포트와 모순되는 반전 제안, 일부 실험 입력 모순을 검사하고 1회 재생성한다.

Python 218개와 Java/배포/설치 검사를 포함한 check/build/windowsInstaller 통과. 실제 8B Client GameTest는 NOT 누락·수정과 OR 중계기 역방향·수정·가루 누락·재연결을 실행해 1분 36초에 통과했다. 개발 중 실패 출력과 NOT 가설 거부에 따른 회귀 실패도 보존했다. 최종 게임 화면 15장과 입력·출력 원문을 별도 산출물에 저장한다.

알려진 Wiki/Education 출처 링크를 게임에서 클릭할 수 있게 했고, 모델 출력 거부 상태를 연결 실패로 오해하지 않도록 라벨을 조정했다. 지원 범위·재현·평가 한계는 docs/presentation/REDSTONE_FAULT_TESTS.md를 따른다. 일반 회로 정답률이나 모델 간 우위로 해석하지 않는다.

## 2026-11-18 Minecraft Wiki 지식 1차 수집

mod 0.28.3 / Backend 0.19.2를 유지한다.

- 영문·한국어 공개 문서 46개 경로 중 42개를 수집했고 4개 실패를 기록했다. 추출 본문은 총 709,004자다. 전체 위키를 수집·학습한 결과가 아니다.
- 투명한 프로젝트 User-Agent와 요청 간 1.5초 지연을 사용한다. 수집 도구는 robots의 프로젝트별 규칙·경로 제한을 확인하며 API·로그인·사용자 문서를 기사 수집에 사용하지 않는다. 원문 판본·출처·라이선스·기여 이력 링크를 보존한다.
- 원본 HTML·전체 추출 텍스트는 build/wiki-import/pages에 보관한다. 최신 원문은 에디션·버전·과거 이력이 혼합돼 있어 활성 지식으로 자동 등록하지 않는다.
- 네더·엔드와 레드스톤 기본 원리를 제한적으로 편집한 한국어 요약 17개를 추가했다. 실제 RAG는 총 33개다. Wiki 출처에는 CC BY-NC-SA 3.0, 기여자 표시, 수정 번호를 응답 메타데이터로 전달한다. NOTICE와 sources의 문서별 안내를 배포 묶음에 포함한다.
- 단일 16개 배치에 의존하던 임베딩 테스트 fixture를 문서 수에 맞게 수정했다. 수집 파서·robots 제한·출처 메타데이터 검증·네더/엔드/중계기 검색 검사를 추가했다.
- 실제 8B 질문 2개에서 해당 위키 요약이 검색되는 것을 확인했다. 엔드 침대의 위험은 설명했지만 네더 물 답변에는 ‘일반 물 블록 설치’ 등 오류가 남았다. 생성 성공과 답변 정확도를 구분하고 원문을 수집 보고서에 보관한다. 이 실행은 합성 Context이며 실제 개인 플레이 기록이 아니다.

전체 검사와 배포 결과는 build/wiki-import/release-checks.log 및 별도 수집 보고서를 따른다.

## 2026-11-15 LLM 목표 해석·구조화 가설 및 모델 변경 기록

mod 0.28.3 / Backend 0.19.2를 유지한다.

- `/ai logic goal <원하는 동작>`에 LLM의 AND·OR·NOT·UNKNOWN 해석과 사용자 확인을 추가했다. 코드가 자동으로 목표를 적용하지 않는다.
- 관측 진리표·부품·레드스톤 RAG에서 LLM이 가설·대안·근거 행·부품 참조·실험·Boolean 예측 출력을 생성한다. 형식·참조·일부 비관측 부품 수정을 검사하고 실패 이유를 받아 1회 재생성한다. 두 번의 생성은 합계 60초 예산이다.
- RTX 4070 SUPER 12GB·RAM 약 32GB를 확인하고 `qwen3:8b-q4_K_M`을 추가 설치했다. 기존 4B를 보존하고 개발 PC의 게임 설정은 8B로 지정했다. 간편 설치의 기본 모델은 4B이며 이미 선택한 8B는 유지한다. 시작 스크립트는 설치된 8B를 우선 선택하고 명시한 환경변수는 존중한다.
- 초기 4B의 비관측 부품 언급·잘못된 참조·실험 예측 오류 원본과 도입 근거를 `docs/presentation/MODEL_CHANGE.md`에 보관했다. 동일 소스 비교에서 8B 우위는 입증하지 못했으며, 두 모델의 실패를 함께 남겼다. 모델 가중치 학습은 수행하지 않았다.
- `check build windowsInstaller` 통과: Python 205개와 Java·배포·설치 검사 포함. 8B 실제 Client GameTest도 57초에 통과했다. 자연어 목표 해석과 NOT 가설 표시·수정 후 재측정을 확인했으나, 생성 내용의 정확도 검사는 아니다. 잘못된 ‘램프 자체 고장’ 가설도 원본으로 보관했다.

이전 기록은 아래에 이력으로 남긴다.

## 2026-11-15 서바이벌·레드스톤 학습 방향 확장

mod 0.28.3 / Backend 0.19.2를 유지한다. 서바이벌 초보자 준비 안내와 초급·중급자의 레드스톤 학습·문제 해결을 서비스 목표로 정리했다.

- 레버·가루·횃불·중계기·비교기·램프 상태를 수집한다. `/ai logic`에서 NOT·AND·OR 목표와 A/B 레버·출력 램프를 명시하고 각 조합을 20게임 틱의 관측 창으로 기록한다.
- 목표 진리표와 측정 출력을 코드로 비교하고 누락 조합·불일치·측정 범위의 일치를 구분한다. 배선 변경은 과거 관측을 초기화하고, 측정 중 신호 변화와 같은 입력의 상충 출력은 거부한다. 차원·접속 세션을 넘어 관측을 재사용하지 않는다.
- LLM에 부품 상태와 측정 비교·검색 자료를 전달한다. 레드스톤 전용 프롬프트와 명백한 비관측 부품 수정 제안을 제외하는 제한적 근거 검사를 추가했다. 고장 부품 확정·임의 회로 전체 시뮬레이션·자동 블록 변경은 구현하지 않았다.
- K 창에 레드스톤 학습 안내와 채팅의 목표·명령 클릭 항목을 연결했다. 기존 도움말·컨테이너 분석은 유지한다. 지식 자료는 총 16개이다.
- `docs/presentation`에 목적·구조·LLM 역할·학습과 프롬프트 조정 구분·시연·평가·교수님 질문 대응 자료를 정리했다. 고정 합성 스냅샷 4개×4구성의 세 단계 원본과 실제 게임 스크린샷을 보관한다. 사람 품질 점수는 미기입이며 정확도 수치로 발표하지 않는다.

검증 결과

- `check build windowsInstaller`와 Windows 관리형 Backend의 클라이언트 게임 테스트 통과. Python 테스트 197개 및 기존 Java/배포 JAR/C# 설치 검사를 포함한다.
- 실제 레버·가루·램프의 버퍼 회로를 NOT 목표로 측정해 두 입력 불일치를 확인했다. 가루를 벽 횃불로 바꾸고 이전 관측 초기화 → 두 입력 재측정 → 목표 일치를 확인했다. 이 게임 시연은 규칙·지식 모드이다. AND·OR의 진리표 비교는 Python 회귀 테스트와 합성 사례에서 검사했으며 실제 배선 전체를 동일 수준으로 시연 검증한 것은 아니다.
- 실제 모델을 사용한 구성별 탐색 실험의 마지막 실행에서 Context 구성 8개 중 3개의 설명은 비관측 부품 수정 제안으로 제외했다. 이는 연결 실패가 아니라 출력 검사에 따른 대체 응답이다. 소규모 단일 PC 탐색 결과이며 RAG의 전반적 우수성이나 LLM 정확도를 입증하지 않는다.
- 최신 가이드를 포함해 EXE·공유 ZIP을 다시 만들고 CRC, JAR/Backend manifest 일치, 한국어 UTF-8과 개인 설정 미포함을 확인했다. 별도 깨끗한 PC에서의 전체 설치 검증은 이전과 같이 남아 있다.

현재 배포 SHA-256

- 공유 ZIP `a3d784e51d6211170ad0738052e4fbbfa592d2f6e6d514da2770f834deef8535`
- 설치 EXE `ad5df6b270d6f564ebc1788289dbe1f25f7a205fe4566dac49632103c0f3f7af`
- 모드 JAR `db83e082b6b4d93c63884a7c7aae2613bec4fc99d14e2c2a8cea7ebe99452533`

## 2026-11-14 초보자용 설치와 로컬 AI 설정

mod 0.28.3 / Backend 0.19.2 / Minecraft Java Edition 1.21.10을 유지한다.

- Windows 설치기에 Fabric Loader 0.17.3의 라이브러리 8개와 공식 Minecraft 1.21.10 버전 메타데이터를 포함했다. 기존 런처 프로필만 있는 빈 임시 설치 경로에서 라이브러리·버전 등록을 확인했다. Minecraft 본체와 게임용 Java는 공식 런처가 내려받는다.
- 선택적 AI 설정은 공식 Ollama v0.40.16 설치 파일의 고정 크기·SHA-256을 확인하고 실행한다. 미설치 모델을 준비한 뒤 실제 답변 생성 성공 시에만 게임의 `config/mineassist.json`에 `ollamaModel`을 저장한다. CLI 작업과 모드의 통신 대상은 해당 PC의 localhost이다.
- 기본 Backend 연결과 생성형 AI 상태를 구분하고, 검색 결과 없음과 모델 미설정·생성 실패를 각각 안내한다. 검색 결과가 없어도 활성화된 모델의 생성을 시도하는 회귀 검사를 추가했다.
- 공유 ZIP은 `windowsInstaller`에서 재생성한다. 한국어 사용 가이드, EXE, 수동 설치용 JAR·Fabric API·Backend·전용 Python을 포함하며 가이드는 UTF-8 BOM/CRLF, ZIP 내부 이름은 UTF-8이다.
- 사용자가 확인한 ‘기본 설정 초기화’는 별도 게임 폴더의 초기 설정이었다. 설치 안내에 기존 설정·월드는 기존 프로필에 있다는 설명을 추가했다.

검증 결과

- `check build windowsInstaller` 및 관리형 Backend의 실제 클라이언트 게임 테스트 통과. Python 190개, Java·배포 JAR 검사와 C# 경고 오류 처리 컴파일을 포함한다.
- 한글 임시 경로의 설치·재설치·복구, 새 설치 경로의 Fabric 라이브러리, 시스템 Python 없는 PATH에서 내장 Python과 AI 상태 검사 통과.
- 설치된 Qwen3 모델로 AI 설정 도우미의 실제 생성·설정 저장을 확인했다. 잘못된 LLM 환경 변수를 넣은 클라이언트에서도 저장된 설정을 읽어 내장 Python Backend를 자동 시작했고, 광질 준비·호퍼·셜커 상자 응답이 모두 `generated`였다.
- Ollama 미설치 시 앱 설치·모델 pull 흐름, 검사 전용 모드의 무변경, 생성 실패 시 설정 미저장은 모의 테스트로 검사했다. 깨끗한 별도 Windows PC에서 약 1.9GB Ollama 앱의 실제 다운로드·설치부터 공식 런처 첫 플레이까지는 추가 확인이 필요하다.
- 공유 ZIP CRC, 포함 EXE/JAR 일치, Backend manifest와 Python runtime SHA-256, 한국어·제어 문자·개인 경로 및 게임 설정 미포함 검사를 통과했다.

현재 배포 SHA-256

- 공유 ZIP `f14f40d98dda949b9a703dfdeb93a74b6880d35d239d39726ecbeb9d487c871d`
- 설치 EXE `509881cf359f4864896e1c6b42143fba01a6d4133257753779444c8df7fd3f3e`
- 모드 JAR `29e7592c1d487386e13c724a2b5719a463acd04a9ff29a35537cd59d4aebe3fa`

## 이전 개발 기록

2026-10-24~25 구현 기록. 사용자 지시대로 mod 0.28.3 / Backend 0.19.2 / MC Java 1.21.10을 유지한다. 기존 태그와 docs/history/VERIFICATION_2026-10-24.md의 과거 검증/hash는 이번 배포물의 증거로 사용하지 않는다.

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
- 로컬 실행 증거: 스크린샷·게임 로그(`fabric/build/verification-next-stage/`)는 2026-11-20 정리 때 저장소 밖 `MineAssist-보관/fabric-build-이전자료/`로 옮겼다. 당시 실행 로그 `build/final-next-stage-check.log`, `build/final-offline-gametest.log`는 같은 정리에서 삭제했다. Git에는 포함하지 않는다.

## 2026-11-20 생존 지식·이전 버전 호환성 보완

버전을 유지한 후속 업데이트로 일반·환경 요약 149개, 제작법 1,461개, 게임 조건 자료 3,647개를 검색합니다. 이전부터 유지된 개념은 현재 버전에 유효한 범위에서 포함하고, 바뀐 제작법·광석 분포·습격 조건은 구분했습니다. Python 250개와 Java/배포 JAR/Windows 설치기 검사가 통과했으며 검색 회귀 사례 66개를 점검했습니다. 실제 8B 답변 오류와 관측 한계도 남아 있습니다. 현재 범위·근거·공유 배포 해시는 [생존 지식 확장 기록](../knowledge/SURVIVAL_CONTEXT_2026-11-20.md)과 해당 evidence 디렉터리를 참고하세요. 이번 배치의 실제 게임 UI 시연은 별도로 수행하지 않았습니다.
