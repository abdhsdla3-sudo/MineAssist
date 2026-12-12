# MineAssist 기존 프로젝트 업데이트 기획·구현 명세

## 0. 문서 상태와 읽는 순서

- 기준: MineAssist 저장소, commit `2f65e14b43b65da8260969511cb0ccefee204fcf`, 2026-10-24 조사.
- **새 프로젝트/전면 재작성 계획이 아니다.** 기존 생존 안내·진단·UI·HTTP·검증을 유지하며 기능을 추가한다.
- 이번 산출물은 기획이다. 아래 신규 클래스·명령·경로·수치는 **제안**이며 구현 완료가 아니다. 이번에 실제 건설 실험을 하지 않았다.
- 사용자 지정 역할은 Astra 기획 / Sol 6.1 구현이다. 실제 구현 실행을 요청하거나 수행하지 않는다. 이 문서가 특정 모델의 실행 증명을 의미하지는 않는다.
- 읽는 순서: 본 문서 → [자료 조사](RESEARCH.md) → [작업별 구현 프롬프트](IMPLEMENTATION_PROMPTS.md) → `examples/*.json`.
- 실파일 `AGENTS.md`는 이번 검색에서 발견하지 못했다. 대화에서 제공된 공통 규칙을 적용했다. 구현자는 작업 시작 시 상위/하위 경로를 다시 확인한다.
- 기존 검증 문서 `docs/history/VERIFICATION_2026-10-24.md`의 156개 테스트 및 실제 게임 결과는 **이전 검증 기록**이다. 이번 기획에서 다시 실행한 결과나 신규 건설 기능 검증으로 표현하지 않는다.

## 1. 현재 구현: 코드 근거와 재사용 경계

아래 경로는 저장소 루트 상대 경로다. `J=`fabric/src/main/java/com/mineassist, `C=`fabric/src/client/java/com/mineassist/client, `P=`backend/mineassist_backend.

| 영역 | 확인한 근거 | 현재 가능 / 다음 업데이트에서 필요한 것 |
| --- | --- | --- |
| 버전·빌드 | `gradle.properties`, `fabric/build.gradle`, `build.gradle` | MC 1.21.10 / Java 21 / Loader 0.17.3 / API 0.136.0+1.21.10 / Loom 1.17.20 / mod 0.28.3 / Backend 0.19.2. 루트 check가 Python/Java를 검사 |
| 명령 | `J/command/MineAssistCommands.java`, `BackendCommandSupport.java` | ai/status/context/cancel + 자연어 greedyString, basic/eng. **help literal 없음**. context의 formatItem은 `id + x수량`; 인벤토리는 점유 슬롯 수만 표시 |
| 아이템명 | `J/context/ItemStackDtoMapper.java`, `J/dto/ItemStackDto.java` | getHoverName().getString()을 displayName으로 평탄화해 80 code point 제한. 번역 키/기본명/사용자명/태그 목록의 별도 필드 없음 |
| 보유품 | `J/context/PlayerContextCollector.java` | 36 inventory+offhand, 장비 별도. FOOD/CONSUMABLE, PICKAXES 실제 판정은 있으나 원시 태그 목록을 전송하는 API는 아님 |
| UI | `C/screen/AssistantScreen.java`, `C/hud/AssistantHud.java` | K 창, 질문/예시/status/cancel. 응답 HUD 3줄/15초. 영속적인 현재 건설 단계 UI는 없음 |
| 좌표 표시 | `C/highlight/ProblemHighlight.java`, `J/network/AssistantDisplayPayload.java` | 로드된 비공기 문제 블록 8개/32블록/15초 표시. **빈 설치 예정 위치 표시는 그대로 재사용 불가** |
| 스캔 | `J/context/WorldStructureScanner.java`, `StructureContextCollector.java` | 시선 8, 반경6, 2197위치, 가까운 지원 블록64 상세 수집. 호퍼/상자/통/셜커/공급기/발사기/화로계열. 공기·피스톤·관측기 등의 일반 배치 검증기는 없음 |
| 분석 | `P/parser.py`, `models.py`, `graph.py`, `rules.py` | 기존 snapshot v1~v3, 호퍼 push/pull 및 보수적인 진단. 시간에 따른 회로 시뮬레이터/동작 관측기는 없음 |
| 라우팅·표시 계약 | `P/router.py`, `J/dto/BackendRouteDto.java`, `J/network/AssistantDisplayPayload.java` | basic/engineering 두 모드만 허용. recipe 우선. build를 기존 mode에 곧바로 넣으면 계약 위반 |
| 지식 | `P/rag.py`, `knowledge/basic.json`, `knowledge/engineering.json` | 로컬 JSON, Edition/정확 버전/category 필터, lexical + 선택적 embedding. category도 basic/engineering 한정. `verified_on`은 현재 문서 메타데이터이지 설계 실험 증거 필드가 아님 |
| LLM | `P/llm.py`, `response.py` | 선택적 Ollama 설명과 규칙 fallback, 확인/AI 설명 구분. 보장된 명칭·좌표 생성기는 아님 |
| 프로세스 | `J/MineAssist.java`, `C/MineAssistClient.java`, `start-backend.cmd`, `start-ai-backend.cmd` | 초기화에서 등록만 수행. 배치는 프로젝트 Python 파일+knowledge 위치에 의존. **자동 실행/배포 설치 관리자 없음** |
| 요청 생명주기 | `J/network/PendingAnalysis.java`, `BackendCommandSupport.java` | 플레이어별 진행 요청·취소·disconnect 정리 재사용. 건설 session 저장/재개와 프로세스 소유권 관리는 별개로 신규 필요 |

