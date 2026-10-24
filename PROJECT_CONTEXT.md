# MineAssist 프로젝트 컨텍스트

## 목표

MineAssist는 Minecraft Java Edition의 실제 플레이어 및 월드 상태를 읽고, 결정론적 분석과 Minecraft 지식 RAG 및 LLM을 결합하여 현재 게임 상황에 맞는 도움을 제공하는 Context-Aware AI Assistant다.

핵심 흐름은 다음과 같다.

```text
Minecraft Context
→ 필요한 데이터 선택
→ 구조화 및 결정론적 분석
→ 관련 지식 검색(RAG)
→ LLM reasoning 및 사용자 설명
```

## 사용자 인터페이스

최종 사용자는 `/ai <질문>` 하나를 사용한다. 내부 Intent Router가 Basic Assistant와 Engineering Assistant를 분기한다.

- Basic: 생존, 아이템, 블록, 장비, 광질·네더 준비 평가
- Engineering: Hopper, Chest, Furnace 및 Redstone·자동화 구조 진단

개발 중에는 `/basic`, `/eng` 명령을 별도로 둘 수 있다.

## 아키텍처

```text
Minecraft Java Edition
→ Fabric Mod
→ localhost HTTP/WebSocket + JSON
→ Python AI Backend
→ Rule Engine / RAG / LLM
→ Fabric Mod
→ Chat / HUD / Block Highlight
```

Fabric은 게임 UI, 명령 등록, authoritative context 수집, DTO·JSON 변환, Backend 통신과 결과 표시를 담당한다. Python은 Intent Router, World Parser, Structure Graph, Rule Engine, RAG, LLM Provider와 Response Generator를 담당한다.

초기 대상은 Single-player다. BlockEntity 및 Inventory는 integrated server의 common/server-side logic에서 정확하게 읽으며, client-only 상태로 추측하지 않는다.

## 데이터와 분석 원칙

- 전체 월드를 LLM에 전달하지 않는다.
- 질문이 들어왔을 때 필요한 Sensor만 선택한다.
- 매 tick 전체 Scan·직렬화·AI 분석을 수행하지 않는다.
- Raw State를 Filtered State, Structured State, Semantic Graph 순서로 변환한다.
- 확실한 mechanics는 Rule Engine에서 결정론적으로 판단한다.
- Java Edition과 Bedrock 지식 및 버전별 mechanics를 혼합하지 않는다.
- Backend나 LLM이 꺼져 있어도 Minecraft는 정상 실행되어야 한다.
- 초기에는 Fine-tuning, 장기 Memory, 전체 월드 지속 Scan을 구현하지 않는다.

## 단계별 개발 계획

1. Fabric project 실행 확인
2. `/ai status`
3. Player Context 수집
4. 개발용 `/basic`, `/eng`
5. 바라보는 블록 및 Hopper/Chest/Furnace 주변 Scan
6. BlockState/BlockEntity/Inventory DTO 변환
7. JSON serialization
8. Fabric→Python localhost echo/health check
9. Python World Parser
10. Structure Graph
11. Rule Engine: `HOPPER_LOCKED`, `NO_FUEL`, `OUTPUT_BLOCKED`
12. Basic RAG
13. Engineering RAG
14. LLM 연결
15. 구조화된 AI Response
16. Chat/HUD 표시
17. 문제 Block Highlight
18. Intent Router와 `/ai <질문>` 통합
19. Performance instrumentation
20. 지원 구조 확장

## 현재 범위