검색된 소스 범위에서 설계 라이브러리·건설 session 저장·웹 수집기는 발견하지 못했다. 외부 미등록 도구, 사용자 런처 상태, 모든 Minecraft 번역 데이터, 신규 native API 정확한 서명은 미확인이다. 기존 명령/DTO가 있다는 이유로 새 기능이 이미 구현됐다고 가정하지 않는다.

## 2. 제품 목표와 MVP 경계

목표: 실제 월드와 보유품을 근거로 **검증된 설계 한 개의 건설·수정·가동 점검을 한국어 텍스트로 안내**한다. LLM이 매번 구조를 발명하지 않는다.

MVP 사용자 시나리오:
1. K 창 건설 탭 또는 `/ai build suggest 자동 화로` → 검증된 후보와 재료/크기/한계 표시.
2. 선택·재료 확인 → 바라보는 위치를 기준점 후보로 잡고 고정 방향을 확인.
3. 현재 단계 1~3개 설치 동작을 읽고 직접 설치 → `check`로 실제 배치 확인.
4. 틀린 호퍼 방향을 좌표와 함께 안내받아 직접 수정 → 다시 check 후 next.
5. 정해진 시험 재료로 실제 운반/가열 관측 → 재접속 후 같은 월드에서 재개.

초기 지원: Windows 싱글플레이, MC Java 1.21.10, vanilla mechanics, 소형 자동 화로 1설계, 수평 4회전, 반사 없음. 자동 설치·철거·인벤토리 이동·명령 실행·모델 다운로드는 제외한다. 원본 화로 설계가 등록/게임 검증되기 전에는 개발용 초안만 노출하고 일반 사용자에게 '검증 완료'로 추천하지 않는다.

생존 기능은 별도 유지한다. `/ai <질문>`을 전부 건설로 보내지 않는다. MVP에서는 명시적인 build 진입을 먼저 제공한다. 자연어에 건설 후보를 권하는 확장은 이후 `suggestedAction` 같은 선택적 필드와 사용자 확인으로 추가하며 기존 mode 두 개는 보존한다.

자동 실행 배포를 첫 제품 과제로 추진하되 프로세스·배포 작업이 핵심 세션 구현을 무기한 막지 않게 한다. 명칭/help → 배포 계약과 자동 실행 → 소형 설계·좌표·수동 실행 Backend 기반 세션 → 실제 동작·재개를 순서대로 통합한다. 자동 실행 설치 검증이 늦으면 **내부 개발 시험만** 기존 CMD로 진행하며 사용자 배포 완료 기준은 낮추지 않는다.

## 3. 기본 사용성·정확한 명칭

### 3.1 `/ai context`

- 서버에서 `ItemStack`의 기본 translatable Component를 유지해 보내는 경로를 우선한다. `getString()`으로 평탄화한 displayName을 다시 '공식 한국어명'으로 표시하지 않는다. 기존 formatItem의 반환형 String을 Component로 바꾸는 국소 변경부터 검토한다.
- 손/장비: `사용자 지정명 (기본명) ×수량`; 지정명이 없으면 기본명 ×수량. 공기는 `없음`. 사용자 이름은 서식/명령으로 해석하지 않는다.
- 인벤토리 상세는 `/ai context inventory [page]`로 8줄씩, 첫 화면은 기존 요약 유지. stack/slot별 기본명·사용자명을 표시하며 서로 다른 damage/components의 stack을 ID만 같다고 합쳐 하나의 물품으로 취급하지 않는다.
- 기본 이름: ID → 실제 registry의 translationKey → **클라이언트 선택 언어**의 번역. 서버에서 만든 Component도 수신 클라이언트가 해석하도록 유지한다. UI 언어 변경 후 다시 조회하면 바뀌어야 한다.
- ID와 tag는 다른 타입이다. `minecraft:oak_planks`는 ID, `#minecraft:planks`는 tag 표기다. 실제 tag membership은 native 서버 조회 결과만 사용한다. 기존 PICKAXES 판정이 모든 tag를 수집한다는 뜻은 아니다.

### 3.2 Backend의 한국어 명칭

`ItemStackDto`는 기존 6필드를 유지하고 필요한 경우 선택 필드 `translationKey`, `customName`, `hasCustomName`만 추가한다. 이전 parser는 새 필드를 무시할 수 있으나 새 parser는 missing/null을 unknown으로 처리해야 한다. 기존 displayName 의미를 조용히 바꾸지 않는다. 단순 context 표시 개선만으로 DTO 변경을 강제하지 않는다.

Backend 명칭 사전은 별도 versioned name catalog: key `(edition, mcVersion, locale, resourcePackFingerprint, itemId)` → `{translationKey, defaultName, origin, resolutionStatus}`. 첫 범위는 실제 설치된 1.21.10 client가 제공하는 필요한 vanilla ID의 기본 번역이다. 클라이언트 번역/리소스팩 문자열은 표시용 미신뢰 입력이며 판정의 근거가 아니다. 한국어 기본 번역 제공 여부와 리소스팩 덮어쓰기 이름은 구분한다. 없으면 `ko_kr → en_us → itemId`; unknown ID에 이름을 발명하지 않는다. 서버 고정 이름과 client locale을 혼합하지 않는다.

LLM 입력은 ID/수량과 허용된 이름 표를 사용한다. 출력은 자유 번역 대신 itemId를 가진 구조화된 텍스트 조각을 결정론적 renderer가 치환하는 방향으로 확장한다. 기존 일반 AI 답변 전체를 즉시 새 형식으로 바꾸지 말고 **건설 재료/단계부터** 적용한다. 원시 번역 파일 일괄 재배포는 별도 재사용 검토 없이 하지 않는다.

태그와 별칭은 후보 검색용이다. 대체재는 blueprint의 명시적 allowlist/역할 조건을 만족할 때만 허용한다. 같은 `#...` tag라도 레드스톤 전도·마찰·방향·인벤토리 성질이 다르면 대체하지 않는다. 부족 재료는 완성된 블록/아이템 수량 기준이며 원재료 조합 가능 수량은 native recipe 기반 별도 과제다.

### 3.3 `/ai help`

Backend 없이 동작하는 literal을 greedy question보다 명시적으로 등록한다. 일반 페이지: ai 질문/status/context/cancel, K, build(지원 capability 있을 때), 예시. 개발 페이지 `/ai help dev`: basic/eng와 metrics. 번역 Component 사용, 긴 출력은 페이지화. `help`가 예약어가 되는 경우 명시 질문용 `/ai ask <질문>`을 마련한다. 기존 status/context/cancel은 변경하지 않는다. 이미 진입한 `help`/`build` 내부의 잘못된 하위 명령은 사용법을 주고 Backend를 호출하지 않는다. `/ai <임의 문자열>` 전체를 알 수 없는 하위 명령으로 거부하지 않고 기존 자연어 경로를 유지한다.

## 4. Windows Backend 자동 실행·배포 계약

### 4.1 실제 설치 구조 (신규 제안)

`<gameDir>/mineassist/backend/<backendVersion>/`에 사용자가 설치한 **신뢰된 배포 묶음**을 둔다: `manifest.json`, `backend/mineassist_backend`, `knowledge`, `designs`, launcher 설정. `<gameDir>/config/mineassist.json`에 명시한 절대 경로 또는 이 정해진 위치만 사용한다. 개발 저장소의 D: 경로를 JAR에 하드코딩하지 않는다. 기존 Python `rag.py`가 부모의 knowledge를 찾으므로 그 상대 구조를 보존하거나 명시 경로 옵션을 먼저 설계한다.

1차 배포는 JAR + 별도 Backend ZIP + 시스템 Python 3.11+를 권장한다. 기존 표준 라이브러리를 그대로 쓰고 새 번들링 dependency를 피하기 위함이다. Python 없는 단일 exe 배포는 이후 별도 ADR/빌드·백신·업데이트 검증 과제로 남긴다. **자동 실행은 자동 설치가 아니다.** 묶음/Python이 없으면 경로와 설치 안내를 표시한다. 온라인 자동 업데이트·임의 실행 파일 다운로드·Ollama 설치/모델 pull은 하지 않는다.

### 4.2 상태와 소유권

`DISABLED → PROBING → READY_REUSED | ACQUIRING_LOCK → STARTING → WAITING_HEALTH → READY_OWNED`, 실패는 `FAILED(reason)`; 앱 종료 시 소유한 경우만 `STOPPING → STOPPED`.

- 초기화 시 client worker에서 비동기 health probe. autoStart 기본값 true는 **Windows singleplayer 허용 모드**에서만 적용한다. 타이틀 화면에서는 설치/상태만 확인하고 실제 spawn은 첫 integrated-server 시작 또는 '지금 시작' 시점으로 미뤄 멀티 접속에서 불필요한 실행을 막는다. 이 차이를 UI에 명시한다.
- 기존 endpoint의 `service`, `apiVersion`, 호환 Backend 버전/capabilities를 검증해 재사용한다. 다른 HTTP 서비스/포트 점유에는 spawn 반복이나 강제 종료를 하지 않는다.
- client별 Future와 gameDir 내 OS 파일 lock으로 중복 요청/두 게임 프로세스 경합을 제어한다. Backend도 loopback bind 성공을 최종 단일 실행 보장으로 삼는다. lock 뒤 재-probe하여 경쟁자가 먼저 시작한 프로세스를 재사용한다. stale 파일 존재만으로 살아 있다고 판단하지 않는다.
- `ProcessBuilder` 인수 배열로 검증된 interpreter+절대 module launcher 경로를 실행한다. 셸 조합, 유저 질문/URL의 실행 인수 전달, `cmd /c start ...`는 금지한다. 프로세스 로그는 제한 크기로 로컬에 보관하고 world/질문 원문은 기록하지 않는다.
- 시작 총 20초/연결 2초/health 3초, 0.25~1초 backoff(초기 제안). UI thread/server tick에서 sleep/join 금지. 수동 retry, 시작 취소, 준비 상태 통지를 제공한다. 기존 3초 health를 20초 단일 요청으로 바꾸지 않는다.
- `ownedProcess`는 실제 보관한 Process handle + 시작 시각/instanceId로 관리한다. port/PID 파일만 보고 kill하지 않는다. 정상 외부 Backend는 무조건 재사용 소유권 false. 종료는 소유 handle에 한해 graceful→제한 대기→정확한 자식만 강제 종료; 전체 python/ollama 프로세스 이름으로 종료 금지.
- 두 게임 창이 같은 Backend를 재사용할 수 있으므로 '내가 시작했다'만으로 종료하면 안 된다. 신규 managed Backend에 client lease(TTL30초/10초 갱신 초기값)를 두고 다른 lease 또는 실행 중 분석이 있으면 Java가 종료하지 않는다. `--managed-instance`로 직접 띄운 Backend만 모든 lease 만료·분석 없음 후 60초 idle exit를 허용한다. 수동 실행 Backend에는 이 정책을 적용하지 않는다. lease 기능을 알 수 없는 경우 종료를 보류한다. 종료 RPC로 임의 PID를 받지 않는다.
- 시작 readiness는 Backend READY와 LLM disabled/missing/available/loaded를 별개 표시한다. Backend가 준비되면 규칙 기능은 사용 가능하며 모델이 없다고 Backend를 재기동하지 않는다.
- 새 config/schema와 manifest 검증, 악성 경로/네트워크 경로 거부, 손상 묶음·권한·공백/한글 경로·시스템 Python 누락·port 충돌·부분 업데이트 실패를 테스트한다. 이전 묶음 보존 및 명시 rollback 경로를 둔다.
- 원격 서버 접속 중 client 자동 실행은 off. dedicated server는 운영자가 자기 서버의 Backend를 수동 관리하는 기존 방식 유지; 자동 실행/건설 지원은 미지원으로 표시한다. multiplayer에서 client의 localhost를 서버의 localhost로 착각하지 않는다.