- 프로젝트 버전: `0.28.3`
- 대상 Minecraft: `1.21.10`
- 검증 환경: Fabric Loader `0.17.3`, Fabric API `0.136.0+1.21.10`, Java `21`
- Phase 1~11 구현
- Python Backend는 health/echo/parse/graph/analyze/retrieve API를 구현. 지식 검색은 기본 키워드, 선택적 로컬 임베딩+메모리 내 cosine index. 외부 Vector DB 미사용. 선택한 로컬 Qwen3의 실제 게임 내 Basic/Engineering 추론을 검증했으나 폭넓은 답변 품질과 실제 임베딩 모델 검색 품질은 미검증
- `/ai status`는 모드 버전·비동기 Backend 연결·선택한 로컬 Ollama 모델의 설치/메모리 로드 상태를 구분. 읽기 전용 조회이며 설치/추론을 유발하지 않음
- `/ai context`는 서버 권한 상태에서 위치, 체력, 허기, 손 아이템, 인벤토리와 방어구를 수집해 요약 표시
- 개발용 `/basic <질문>`, `/eng <질문>`은 요청 모드를 분리하고 Backend `/assist` 결과를 채팅에 표시
- `/eng`는 8블록 이내의 시선 블록을 기준으로 반경 6블록의 Hopper, Chest, Furnace를 서버에서 스캔
- 스캔 결과를 좌표, 정렬된 BlockState 속성, BlockEntity 종류, 컨테이너 크기와 사용 슬롯 DTO로 변환
- BlockState 속성은 Minecraft Property의 표준 문자열로 직렬화하며 실제 상자의 `type=single`을 월드 테스트로 검증
- Furnace 인벤토리는 `input`, `fuel`, `output` 슬롯 역할을 구분
- 일반 화로는 서버 RecipeManager의 실제 SMELTING 제작법 존재를 inputHasSmeltingRecipe로 관측. v3에 추가한 선택적 boolean/null이며 이전 스냅샷 누락은 unknown. 없는 제작법 입력은 INVALID_SMELTING_INPUT으로 구분하고 NO_FUEL 중복을 피함. 출력 공간/모든 제작법/진행 가능성은 미판정
- 요청 JSON schema version은 `3`이며 아이템별 `maxStackSize`와 플레이어 `supplies`를 포함. Backend는 v1/v2도 읽으며 누락된 최대 스택 크기/휴대품 속성은 추측하지 않음
- supplies는 FOOD+CONSUMABLE component의 음식 수, PICKAXES tag의 사용 가능한 곡괭이 수, vanilla 횃불/영혼 횃불 수, 내구도 10% 이하 곡괭이 존재를 실제 서버 상태에서 수집. 36개 인벤토리+보조손만 집계하며 주손은 중복 계산하지 않음. Basic 생존 질문은 실제 수량과 보수적 점검 제안을 사용. 음식 부작용/채굴 등급/다른 조명/위험 안전성은 판정하지 않음
- Gson은 Minecraft 제공 버전을 사용하고 별도 JSON dependency를 추가하지 않음
- Fabric은 `127.0.0.1:8765`의 `/health`, `/echo`를 Java `HttpClient`로 비동기 호출하며 실패 시 게임을 중단하지 않음
- Fabric Backend URL은 로컬 HTTP origin만 허용하며 잘못된 사용자 설정은 비동기 오류로 처리. 원격 전송/redirect/과대 응답/잘못된 health JSON을 독립 HTTP 모의 서버 테스트로 검증
- 응답 헤더 이후 본문 지연에도 전체 요청 deadline을 적용하고 전송을 취소. health/echo/route 3초, assist 65초. start-backend.cmd는 UTF-8/CRLF, --check는 Python/채팅 모델 설정만 검사하며 실제 서버/모델은 실행하지 않음
- World Parser는 schema version, 모드, Player/Structure/BlockEntity/Inventory 필드를 검증하고 불변 dataclass로 변환
- Structure Graph는 Hopper facing push와 바로 위 인벤토리 pull 관계만 연결하고 누락된 연결을 추측하지 않음
- `/analyze`는 Rule Engine 근거와 대상 좌표를 반환. Furnace 삽입과 큰 상자의 부분 스냅샷은 OUTPUT_BLOCKED 판정에서 제외
- `/retrieve`는 한 번 로드한 UTF-8 지식에서 Edition/버전/모드로 필터링하고 키워드 점수로 정렬. 결과 없음은 추측하지 않음
- Engineering 검색에는 실제 Rule Engine finding code를 추가해 모호한 질문에도 관련 mechanics를 선택
- 임베딩 모델은 채팅 모델과 별도 명시해야만 활성화. 기본 비활성. 공개 지식을 시작 시 한 번 인덱싱하고 질문/규칙 코드만 임베딩하며 raw 월드/인벤토리를 전송하지 않음. 인덱싱/질문 실패, 불량 벡터/모델 불일치는 키워드 fallback. 초기 cosine threshold 0.6은 실제 모델로 미평가
- LLM은 기본 disabled이며 환경 변수로 로컬 Ollama를 설정. 요청 timeout·응답 크기 제한·외부 redirect 차단. health는 설치/로드를 확인하되 실제 추론 성공은 보장하지 않음. 이후 사용자의 명시적 승인으로 공식 Ollama 0.40.9를 설치했고 사용자가 qwen3:4b-instruct-2507-q4_K_M 다운로드 완료. 모델 위치 D:\AI\OllamaModels, 로컬 전용 OLLAMA_NO_CLOUD=1. 임베딩 모델 설치는 여전히 보류
- Phase 15 `/assist`는 규칙 분석·검색·선택적 LLM 설명을 구조화. 코드와 좌표는 규칙 결과만 사용, LLM 미설정/오류는 한국어 fallback
- Phase 16 채팅과 HUD 표시: 응답·제안·문제 좌표 최대 8개·출처·제한을 채팅에 표시. HUD는 최대 3줄/15초, 차원 변경과 접속 종료 시 초기화. 플레이어별 분석 1개, 질문 500자, HTTP 응답 1MiB 제한
- 개발용 Context 채팅은 디버그 모드에서만 표시. 기본 제안은 3개, 출처는 제목 링크로 합치며 알려진 Minecraft HTTPS 출처만 클릭 가능. 모드와 모델 상태 라벨을 한국어/영어로 현지화
- HUD 긴 답변은 채팅 안내를 표시. 좁은 창에서 toast 영역을 확보하고 패널 밖 텍스트를 clip. 검증 후 비거나 과대한 LLM 설명은 규칙 fallback을 유지
- 분석 대기 상태는 접속 종료/서버 종료 시 정리하고 이전 요청의 callback은 새로운 요청을 해제하거나 표시하지 않음. 직접 Basic/Engineering 명령의 수집 예외도 대기를 해제. 시선 대상이 없는 반복 요청 후 정상 재요청을 월드 테스트로 검증
- Phase 17 초기 문제 위치 표시는 주황색 파티클로 블록 모서리를 15초 표시. 최대 8블록, 거리 32블록, 로드된 비공기 블록만 처리. 전용 wireframe/X-ray 렌더러가 아니며 파티클 설정에 따라 안 보일 수 있음. 서버는 응답 좌표가 실제 스캔 목록에 있는지 검증
- `-PclientGameTests :fabric:runClientGameTest`는 테스트 전용 싱글플레이 월드에서 실제 Player/BlockEntity 수집과 Backend 왕복·채팅/HUD를 검증. 배포 JAR에 테스트 코드는 포함하지 않음
- Backend를 종료하고 `-PofflineGameTests`를 더하면 health/Basic/질문 분기의 실제 연결 실패, 재시도 대기 해제, 허위 HUD 없음과 월드 작업 지속을 검증
- 실제 Nether 차원 이동 중 HUD/문제 표시 초기화 검증. 배포 JAR 검사로 실제 metadata와 client/common entrypoint, 한국어 UTF-8, 번역 키, 외부 모드/테스트 코드 미포함, 정확한 1.21.10 버전 제한을 확인
- Phase 18 `/ai <질문>`은 질문만 `/route`에 보내 Python 키워드 Intent Router로 분기한 뒤 필요한 Context를 수집. Basic은 주변 구조 스캔 없음. `/basic`, `/eng`는 명시적 모드 선택으로 유지
- Phase 19는 스캔 블록 수·관련 블록 수·스킵 수, scan/context/serialization/HTTP/total 시간과 Backend graph/rules/retrieval/LLM 시간을 측정. `-PdebugMetrics`로 개발 표시 활성화. 그래프는 요청 내 재사용
- 안정성 보강: 불변 snapshot mapping, 인벤토리 슬롯 검증, HTTP 연결 8개/읽기 5초 제한, JSON 깊이·숫자 검증. Hopper push/pull은 각각 보존하며 다른 호퍼가 잠긴 호퍼에서 당길 수 있는 경우를 처리
- 호환 실행은 `-PcompatModsDir=<경로>`에서 Sodium만 전용 실행 폴더에 준비하며 결과 JAR에는 포함하지 않음
- Phase 20 첫 확장: BARREL(minecraft:barrel)의 실제 27슬롯 인벤토리 수집·검증, 호퍼 push/pull 그래프와 가득 찬 목적지 규칙을 지원. 통 방향을 호퍼 운반 방향으로 혼동하지 않음. 통/나무통/배럴/barrel 질문 분기와 실제 월드 검증 추가. 큰 상자는 계속 보수적으로 제외
- Phase 20 화로 계열 확장: BLAST_FURNACE/SMOKER 스캔과 실제 BLASTING/SMOKING RecipeManager 조회. optional inputHasCookingRecipe 추가, 기존 일반 화로 inputHasSmeltingRecipe와 schema v3 호환 유지. 불량/상충 관측과 BlockEntity 종류 불일치 거부. INVALID_SMELTING_INPUT 코드는 호환성 유지하며 세 장치의 잘못된 입력에 사용. 장치로의 generic OUTPUT_BLOCKED는 제외하고 장치에서 호퍼로의 추출은 output 슬롯만 사용
- 대형 구조 제한: 읽는 위치 2197개는 유지하되 가까운 지원 블록 64개만 DTO/인벤토리/제작법 수집. omittedBlockCount/skippedBlockCount를 schema v3 선택 필드로 전달해 답변/LLM prompt에 명시. 시선 대상은 거리 0으로 우선. 아이템 표시 이름은 유니코드 코드포인트 80개, echo/assist 발신 본문은 UTF-8 1MiB 제한. 스캔 범위가 부분적이어도 전체 정상으로 오인하지 않음
- `/ai cancel`은 PendingAnalysis identity와 현재 HTTP future를 취소. 이전 callback이 새 요청을 해제하거나 표시하지 못하게 함. 미래 attach도 취소 상태를 따르며 접속/서버 종료 때도 전송 취소. 표시된 과거 HUD는 유지, Backend/모델의 원격 작업 중단은 미보장. Java socket 회귀 테스트로 Future 취소가 실제 HTTP 연결에 전파되는지 검증
- K 단축키 질문 창 추가: 기존 /ai 경로로 500자 질문 전송, 예시 선택, Backend/모델 상태와 분석 취소. vanilla EditBox/Button 사용, 추가 dependency 없음. 단축키는 조작 설정에서 변경 가능, 게임은 멈추지 않음. 입력 제한·빈 질문·창 크기 변경 보존·실제 전송을 Client GameTest로 검증
- Windows 연결 과부하 회귀: 거절 시 미수신 헤더로 인한 간헐적 WinError 10053 재현. 새 스레드 없이 최대 8KiB/50ms 헤더만 소진 후 503 전송, 거절 응답 쓰기에도 timeout 적용. 무응답 거절 연결이 다음 요청을 장시간 막지 않는지 반복 검증
- 선택 모델 실행기 start-ai-backend.cmd 추가: 기존 실행기를 재사용하며 선택한 Qwen3/로컬 주소/60초 timeout을 해당 프로세스에 설정. 기본 실행기는 disabled 유지. context 8192/생성 512토큰/keep_alive 2분, 모델명·role·잘림 검증 실패는 규칙 fallback. -PmodelGameTests는 설치된 실제 모델의 Basic/Engineering 생성과 규칙 좌표 보존을 별도 검사하며 설치·다운로드하지 않음
- 실제 모델 첫 테스트에서 체력 7/20인데도 준비가 충분하다고 말하는 품질 문제 관측. 생존 prompt에 결정론적 휴대품 점검/경고 추가, 낮은 체력 관측값과 회복 권고는 생성 답변 앞에 고정 유지. 구형 supplies 누락 시에도 실제 낮은 체력 경고 유지. 전체 모델 문장에 대한 의미 검증은 아니며 정확성 보장하지 않음. 고정 문구 포함 UTF-16 4000단위 초과는 원래 규칙 답변 fallback
- 생성 답변 표시를 확인/AI 설명으로 구분. Basic 관측값·휴대품과 낮은 체력 경고, Engineering 규칙 요약/미확인 한계를 항상 앞에 유지하고 assessment로 모델에 전달. 호퍼 enabled=false를 레드스톤 전원 없음으로 잘못 풀이하지 않도록 지시 보강. 반대 내용을 말하는 모의 모델에서도 확인된 진단·문제 좌표를 덮어쓰지 못하는 회귀 테스트 추가. 모델 설명 자체의 의미 정확성 검증은 아님
- Python 모델 통신의 socket timeout 재시작 문제 재현 후 공통 DeadlineHTTPHandler로 보강. 연결 시점의 monotonic 마감 시간을 매 원시 읽기/전체 쓰기에 적용, 채팅·상태·임베딩이 공유하며 타이머 스레드/새 dependency 없음. 느린 헤더·본문·chunked 및 정상 chunked 검사, BadStatusLine 등 HTTPException은 provider 실패로 변환. OS DNS/스케줄링 지연과 원격 모델 실행 중단까지 보장하지 않음
- Phase 20 셜커 상자 확장: 기본색+16색 vanilla ShulkerBoxBlock을 SHULKER_BOX로 분류, shared minecraft:shulker_box Entity/27개 container 슬롯 검증. 호퍼 push/pull·full 목적지 규칙 재사용. 활성 hopper push의 셜커 상자 아이템은 SHULKER_NESTING_REJECTED warning/rejectedSlots로 별도 표시, 일반 아이템까지 운반 불가로 단정하지 않음. 한국어/영어 분기·공식 지식 추가. 휴대한 아이템 내부·덮개 충돌·비교기/자동 설치파괴 회로는 미분석
- 회귀 테스트 후반 Nether 이동 직후 종료에서 Fabric Client GameTest NetworkSynchronizer의 10초 대기 오류 1회 관측, 같은 코드 재실행은 통과. 동기화 검사를 끄지 않고 차원 초기화 검증 뒤 종료 전 20tick을 진행해 후속 패킷 처리 여유를 줌. 실제 런처에서 재현된 충돌로 단정하지 않으며 간헐성 추가 확인 필요
- Phase 20 공급기·발사기 확장: DROPPER/DISPENSER vanilla 블록과 각 BlockEntity의 실제 9개 container 슬롯을 수집/검증. 호퍼 push/pull과 full 목적지 규칙 재사용. 장치 facing/triggered에서 자체 운반 edge나 발사 성공을 추정하지 않음. 신호 펄스 이력·아이템별 발사/설치/사용은 미지원이며 기존 engineering limitation에 합쳐 응답의 8개 제한 유지. 한국어/영어 질문 분기·공식 지식 추가
- Backend HTTP 경계 보강: loopback bind/Host+실제 포트만 허용, Origin 및 Sec-Fetch-Site none 이외의 웹 API 요청과 preflight 거부. POST는 단일 application/json·Content-Length 요구, 중복 길이/Transfer-Encoding/과대 숫자 거부. 기본 Fabric 클라이언트는 기존 헤더 유지. 로컬 악성 프로세스를 막는 인증이 아니며 서버를 인터넷에 공개하지 않음
- 수신 deadline 보강: 공통 DeadlineSocket으로 accepted socket 소유권을 작업 스레드에 넘겨 헤더·본문 수신 전체에 5초 적용. slow trickle 재현 테스트는 수정 전 실패/수정 후 통과. 수신 마감과 분석/응답을 분리해 완전 수신 후 늦은 분석 응답도 유지, 응답은 일반 5초 소켓 timeout. 만료 연결의 8개 슬롯 반환·기존 outgoing 채팅/상태/임베딩 deadline 회귀 검증. 타이머 스레드/새 dependency 없음
- 루트 Gradle base/check/assemble 검증 경로 추가: check는 Backend unittest와 fabric:check 모두 의존, assemble은 fabric:assemble 의존. 실제 모델은 테스트 자식 프로세스에서 disabled/embedding 미설정. verify-project.cmd는 Python/Backend 설정 검사 후 전체 check/build 실행, 외부 작업 폴더에서도 동작하며 오류 코드 전파. 잘못된 JAVA_HOME/Backend provider의 실패 경로도 검증. 실제 게임 테스트는 별도 opt-in 유지, 새 CI 서비스/외부 dependency 없음

## 작업 원칙

후속 업데이트(2026-10-24~25)는 [docs/next-stage/PROGRESS.md](docs/next-stage/PROGRESS.md)를 먼저 읽는다. 기존 버전을 유지하며 명칭/help·Backend ZIP/자동 실행·검증 catalog 미리보기·배치/재료 검사 및 session 상태 core를 추가했다. 실제 설계 등록은 0개이며 사용자용 단계별 건설·가동 관측·저장/재개는 아직 미완성이다. 과거 156개/모델 성공 기록과 후속 검증 결과를 혼동하지 않는다.

- 매 작업 전에 현재 구조와 변경 상태를 확인한다.
- 한 번에 요청된 Phase만 구현한다.
- 기존 구현 패턴을 우선하고 Mixin은 최소화한다.
- 추측으로 Minecraft API를 사용하지 않는다.
- 불필요한 dependency와 관련 없는 변경을 추가하지 않는다.
- 변경 후 가능한 테스트, 빌드, 린트, 타입 검사를 수행한다.
- 소스 버전을 파일 복제로 보존하지 않고 향후 Git commit, branch, tag로 관리한다.