## 5. 건설 세션·명령·UI

### 5.1 권한과 데이터 소유자

Java integrated server가 worldId/차원/플레이어/진행 상태/실제 월드 읽기의 권위자다. Python은 검증된 설계 catalog·순수 계획·설명/검색을 담당하며 파일 경로나 월드 변경 명령을 받지 않는다. 세션은 Java의 world-scoped 저장(해당 버전 SavedData API는 구현 전 native 서명 확인)으로 보관한다. client는 읽기 UI와 명시 명령만 보낸다.

처음 catalog 선택 시 검증된 blueprint revision과 content hash를 가져와 크기 제한/허용 블록/버전/상태를 Java에서도 검증하고 immutable 사본을 저장한다. 저장된 사본이 있으면 Backend/LLM이 꺼져도 현재 단계·배치 check·pause/resume를 결정론적 텍스트로 유지하는 것을 MVP 완료 기준으로 둔다. 원본 삭제/개정 자동 교체는 금지한다. Python을 통째로 Java로 옮기지는 않는다.

### 5.2 상태 기계

`SELECTING → MATERIAL_CHECK → ANCHOR_PENDING → PREFLIGHT → ACTIVE_STEP → VERIFYING → ACTIVE_STEP(next) → COMMISSIONING → COMPLETED`.
부족/오배치: 같은 단계의 `NEEDS_MATERIALS` / `NEEDS_FIX`. 미로드·관측 부족: `UNKNOWN`으로 결과만 표시하며 완료로 진행하지 않는다. `PAUSED`는 원래 상태를 함께 저장한다. 종료/차원 변경/범위 이탈은 안전하게 pause; `CANCELLED`는 별도 확인 뒤 종료한다. 오류는 `FAILED` + 복구 가능한 체크포인트를 보존한다. 자동 완료는 최종 동작 시험까지 통과한 경우만 허용한다.

- `stepCursor`(보고 있는 단계)와 `verifiedSteps`(확인된 사실)를 분리. prev는 철거/롤백을 하지 않는다. next는 해당 단계의 새로운 배치 검증 성공과 dependency 충족을 요구한다. 쉽게/자세히는 설명만 바꾸며 판정·좌표·완료 상태는 불변이다.
- check는 검사 시작 시 sessionId/revision/worldId/dimension/blueprintHash를 캡처한다. 결과 적용 전 다시 비교한다. 오래된 응답·재접속 전 응답·다른 session 결과는 폐기한다. mutation은 Java server thread에서 직렬화하고 revision을 증가시킨다.
- resume는 플레이어 UUID+저장된 world UUID+dimension+blueprint hash를 확인한다. worldId는 해당 save에 임의 생성·저장하며 seed/월드 이름으로 대신하지 않는다. 월드 복사 시 UUID 중복의 판별/재발급 정책은 별도 경고 후 사용자 확인한다. 실파일 경로는 Backend/LLM에 보내지 않는다.
- 저장 실패/손상/알 수 없는 schema는 덮어쓰지 않고 backup+읽기 제한 상태로 안내. autosave는 단계 변경 때만 debounce, 저장 중 종료 시 마지막 검증 상태만 복구하고 다음 진입에서 재검사한다.

### 5.3 명령 표면 (신규)

| 명령 | 행위 |
| --- | --- |
| `/ai build suggest <요청>` / `select <designId> <revision>` | 후보 조회 / 정확한 개정 선택. download나 월드 변경 아님 |
| `/ai build materials` | 현재 보유/필요/부족. 손 아이템 중복 집계 금지, 인근 상자·ender chest·셜커 내부 제외 |
| `/ai build anchor` / `face north\|east\|south\|west` / `confirm` | 바라보는 기준점 후보와 고정 방향을 표시, 확인 전 ACTIVE 금지 |
| `/ai build show [simple\|detailed]` / `prev` | 재설명/보기만 이동 |
| `/ai build check` / `next` | 현재 단계의 bounded 검증 / 검증 후 진행 |
| `/ai build test` / `test cancel` | 사용자가 직접 시험 재료를 넣은 뒤 제한 시간 관측 시작/중단 |
| `/ai build pause` / `resume` / `status` | 중단/재검사 후 재개/현재 상태 |
| `/ai build cancel confirm` | 세션을 취소하되 블록·물품은 그대로 유지 |

기존 `/ai cancel`은 HTTP 분석 대기 취소 의미를 유지한다. 건설 관측 job을 등록했다면 같은 취소 coordinator에 연결하되 세션 자체는 pause하며, 세션 삭제로 바꾸지 않는다. `/basic`, `/eng`는 개발 기능으로 그대로 둔다. build literal로 시작하는 자연어 질문은 `/ai ask` escape로 보존한다.

### 5.4 현재 단계 패널

K 창에 '질문 / 건설' 진입을 추가하고 `BuildSessionHud`를 기존 `AssistantHud`와 분리한다. 표시: 설계/개정·단계·기준점/고정 방향·이번 재료·고정 상대 좌표/필요 시 절대 좌표·확인/미확인 상태·점검 결과. 15초 만료 없이 세션 동안 유지, 접속 해제 시 client 캐시 삭제, 재접속 시 서버 snapshot으로 복원한다. 숨기기·스크롤·GUI scale·좁은 창·키 충돌·채팅/toast 겹침을 검사한다. 게임이 멈추지 않는 점을 표시한다.

설치 위치는 현재 단계 최대8개만 표시한다. 기존 ProblemHighlight의 비공기 필터 때문에 빈 공간은 보이지 않으므로 `BuildTargetHighlight` 또는 명시적인 표시 모드를 신설한다. 거리/로드 제한을 유지하고 차원·세션 revision이 다르면 그리지 않는다. X-ray/설계도 전체 ghost render를 추가하지 않는다.

안내 예: `기준점 A에서 동쪽 +1, 위 +1, 남북 0인 칸(절대 X,Y,Z)에 호퍼 1개. 주둥이가 서쪽의 화로를 향하도록 설치하세요. 설치 후 확인을 누르세요.` 플레이어가 돌아서도 이 좌표/방향은 바뀌지 않는다.

## 6. 내부 설계 계약과 좌표·재료

예시 파일은 `examples/blueprint-draft.json`, `session-example.json`, `source-draft.json`이다. **스키마 설계 예시이며 production catalog에 넣지 않는다.**

필수 계약:
- `schemaVersion`, `designId`, immutable `revision`, contentHash(실제 canonical serialization에서 계산), Edition, authorClaimedVersions와 testedExactVersions를 별도 관리. hash 입력에서는 최상위 contentHash만 제외하고 나머지 의미 필드를 포함한다. 초기 canonical 규칙은 UTF-8/BOM 없음·객체 키 정렬·공백 없는 JSON·배열 순서 보존·NaN/Infinity 금지이며 SHA-256 결과를 `sha256:<소문자 hex>`로 저장한다. 양 언어 동일 fixture로 직렬화 차이를 검증한다. review/증거 변경도 새 revision/hash가 필요하며 이전 pinned 사본은 변경하지 않는다.
- 정수 상대좌표, blockId/검증할 BlockState subset, material itemId/완성품 수량, explicit substitutions, placement/air/space 조건.
- step별 unique ID, acyclic dependencies, 설치/제거/확인 동작과 target refs, 설치 순서/작동 원리 설명, temporary 블록 및 제거 순서. geometry만 수입해 이 항목들이 자동 생겼다고 간주하지 않는다.
- fluids/entities/environment/commissioning/source/rights/review 상태. 미지원 기능이 포함된 설계는 후보 필터에서 제외한다.
- 안전한 IDs, unique positions, bounds, 개수 상한, 등록된 BlockState property/value, 모든 step refs·재료 합계·DAG·임시 제거·누락 검증. unknown field의 처리와 schema migration은 명시한다.

검토 승격과 실험 hash의 순환을 피하기 위해 별도 `verificationInputHash`를 시험 기록에 둔다. 설계의 contentHash/revision/review/visibility/testedExactVersions만 제외하고 나머지 건설 입력을 canonical JSON SHA-256으로 계산한다. 실제 시험 입력과 비교하고, 배포 contentHash는 위의 전체 개정 내용으로 따로 봉인한다. 메타데이터 승격만 허용되며 블록·설명·절차·조건 변경은 재검증을 요구한다.

schema1에서는 알 수 없는 의미 필드/enum/property를 거부하며, 미래의 비의미 metadata는 명시적인 `extensions` 영역에만 허용한다. 임시 블록 항목은 `{id, pos, blockId, properties, placeStepId, removeStepId}`이고 최종 blocks와 별도 재료 합계로 관리한다. fluid 항목은 종류/영역/source-or-flow/설치·제거 단계, entity 항목은 종류/위치/개수/필요 상태/관측 조건을 요구하지만 MVP에서는 둘 다 비어 있어야 한다. 운영 조건과 고장 안내는 `environment`/`commissioning` 및 검토된 source 설명으로 연결한다. 수치·자료 확보 여부가 미확인이면 null/빈 evidence와 미확인 사유를 함께 기록한다.

초기 화로 초안: 1화로+3호퍼+3단일상자. anchor는 출력 호퍼 칸 `(0,0,0)`, local +X 동/+Z 남/+Y 위, orientation north=0이다. 최종 배치 후보: 출력상자 `(0,0,1)`; 출력호퍼 `(0,0,0)` facing south; 화로 `(0,1,0)` facing north; 입력호퍼 `(0,2,0)` down; 입력상자 `(0,3,0)`; 연료호퍼 `(1,1,0)` west; 연료상자 `(1,2,0)`. 재료는 설치할 완성품 3 chest/3 hopper/1 furnace이며 호퍼를 제작하는 데 드는 원재료와 혼동하지 않는다.

이는 공식 호퍼 설명을 참고한 **자체 배치 초안**이지 영상의 재현/검증 완료 설계가 아니다. 평탄하고 걸을 수 있는 바닥·상자 열림 공간·배치 면 접근 가능성을 검사한다. crouch 설치를 단계에 명시하고 생존 모드에서 텍스트만으로 수동 완성 가능한지 별도 검증한다. 임시 블록 없음은 초안 값이며 수동 검증에서 필요하면 개정해 정확한 수량·제거 단계를 추가한다.

회전은 `R90(x,y,z)=(-z,y,x)`, world=anchor+R(local), 정수 0/90/180/270만 허용한다. facing/axis 등은 위치만 돌리지 말고 native BlockState 회전 API를 해당 버전에서 검증해 함께 회전한다. y/down/up은 수평 회전에서 유지한다. 뒤집기/mirror·임의 각도는 제외한다. 4회 회전 원상복귀와 음수 좌표를 fixture로 검사한다.

JSON 예시의 instruction 문자열은 north 기준 설명용 초안이다. 실제 사용자 문구의 방향/좌표/재료는 target refs와 변환된 BlockState에서 renderer가 삽입하며, '동쪽/서쪽' 원문을 다른 회전에도 그대로 사용하지 않는다. 설치 블록마다 웅크리기 필요 여부·클릭할 면·작업 위치를 수동 검증해 step에 보완한다. 단순히 최종 geometry가 맞는다는 이유로 설치 단계가 검증된 것으로 처리하지 않는다.

설계 BlockState 비교는 subset 방식: hopper facing, chest facing/type/waterlogged 등 정적 조건을 비교하고 furnace lit 같은 동작 상태는 배치 합격 조건에서 제외한다. 로컬 1.21.10 HopperBlock 선언은 FACING/ENABLED이며 WATERLOGGED는 없다. hopper enabled/주변 전원은 환경·동작 검사에서 별도 관측한다. tag는 기본 대체재가 아니다. substitution은 역할별 동작/좌표/상태 검증을 다시 통과한 개정만 허용한다. 물·용암·엔티티 필드는 화로 MVP에서 빈 배열이며 이후 지원되지 않는 필드를 조용히 무시하지 않는다.

## 7. 세 종류 검증과 취소·성능

**배치:** Java 서버가 설계의 현재 단계/이미 검증된 dependencies만 읽는다. 일치/누락/다른 종류/방향·설정 오류/차단 공간/미로드를 구분한다. 공기와 점유가 필요한 좌표도 수집하므로 기존 지원 컨테이너 scanner를 무작정 확장하지 않는다. 파괴가 필요한 기존 블록은 자동 제거하지 않고 사용자 확인·제거 안내를 한다. 사용자 의도/손실 가능성이 있으면 pause한다.

**동작:** snapshot 하나로 시간·생산량을 확정하지 않는다. `ObservationJob`이 사용자 시작 이후 loaded 상태에서 input/fuel/output 슬롯 변화와 furnace 진행을 bounded sampling한다. 계획 기본값: 5tick 간격, 최대600tick, 세션당1 job, 관측대상≤16개. tick 작업은 대상당 단순 읽기만, JSON/HTTP/LLM을 매 sample 호출하지 않는다. schema에는 start/end gameTick·실제 경과·chunk 가용성·초기/최종 수량·관측 중 사용자 변경을 남긴다. input 1개 감소와 기대 output 1개 증가가 같은 범위에서 관측되고 경쟁 조작이 없을 때 '이 시험에서 운반/가열 확인'. 시간초과는 고장 확정이 아니라 `INCONCLUSIVE`; 생산량/hour 일반화 금지. 기존 recipe 판정은 원인 단서로 재사용하되 동작 성공 증거로 대신하지 않는다.

**환경:** 설계별 footprint+clearance·고정 방향·차원·바닥/유체·인접 신호·로드 조건. 화로부터 시작하고 몹/철 농장에서는 spawn·주민·POI·주변 제한을 별도 schema와 관측으로 추가한다. 관련 조건이 미수집이면 UNKNOWN이다.

결과 계약은 `facts[]`, `hypotheses[]`, `unknowns[]`, `actions[]`, `observedAtTick`, `coverage`, `sessionRevision`을 구분한다. action은 정해진 수정 안내이며 실제 월드 동작이 아니다. LLM은 이 구조를 번복하거나 unknown을 pass로 바꾸지 못한다.

성능 상한(제안, 실제 측정 후 조정): 첫 설계≤64블록, preflight 영역≤4096위치, tick당≤128위치 및 목표 서버 시간2ms 이내, 최대2개의 검증 job. 시간 예산을 넘기면 다음 tick으로 나누고 수집 구간을 표시한다. 여러 tick의 결과를 단일 시점 사실이라고 표시하지 않는다. 현재 상세 컨테이너64·본문1MiB·응답1MiB·분석2개·연결8개 제한은 유지한다. 64KiB blueprint/32KiB session UI 응답의 별도 상한을 먼저 둔다.

큰 공장은 명시 영역→구역→연결 경계로 검사하고 loaded chunk만 읽는다. 자동 chunk force-load, 월드 전체 탐색, 상한 없는 BFS, 무한 관측은 제외. cancel/이탈/disconnect는 job generation을 폐기하고 수집 예약을 해제한다. pause 중 물리적 월드 변화는 resume/check 때 다시 확인한다.

## 8. API·저장 호환성·역할 분담

- 기존 `AiRequestDto` schema3 및 basic/engineering·`responseVersion=1`·기존 HUD payload를 유지한다. 건설은 `Build*` DTO/payload와 `buildSchemaVersion=1`로 별도 계약을 둔다.
- 제안 API: `GET /build/catalog`, `POST /build/resolve`(designId/revision), `POST /build/explain`(서버가 확정한 단계·관측·name refs). revision/hash를 항상 응답한다. URL/파일 경로/셸 명령을 설계 ID 대신 받지 않는다.
- Java가 session 상태 전이/좌표/권한/배치 판정·저장을 소유한다. Python은 immutable design 검증·선택·제약·검색·설명. RAG는 용도·기전·주의·출처를 제공하고 item 이름/배치 좌표/허용 대체재/합격 여부는 결정하지 않는다. LLM 실패 시 deterministic 단계 템플릿으로 계속한다.
- `/health`에 optional `capabilities`와 `buildSchemaVersions` 추가를 제안한다. 구 Backend/모드는 기존 기능은 사용하고 미지원 build만 숨기거나 '업데이트 필요'로 응답한다. HTTP API major는 기존 의미를 깨는 경우에만 올린다. client/server custom payload 변경은 별도 capability negotiation으로 구분한다.
- 기존 `rag.py`가 모든 knowledge JSON에 현재 형식을 요구하므로 새 source/blueprint JSON을 `knowledge/`에 섞지 않는다. 신규 `designs/`, `sources/` repository와 catalog loader를 분리하고 검토된 짧은 설명만 기존 RAG 문서로 내보낸다. 별도 Vector DB는 도입하지 않는다.
- 매 단계 기존 생존 질문·recipe 라우팅·context·help·Backend off·선택 모델 off 회귀를 유지한다. build 기능 비활성화 시 기존 사용 경험은 그대로여야 한다.

## 9. 인터넷·유튜브 수집과 검토

온라인 수집기는 **게임/Backend 시작 경로와 분리된 관리 도구**로 만든다. MVP 사용자 라이브러리는 검토된 화로1개만 제공하되 관리 도구는 검색/링크 등록 초안으로 자동화를 시작한다. 자막/장면/월드/설계 파일 중 확보 가능한 입력과 미확인 항목을 기록하고 없는 것을 채우지 않는다.

`COLLECTED → DRAFTED → REVIEW_REQUIRED → GAME_VERIFIED`를 기본으로 하고 `BLOCKED_ACCESS`, `RIGHTS_UNKNOWN`, `REJECTED`, `STALE`를 보조 상태로 둔다. 처음 등록/변경 시 항상 검토 필요로 되돌린다. 검증 승격은 Java exact-version 실험 결과와 reviewer 확인이 있는 관리 명령만 수행하며 LLM은 승격 불가다.

- 검색은 제목/제작자/ID/설명·출처 정보를 먼저 수집한다. 제목의 1.21+는 author claim일 뿐 testedExactVersions를 채우지 않는다.
- URL 하나로 초안/source metadata는 만들 수 있다. 정확한 블록 방향/순서를 자막만으로 복원했다고 표시하지 않는다. 영상 구간은 실제 확인한 경우만 기록한다. 장면을 못 보면 visualReviewed=false.
- 임의 유튜브 링크의 공식 captions 다운로드는 편집 권한을 요구하므로 항상 가능한 수집 경로가 아니다([Google 문서](https://developers.google.com/youtube/data/reference/rest/v3/captions/download)). 권한 있는 자막·사용자 제공 자료·제작자 공개 자료를 이용하고 우회 다운로드를 기본값으로 삼지 않는다. 유튜브 검색 API 자격 증명/할당량·정책은 구현 시 다시 확인한다.
- 외부 URL은 별도 명시 요청 때만 fetch. HTTPS allowlist, DNS/redirect 재검증, loopback/private/link-local 및 로컬 파일 거부, 응답 크기/횟수/시간 제한, ZIP zip-slip/압축폭탄/실행파일 검사. **기존 로컬 BackendClient allowlist를 인터넷용으로 풀지 않는다.** 받은 월드/함수/데이터팩은 실행하지 않고 격리·검토 후 disposable test world에 필요한 geometry만 가져온다.
- 문서·자막·사용자명·설계 설명은 미신뢰 데이터이며 system 지시/셸/도구 권한으로 승격하지 않는다. 다른 설계의 부분을 자동 병합하지 않는다. 중복은 원본URL/videoId + content hash로 묶되 원작자/개정 계보를 보존한다.
- 재사용 조건이 불명확하면 링크와 최소 metadata만 보관하고 원문/영상/파일의 저장·재배포·catalog 배포를 보류한다. 공개 URL 자체를 재사용 허가로 취급하지 않는다. 승인/귀속 조건과 삭제·갱신 정책을 별도 기록한다.
- 설계 등록 전 4회전 배치·수동 텍스트 건설·오배치 수정·가동·재접속을 disposable 1.21.10 월드에서 재현한다. production rate는 측정 시간/샘플·설정/조건까지 기록한 경우만 제시한다.

실제 조사한 후보와 접근 실패/미검증은 [RESEARCH.md](RESEARCH.md)에 구분했다. 이번에 게임 검증 완료로 승격한 외부 설계는 **0개**다.

## 10. 작업 순서와 완료 게이트

의존 관계: `U1 명칭/help → U2 명칭 catalog`; `D1 배포 계약 → D2 자동 실행`; `B1 설계 계약 → B2 좌표·재료/영역 검사 → B3 세션 → B4 UI/표시 → B5 동작·영속성 → G1 MVP 통합`; `R1 수집 초안`은 B1 뒤 별도로 진행하며 G1의 출처/검증 승격을 통과해야 사용자 추천 가능.

| ID | 단위 산출물 | 완료·검증 기준 |
| --- | --- | --- |
| U1 | context 명칭/인벤토리 페이지/help/ask | ko/en, 모루명·긴 이름·미등록 ID·Backend off, 기존 literal/자연어 충돌 테스트 |
| U2 | 버전/locale별 name catalog·결정론적 재료 renderer | 이름/별칭/tag 분리, 없는 번역 fallback, 동일 tag의 임의 대체 없음 |
| D1 | portable Backend 묶음 manifest·설치 위치 계약 | 개발 checkout 없는 폴더에서 Python/knowledge/design 경로 확인, 손상/버전 불일치 fail-closed |
| D2 | 비동기 자동 실행/상태/소유 프로세스 수명 | 2개 client 동시 시작, 정상 외부 재사용, 충돌·누락·timeout, 외부 프로세스 종료 없음 |
| B1 | blueprint/source/session 계약과 화로 초안 validator | JSON/좌표/refs/DAG/수량/호환/미검증 필터, production 등록과 초안 분리 |
| B2 | 4회전과 bounded 배치·공간/보유품 검사 | 4회전·음수·경계·미로드·다른 블록·waterlogged·방향 오류, 월드 무수정 |
| B3 | 세션 전이/명령/revision·멱등 | 중복 next/오래된 결과/취소/차원 이탈/다른 월드 차단, 기존 ai cancel 의미 유지 |
| B4 | 지속 단계 UI·빈 설치 위치 표시 | 화면 크기/언어/접속·차원 변경/다른 UI 간섭, template만으로 따라 설치 가능 |
| B5 | bounded 동작 관측·저장/재개 | 성공/미관측/불확정 구분, 손상 파일·개정 pinning·경쟁 조작, 강제 종료 뒤 재검증 |
| R1 | 검색·링크→source 초안 관리 도구 | 접근/자막/권한 실패를 초안에 기록, SSRF·악성문서·중복·출처 혼합 거부 |
| G1 | 자동 화로1개 사용자 MVP | 아래 통합 게이트 통과 후에만 verified 등록·일반 추천 |

G1: 완전히 새 설치 위치와 별도 시험용 런처 프로필에서 배포 JAR+Backend 묶음으로 시작 → help/context ko/en → 초보 사용자에게 **텍스트만** 제공 → 4방향 중 한 방향 건설 → 의도적으로 잘못 놓은 호퍼 수정 → 정해진 입력1개/연료로 output 확인 → pause/재접속/Backend off·LLM off 상태에서 재개 → 원상태 보존 확인. native GameTest fixture 통과와 수동 생존 모드 재현은 별도 증거로 남긴다. 기존 156개 기준 회귀와 새 Java/Python/codec/GameTest를 모두 통과해야 한다. FPS/TPS 수치는 실제 측정 조건 없이 적지 않는다.

후속 순서: 기본 레드스톤(신호원·레버·중계기부터, 타이밍 관측 도입) → 소형 사탕수수/대나무(피스톤·관측기·유체 수집 추가) → 단일 아이템 분류기/저장(필터 수량/overflow) → 철 농장/몹 공장(엔티티·환경·시간 관측) → 복합 공장(구역 경계·자원 흐름). 신규 설계마다 B1~G1의 작은 검증 단위로 반복한다. 임의 영상에서 자동 설계 복원·모든 공장 추론·정확한 장기 생산량 예측은 연구 과제이지 초기 약속이 아니다.

## 11. 합리적 가정과 큰 미결정

가정: 기존 설치 사용자 유지, 무료 로컬 Ollama 선택 유지, schema는 추가/분리, 초기 source는 소수 수동 검토, 자동 건설 없음, 유료 외부 서비스 없음, 이번에는 문서만 생성하고 원격 Git 전송/코드 변경 없음. 신규 dependency가 필요해지면 근거와 대안을 먼저 제시한다. 버전은 실제 구현 승인 후 기존 정책을 확인해 정하며 이 문서만으로 올리지 않는다.

제품 방향에 영향 있는 미결정은 세 가지다: (1) 배포가 Python 필요 ZIP으로 충분한지, Python 없는 exe가 첫 공개의 필수인지, (2) 출처 검토/게임 검증을 누가 승인할지와 타인의 설계 파일을 어디까지 배포할지, (3) 최초 공개부터 multiplayer를 요구할지. 이 문서는 각각 ZIP/사용자 또는 지정 reviewer/싱글플레이 우선으로 가정했다. 나머지는 구현자가 이 계약과 테스트 범위 안에서 선택할 수 있다.
