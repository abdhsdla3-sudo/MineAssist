# 세부 구현과 개발 명령

세부 동작과 개발 명령을 보관한 참고 문서입니다. 프로젝트 소개는 [README](../../README.md), 첫 설치는 [설치 안내](../../GETTING_STARTED.md), 개발·재현은 [개발 환경 문서](../DEVELOPMENT_ENVIRONMENT.md)를 확인하세요.

**최신 설치 파일:** [GitHub Releases에서 다운로드](https://github.com/abdhsdla3-sudo/MineAssist/releases/latest)

**최종 보고서:** [PDF](../../docs/report/MineAssist-최종보고서.pdf) · [Word](../../docs/report/MineAssist-최종보고서.docx) · [개발 환경과 실행 방법](../../docs/DEVELOPMENT_ENVIRONMENT.md)

Minecraft Java Edition **1.21.10**용입니다. 처음 사용하는 분은 Release의 설치 안내를 따라 주세요. 4B 모델 포함 전체 묶음은 용량 제한으로 두 파일로 나뉘어 있으며, 함께 제공하는 `Join-MineAssist.cmd`로 합칠 수 있습니다. `Source code` ZIP은 설치 파일이 아닙니다.

MineAssist는 Minecraft Java Edition의 실제 플레이어 및 월드 상태를 활용하는 Context-Aware AI Assistant 프로젝트입니다.

서바이벌 초보자에게 현재 준비 상태를 안내하고, 레드스톤 학습자에게 명시한 NOT·AND·OR 목표와 실측 입출력의 차이를 설명하는 방향으로 확장했습니다. `/ai logic`에서 입력과 출력 지정 → 측정 → 진리표 비교 → 수정 후 재검사를 진행합니다. [발표 준비 정보와 실험 자료](../../docs/presentation/README.md)에 LLM의 역할, 가중치 학습과 프롬프트 조정의 구분, 시연 절차와 한계를 정리했습니다.

현재 구현 범위는 Phase 1~11, Phase 12~13의 지식 검색(키워드/선택적 로컬 임베딩), Phase 14~17의 Ollama 연결·구조화 응답·채팅/HUD·문제 위치 표시, Phase 18~19의 질문 분기·성능 측정, Phase 20의 통·용광로·훈연기 초기 확장입니다.

- Minecraft Java Edition 1.21.10
- [설치와 첫 실행 안내](../../GETTING_STARTED.md)
- Windows x64 간편 설치 EXE와 기존 JAR/Backend ZIP 수동 설치를 제공합니다.
- [다음 업데이트 구현 상태·검증·남은 범위](../../docs/next-stage/PROGRESS.md): 명칭/help, Backend ZIP·자동 실행, catalog 미리보기와 건설 검사 기반. 단계별 건설 전체는 아직 미완성입니다.
- [v0.28.3 첫 배포 검증 기록(2026-10-24)](../../docs/history/VERIFICATION_2026-10-24.md)
- Fabric Loader 0.17.3
- Fabric API 0.136.0+1.21.10
- Fabric 기반 프로젝트 구성
- `/ai status` 명령
- `K` 단축키 질문 창: 500자 질문, 광질/구조 예시, 상태 조회와 대기 취소 (조작 설정에서 키 변경 가능)
- `/ai context` 플레이어 Context 확인 명령
- 개발용 `/basic <질문>`, `/eng <질문>` 명령
- 위치, 체력, 허기, 주손·보조손, 인벤토리, 방어구 수집
- 시선 블록 중심 반경 6블록의 Hopper·Chest·Furnace 구조 스캔
- Phase 20 초기 확장: Barrel(통)의 실제 27슬롯 수집과 호퍼 연결·가득 찬 목적지 진단
- 기본색·16색 Shulker Box(셜커 상자)의 실제 27슬롯과 호퍼 연결, 가득 찬 목적지 및 셜커 상자 중첩 삽입 제한 진단
- Dropper(공급기)·Dispenser(발사기)의 실제 9슬롯과 호퍼 push/pull 연결 및 가득 찬 목적지 진단
- Blast Furnace(용광로)·Smoker(훈연기)의 실제 BLASTING/SMOKING 제작법·슬롯 관측, 연료 없음과 잘못된 입력 구분
- BlockState 속성, BlockEntity 종류와 컨테이너 인벤토리 DTO 변환
- Basic/Engineering 요청 스키마 v3 및 UTF-8 JSON 직렬화 (Backend는 v1/v2도 읽음)
- Python Backend health/echo API와 비동기 localhost 통신
- 요청 schema 검증과 불변 domain model 기반 Python World Parser
- Hopper push/pull 방향을 사용하는 결정론적 Structure Graph
- Rule Engine: `HOPPER_LOCKED`, `NO_FUEL`, `INVALID_SMELTING_INPUT`, 보수적인 `OUTPUT_BLOCKED`, `SHULKER_NESTING_REJECTED` 판정
- Basic 지식 검색: 생존·횃불·작업대의 한국어 요약, 출처와 Edition/버전 필터
- Engineering 지식 검색: 호퍼 잠금·운반·화로 연료, Rule Engine 결과를 검색에 활용
- 로컬 Ollama provider 추상화, 기본 비활성화, 제한된 응답 크기 및 timeout
- `/assist` 구조화 응답과 모델 오류 시 한국어 규칙·지식 fallback
- `/basic`, `/eng` 분석 결과를 채팅에 표시, 중복 요청 방지와 응답 검증
- 클라이언트 HUD에 답변 요약을 15초 표시 (최대 3줄)
- 긴 답변은 HUD에 채팅 안내를 표시하고 좁은 창에서는 toast 영역을 확보·패널 밖 텍스트를 자름
- 문제 블록 최대 8개를 주황색 파티클로 15초 표시 (32블록 이내, 로드된 블록만)
- `/ai <질문>` 통합 명령: 질문을 먼저 분기한 뒤 필요한 플레이어/구조 정보만 수집
- 스캔·Context·JSON·HTTP·전체 요청 시간과 Backend graph/rules/retrieval/LLM 시간 측정
- 선택적 로컬 임베딩 연결과 메모리 내 cosine 검색 인덱스, 실패 시 키워드 fallback
- 외부 Vector DB 미사용, 선택한 로컬 Qwen3 채팅 모델의 게임 내 연결 검증; 임베딩 모델과 폭넓은 답변 품질은 미검증

## 요구 사항

- Java 21
- Python 3.11 이상(Backend 실행, 배포 manifest를 포함한 빌드 및 검증 시)
- 인터넷 연결(첫 Gradle 빌드 시 Minecraft/Fabric 의존성 다운로드)

## 빌드

Windows 명령 프롬프트에서 실행합니다.

명령의 `C:\Projects\MineAssist`는 MineAssist를 저장한 실제 경로로 바꾸세요.

```bat
cd /d "C:\Projects\MineAssist"
gradlew.bat clean check build --no-daemon --console=plain
```

빌드 결과는 `fabric\build\libs\mineassist-0.28.3.jar`에 생성됩니다.

루트 `check`는 `backendTest`(Python unittest)와 `:fabric:check`(Java/배포 JAR 검사)를 모두 실행합니다. Windows는 `py -3`, 그 외에는 `python3`를 사용합니다. Backend 테스트 프로세스에서는 실제 채팅/임베딩 모델을 비활성화하고 모의 로컬 HTTP 서버만 사용합니다. 실제 게임 테스트는 별도의 opt-in 명령이며 기본 `check`에 포함하지 않습니다.

Windows에서는 프로젝트 폴더의 `verify-project.cmd`로 Python/Backend 설정 확인 후 `check build`를 실행할 수 있습니다. 다른 폴더에서 실행해도 프로젝트를 기준으로 처리하며 실패 시 0이 아닌 종료 코드를 반환합니다. 설치·모델 다운로드·실제 게임 실행·Git 전송은 하지 않습니다. Java 21과 Python 3.11 이상은 미리 준비해야 합니다.

Windows용 간편 설치 EXE를 빌드하려면 프로젝트 폴더의 CMD에서 다음을 실행하세요. 빌드에는 .NET Framework 4.x C# 컴파일러가 필요합니다. 명령은 Python.org와 Fabric Maven에서 버전과 SHA-256이 고정된 배포 파일을 받아 `build/distributions`에 EXE를 생성합니다. 설치 검증은 임시 게임 폴더에서 실행합니다.

같은 명령은 한국어 가이드·EXE·수동 설치용 모드/Backend/전용 Python이 들어 있는 공유 ZIP도 만듭니다. Fabric Loader 라이브러리와 공식 Minecraft 1.21.10 메타데이터를 포함해 새 PC에서 해당 버전을 미리 설치할 필요를 줄였습니다. 설치기의 선택적 AI 설정은 Ollama 앱과 모델을 준비하고 실제 생성 검사 뒤 해당 게임 폴더에 설정을 저장합니다.

```bat
gradlew.bat windowsInstaller --no-daemon --console=plain
```

`/retrieve`는 검증된 요청에서 질문과 모드에 맞는 지식 문서를 반환합니다. Engineering에서는 실제 Rule Engine 결과 코드도 검색에 사용합니다. 기본값은 키워드 검색이고, 별도 임베딩 모델을 명시한 경우 아래의 선택적 검색을 사용합니다. 지식은 `knowledge/basic.json`, `knowledge/engineering.json`에 UTF-8로 저장되며 공식 Minecraft 문서의 짧은 한국어 요약과 출처를 포함합니다. `minecraft_version`은 프로젝트 적용 대상이고 원문이 해당 버전의 모든 동작을 검증한다는 뜻은 아닙니다.

현재 활성 지식은 기존 16개 + 위키 요약 265개 + 차원·다이아몬드 수확 조건 4개 + 게임 제작법 기반 용도 요약 1개 + 제작법 1,461개 + 게임 조건 자료 3,647개로 총 5,394개입니다. 게임 조건 자료는 채굴 도구 조건 108개, 전리품 조건 2,180개, 전리품 후보 목록 1,292개, 마법 부여 속성 42개, 광석 생성 설정 25개입니다. 조건별 자료 수이며 서로 다른 게임 개념 5,394개를 완전히 해결했다는 뜻은 아닙니다. 위키 원문은 515개(9,007,417자)를 수집했고 검토한 일부만 활성화했습니다. [이전 버전 지식 호환성·생존 지식 확장 보고서](../../docs/knowledge/SURVIVAL_CONTEXT_2026-11-20.md), [게임 로직·레드스톤 원리 지식 확장 보고서](../../docs/knowledge/GAME_LOGIC_2026-11-20.md), [야생·레드스톤 실사용 질문 실측](../../docs/knowledge/LIVE_QA_2026-11-20.md), [답변 성능 평가](../../docs/knowledge/PERFORMANCE_2026-11-20.md), [로컬 모델 비교 요약](../../docs/knowledge/MODEL_COMPARISON_2026-11-20.md)에 범위와 한계를 정리했습니다.

Rule Engine은 Backend의 `/analyze` endpoint 및 게임 `/eng`에서 사용합니다. 일반 화로는 서버의 실제 `SMELTING` 제작법을 조회해 입력에 맞는 제작법 존재를 관측합니다. 제작법이 없는 입력은 `INVALID_SMELTING_INPUT`으로 구분하며 연료만 추가하라고 확정하지 않습니다. `NO_FUEL`은 입력 존재·연료 없음·`lit=false`를 확인하고 제작법 없음이 관측된 경우 제외합니다. 이전 스냅샷의 제작법 관측 누락은 추측하지 않습니다. 제작법 존재만 확인하며 출력 공간/최종 진행 가능 여부는 판단하지 않습니다. `OUTPUT_BLOCKED`는 목적지 슬롯이 모두 최대 스택일 때만 반환하고 Furnace 삽입 및 큰 상자 한쪽 상태는 판단에서 제외합니다.

호퍼 push/pull 연결은 따로 유지합니다. 잠금은 해당 호퍼 자신의 동작을 막지만 다른 호퍼의 당기기까지 막는다고 가정하지 않습니다. 동작 주체의 `enabled=true`와 상자의 `type=single`이 명시된 경우에만 가득 찬 목적지를 판정합니다. 같은 경로의 중복 문제는 한 번만 표시합니다.

셜커 상자는 기본색과 16색 vanilla 블록만 지원하며 BlockEntity 종류는 모두 `minecraft:shulker_box`입니다. 덮개 방향을 호퍼 방향으로 해석하지 않습니다. 활성 호퍼가 셜커 상자를 향해 밀어 넣는 경로에서 호퍼 안의 셜커 상자 아이템은 `SHULKER_NESTING_REJECTED` 경고로 구분합니다. 함께 든 일반 아이템까지 전부 막혔다고 단정하지 않고 해당 슬롯 번호를 근거로 기록합니다. 이는 목적지 27슬롯이 모두 최대 스택인 `OUTPUT_BLOCKED`와 별개입니다. 아이템 형태로 휴대한 셜커 상자의 내부 내용이나 덮개 충돌·비교기·자동 설치/파괴 회로는 분석하지 않습니다.

공급기·발사기는 각기 다른 BlockEntity 종류와 실제 9개 `container` 슬롯을 읽습니다. 호퍼가 이 장치로 밀어 넣거나 위쪽 장치에서 꺼내는 연결만 그래프에 추가합니다. 장치 자체의 `facing`·`triggered`만 보고 발사나 공급기 연쇄 운반 경로를 생성하지 않으며, 슬롯이 모두 최대 스택인 경우에만 기존의 보수적인 공간 부족 규칙을 사용합니다. 신호 펄스 이력·아이템별 발사/설치/사용 성공은 아직 판정하지 않고 이 제한을 답변에도 표시합니다.

`/assist`는 Rule Engine→지식 검색→선택적 Ollama 설명을 순서대로 수행합니다. `responseVersion`, `mode`, `cause`, `answer`, `targets`, `suggestions`, `findings`, `sources`, `llmStatus`, `limitations`를 반환합니다. 원인·대상 좌표는 모델이 아닌 규칙 결과로 결정합니다. 모델 미설정/오류 시 기본 한국어 설명을 반환하고, 동시 분석은 2개로 제한합니다. LLM에는 전체 블록·인벤토리 원문 대신 플레이어 요약과 최대 64개 연결 및 32개 finding을 전달합니다. `/basic`, `/eng`는 이 응답을 채팅과 15초 HUD 요약으로 표시합니다. 차원 변경·접속 종료 시 표시를 지우며 분석 도중 차원이 바뀐 결과는 표시하지 않습니다.

`/ai cancel`은 자신의 진행 중인 분기/분석 대기를 취소하고 새 질문을 허용합니다. 취소한 요청의 뒤늦은 응답은 채팅/HUD에 표시하지 않고 새 요청 상태를 해제하지도 않습니다. HTTP 전송도 취소하지만 이미 시작된 Python/Ollama 작업의 중단은 보장하지 않으며, 바로 재질문하면 Backend가 바쁜 상태일 수 있습니다. 이미 표시된 이전 답변과 HUD는 삭제하지 않고 기존 15초 표시 규칙을 유지합니다. 접속 종료와 서버 종료도 남은 요청 전송을 취소합니다.

문제 위치 표시는 파티클 기반 초기 구현이며 전용 wireframe/X-ray 렌더러가 아닙니다. 주황색 파티클을 블록 모서리에 15초 동안 표시합니다. 최대 8블록, 거리 32블록, 로드된 비공기 블록만 처리하며 파티클 설정에 따라 보이지 않을 수 있습니다. 답변 좌표는 서버가 실제 스캔 목록과 대조합니다. 표시 중 추가 구조 스캔·AI 요청은 수행하지 않습니다.

## Backend 실행

별도 dependency 설치 없이 Windows 명령 프롬프트에서 실행할 수 있습니다.
프로젝트 폴더의 `start-backend.cmd`를 실행하면 Python 버전을 확인한 뒤 시작합니다. CMD에서 `start-backend.cmd --check`를 실행하면 Python/채팅 모델 설정만 확인하고 서버나 모델을 실행하지 않습니다. 임베딩 설정 및 실제 모델 가용성은 이 사전 검사에 포함되지 않습니다. 한국어 출력은 UTF-8, CMD 파일 줄바꿈은 CRLF입니다.

```bat
cd /d "C:\Projects\MineAssist\backend"
py -3 -m unittest discover -v
py -3 -m mineassist_backend
```

Backend를 실행한 뒤 게임에서 `/ai status`로 연결 상태를 확인합니다. Backend가 꺼져 있어도 Minecraft는 계속 정상 실행됩니다.
Fabric의 Backend 주소는 기본 `http://127.0.0.1:8765`이며 Java 옵션 `-Dmineassist.backendUrl=...`로 변경할 수 있습니다. 허용 주소는 HTTP의 `localhost`, `127.0.0.1`, `[::1]`입니다. 경로·자격 증명·query·fragment·원격 호스트·잘못된 포트는 요청을 차단하고 연결 불가로 처리합니다. 잘못된 설정 때문에 기본 주소로 자동 전송하지 않으며 HTTP redirect도 따라가지 않습니다.
Fabric 요청은 본문 수신/파싱을 포함한 전체 완료에도 시간 제한을 적용합니다. health/echo/route는 3초, assist는 65초이며 초과하면 전송을 취소합니다. 헤더만 먼저 도착하고 본문이 지연되는 상황을 독립 모의 서버 테스트로 검증합니다.

Backend는 요청 최대 1MiB, 읽기 제한 5초, 동시 HTTP 연결 8개, 동시 분석 2개로 제한합니다. JSON 깊이·비정상 숫자·중복 인벤토리 슬롯·블록별 슬롯 역할을 검증합니다. 로컬 개발용 서버이며 인터넷에 노출하는 용도로 설계하지 않았습니다.

요청 수신의 5초는 연결을 작업 스레드에 넘기는 시점부터 헤더·본문 전체가 공유하는 소켓 마감 시간입니다. 조금씩 오는 바이트마다 다시 5초를 주지 않습니다. 수신이 끝난 뒤 분석/모델 대기는 별도이며, 응답 전송에는 일반 5초 소켓 timeout을 설정해 수신 마감 시간 때문에 정상적인 긴 AI 응답이 사라지지 않게 합니다. OS 스케줄링 지연과 이미 실행 중인 모델 작업의 강제 종료까지 보장하지는 않습니다.

Backend 바인드는 loopback 주소만 허용합니다. HTTP 요청은 loopback `Host`와 실제 수신 포트가 일치해야 하며 중복 Host를 거부합니다. `Origin`이 있거나 `Sec-Fetch-Site`가 `none` 이외이면 웹페이지 API 요청으로 거부하고 CORS/preflight를 허용하지 않습니다. 직접 주소를 입력한 health 조회와 기본 게임 클라이언트 요청은 지원합니다. POST에는 하나의 `Content-Type: application/json`과 `Content-Length`가 필요하며 중복 길이·Transfer-Encoding·과대한 길이 숫자를 본문 파싱 전에 거부합니다. 이는 브라우저의 우발적 접근/교차 출처 요청을 줄이는 경계이며 인증·로컬 악성 프로그램 방어·인터넷 서비스용 보안을 제공하지 않습니다.
연결 초과 시 새 작업 스레드를 만들지 않습니다. Windows에서 즉시 닫기로 503이 유실되는 경우를 줄이기 위해 거절되는 연결의 헤더를 최대 8KiB/50ms만 읽고 응답합니다. 무응답 연결도 다음 연결을 장시간 막지 않도록 검사합니다. 심하게 끊긴 연결에서 HTTP 응답 수신 자체를 보장하는 것은 아닙니다.

### Ollama 설정 (설치·모델 선택 후)

현재는 모델이 없어도 규칙 분석과 지식 요약을 사용할 수 있으며 LLM 기본값은 `disabled`입니다. 연결 계층은 공식 Ollama `/api/chat`의 비스트리밍 요청을 사용하며 Backend `/assist`에서 호출합니다. 실제 모델 다운로드나 자동 설치는 하지 않습니다.

선택한 `qwen3:8b-q4_K_M`이 설치돼 있다면 프로젝트 폴더의 `start-ai-backend.cmd`로 실행할 수 있습니다. 기본 실행기와 동시에 실행하지 마세요. 이 프로필은 로컬 Ollama 주소와 60초 timeout만 해당 CMD 프로세스에 설정합니다. `start-ai-backend.cmd --check`는 설정 검사만 수행합니다. 모델 저장 위치는 Ollama의 `OLLAMA_MODELS` 설정을 따르며 모드 JAR에 모델을 포함하지 않습니다.

생성 요청은 context 8192, 최대 생성 토큰 1024, temperature 0을 사용하고(문맥보다 긴 입력은 잘라내지 않고 실패로 처리: `truncate: false`) 유휴 2분 후 모델을 내리도록 요청합니다. 한국어 3~5문장/600자 이내를 지시하지만 모델 준수는 보장하지 않습니다. 다른 모델명·잘못된 message role·토큰 한도로 잘린 응답은 정상 생성으로 표시하지 않고 규칙 답변으로 대체합니다. 이 설정은 GPU 메모리 사용량이나 게임 FPS를 보장하지 않습니다.

답변은 함께 모험하는 길잡이처럼 해요체로 말합니다(모든 답변 프롬프트에 같은 길잡이 역할 적용, 남은 `~다.` 문장은 코드가 해요체로 바꿈). 코드가 직접 확인한 내용이 있으면 첫 줄에 먼저 말하고, 그다음 줄에 AI 설명을 붙입니다. 기본·원리 질문의 AI 설명은 모델이 검토한 지식 문장을 고르기만 하고 코드가 그 문장을 그대로 보여 주는 고르기 형식입니다(`MINEASSIST_ANSWER_FORMAT=pick` 기본, `cited`·`free`로 이전 방식, [고르기 답변 형식](../../docs/knowledge/PICK_2026-11-25.md)). Basic은 준비 질문의 체력·휴대품 점검과 곡괭이 판정, Engineering은 규칙 진단 또는 미확인 한계가 첫 줄입니다. AI가 쓴 부분은 채팅 머리글의 모델 상태(AI 설명)와 `참고:` 줄로 알립니다. 생존 질문에서 체력이 절반 이하이면 앞부분에 회복 점검 문구를 고정 표시해 모델이 지울 수 없게 합니다. 이 진단·제안·한계를 `assessment`로 prompt에도 전달합니다. 모델 문장 자체의 모든 사실·모순을 자동 검증하는 장치는 아니므로 AI의 출발 권고를 안전 판정으로 해석하지 마세요. 답변 제한은 게임과 동일한 UTF-16 4000단위이며 고정 문구를 더한 뒤에도 검사합니다.

```bat
set "MINEASSIST_LLM_PROVIDER=ollama"
set "MINEASSIST_LLM_MODEL=선택한_로컬_모델명"
set "MINEASSIST_LLM_URL=http://127.0.0.1:11434"
set "MINEASSIST_LLM_TIMEOUT=20"
py -3 -m mineassist_backend
```

Ollama URL은 로컬 HTTP 주소만 허용합니다. 추론 timeout은 1~60초이며 연결 이후 모든 소켓 송수신이 같은 마감 시간을 공유합니다. 응답이 조금씩 도착해도 읽기마다 제한 시간이 다시 시작되지 않습니다. 상태 조회는 `/api/tags`, `/api/ps` 각각 0.75초입니다. OS의 이름 해석/스케줄링 지연이나 이미 시작된 모델 추론 중단까지 보장하는 것은 아닙니다. 타이머 스레드나 새 dependency 없이 표준 HTTP transport를 확장하며 잘못된 HTTP 응답도 provider 실패로 처리합니다.

`/ai status`와 `/health`는 설정 여부와 실제 상태를 구분합니다. 기본값은 `disabled`이고, 설정한 경우 `unavailable`(연결/조회 실패), `model_missing`(선택 모델 없음), `model_available`(설치됨), `model_loaded`(메모리 로드됨)으로 표시합니다. 읽기 전용 `/api/tags`, `/api/ps` 조회만 사용하며 다운로드·로드·추론은 하지 않습니다. 설치/메모리 로드 확인은 실제 답변 생성 성공을 보장하지 않습니다. 설치 목록만 조회되고 메모리 조회가 실패한 경우 `loaded=null`로 구분합니다.

### 실제 플레이 기록 (평가용)

AI가 만든 질문 대신 실제로 플레이하며 한 질문으로 평가하기 위한 기록이다. `start-ai-backend.cmd` 대신 `start-play-log.cmd`로 Backend를 켜면 `/assist`·`/logic/intent` 요청마다 질문, 당시 게임 상태(요청 원문 전체), 모델 이름, 답변 형식, 생성 상태, 응답 시간, 답변이 `play-log/YYYY-MM-DD.jsonl`에 쌓인다. 취소한 요청과 형식이 잘못된 요청은 기록하지 않는다. 기록에 인벤토리와 주변 블록 정보가 들어가므로 기본으로는 꺼져 있고, `play-log/`는 Git에 넣지 않는다. 다른 폴더를 쓰려면 `MINEASSIST_PLAY_LOG_DIR`를 지정한다.

플레이가 끝나면 `play-log.cmd`로 실제 결과를 사람이 입력한다. 검토 내용은 `play-log/reviews.jsonl`에 따로 쌓이고, 자동 기록은 고치지 않는다.

```bat
play-log.cmd list                 검토 안 된 기록 목록 (--all이면 전부)
play-log.cmd show <id>            게임 상태와 답변 자세히 보기
play-log.cmd review <id>          분류·실제로 한 행동·결과·답변 평가·메모·스크린샷·용도를 묻는다
play-log.cmd export 결과.csv       기록과 검토를 합친 엑셀용 CSV
```

id는 앞부분만 입력해도 된다. 용도 기본값은 `eval`이다. 처음 모은 실제 질문은 평가용으로만 두고 학습·지식 수정에 쓰지 않는다. 스크린샷은 F2로 찍은 파일 이름을 적고, 기록 시간으로 짝을 맞춘다.

## 개발 클라이언트 실행

```bat
cd /d "C:\Projects\MineAssist"
gradlew.bat :fabric:runClient --no-daemon --console=plain
```

월드에서 다음 명령을 실행합니다.

채팅 대신 `K`로 질문 창을 열 수 있습니다. 조작 설정의 MineAssist 항목에서 키를 바꿀 수 있고, 다른 모드와 충돌하면 다시 지정하세요. 예시 버튼은 입력만 채우며 `질문 보내기` 또는 Enter로 전송합니다. 창 크기 변경 시 작성 중인 질문은 보존합니다. 창을 연 상태에서도 게임은 멈추지 않습니다. 상태/취소 버튼은 기존 `/ai status`, `/ai cancel` 명령을 사용하며, 원래 명령과 같은 서버 측 지원 조건이 적용됩니다.

```text
/ai status
/ai context
/ai context inventory 1
/ai help
/ai build list
/ai 나 지금 광질 가도 돼?
/ai 이 공장 왜 안 돌아가?
/basic 나 지금 광질 가도 돼?
/eng 이 공장 왜 안 돌아가?
```

`/ai` 분기는 초기 키워드 규칙입니다. 제작법/조합법/recipe/crafting 질문은 Basic, 호퍼·화로·공장·레드스톤 등 구조 키워드는 Engineering, 나머지는 Basic으로 선택합니다. Basic은 주변 구조를 스캔하지 않습니다. 의도와 다르게 분기되면 `/basic` 또는 `/eng`로 직접 지정하세요. `status`, `context`, `cancel`, `help`, `ask`, `build`는 예약된 하위 명령입니다. 이 단어로 시작하는 질문은 `/ai ask <질문>`을 사용하며 K 창은 자동으로 이 경로를 씁니다. 모든 Minecraft mechanics를 지원하지 않으며 임베딩 검색 품질과 모델 문장의 정확성은 보장하지 않습니다.

최적화 모드와 함께 개발 클라이언트를 테스트할 때는 다음처럼 외부 모드 폴더를 지정할 수 있습니다. 예시의 `C:\Games\Minecraft\mods`는 사용할 모드 폴더 경로로 바꾸세요. 현재는 핵심 최적화 모드인 Sodium만 `fabric\run\compat-client\mods`에 테스트용으로 복사하며, MineAssist 결과 JAR에는 포함하지 않습니다.

```bat
set "COMPAT_MODS_DIR=C:\Games\Minecraft\mods"
gradlew.bat :fabric:runClient "-PcompatModsDir=%COMPAT_MODS_DIR%" --no-daemon --console=plain
```

## 라이선스

Copyright (c) abdhs3. All rights reserved.

## 실제 월드 자동 테스트

Backend를 기본 `disabled` 설정으로 먼저 실행하고 다른 CMD 창에서 다음 명령을 실행합니다. 테스트 전용 싱글플레이 월드를 만들며 기존 사용자 월드는 사용하지 않습니다. 테스트 실행 폴더 `fabric/build/run/clientGameTest`는 다음 실행에서 다시 생성되므로 그 안에 개인 파일을 보관하지 마세요.
실제 화로 제작법 조회와 차원 전환 중 HUD/문제 표시 초기화도 검사합니다. `check`에는 실제 배포 JAR의 제작자·버전·라이선스·한국어 UTF-8·번역 키 대칭·지원 버전·테스트/외부 모드 미포함 검사도 포함됩니다.

```bat
cd /d "C:\Projects\MineAssist"
gradlew.bat -PclientGameTests :fabric:runClientGameTest --no-daemon --console=plain
```

선택적으로 `"-PcompatModsDir=%COMPAT_MODS_DIR%"`도 지정하면 Sodium을 테스트 폴더에만 복사합니다. 테스트용 모드는 배포 JAR에 포함되지 않습니다. 체력·허기 수집, Hopper/Furnace 실제 인벤토리, 규칙 진단, 가득 찬 단일 상자, 표준 BlockState 이름, 잠긴 상단 호퍼에서 하단 호퍼의 추출, HTTP 왕복, 채팅·HUD 전달, 접속 종료 시 HUD 초기화를 검사합니다. 스크린샷은 테스트 폴더의 `screenshots`에 생성됩니다. 실제 LLM 추론은 이 테스트에 포함되지 않습니다.

Backend를 종료한 상태에서 다음 명령으로 실제 연결 실패 테스트를 실행할 수 있습니다. health/Basic/질문 분기 실패 뒤 재시도와 월드 작업이 정상인지, 허위 HUD 답변이나 남은 대기가 없는지 검사합니다. 다른 Backend가 기본 포트에서 실행 중이면 이 테스트는 기대한 실패 조건을 충족하지 못합니다.

```bat
gradlew.bat -PclientGameTests -PofflineGameTests :fabric:runClientGameTest --no-daemon --console=plain
```

실제 모델 테스트는 선택한 채팅 모델이 이미 설치되어 있고 `start-ai-backend.cmd`가 실행 중일 때만 별도로 수행합니다. Basic/Engineering 질문의 `llmStatus=generated`와 규칙이 결정한 호퍼 좌표의 보존을 검사합니다. 다운로드나 유료 API를 호출하지 않지만 로컬 GPU/메모리를 사용합니다. `-PofflineGameTests`와 동시에 사용할 수 없습니다. 일반 테스트를 다시 실행하려면 AI Backend를 종료하고 기본 Backend로 전환하세요.

```bat
gradlew.bat -PclientGameTests -PmodelGameTests :fabric:runClientGameTest --no-daemon --console=plain
```

## 성능 확인

구조 위치는 최대 2197개를 확인하되 인벤토리·제작법 수집은 시선 대상에서 가까운 지원 블록 64개로 제한합니다. 같은 거리에서는 좌표 순서로 선택합니다. schema v3의 선택적 `omittedBlockCount`, `skippedBlockCount`로 제외된 지원 블록과 읽지 않은 위치를 Backend에 전달하고 답변의 한계에 표시합니다. 이전 스냅샷의 누락 필드는 0으로 읽습니다. 아이템 표시 이름은 유니코드 코드포인트 80개로 제한하되 실제 ID·수량·슬롯 정보는 유지합니다. Fabric의 echo/assist 요청도 UTF-8 기준 1MiB 초과 시 전송 전에 거부합니다. 이 제한은 모든 환경에서 일정한 FPS를 보장하는 성능 수치는 아닙니다.

개발 실행이나 실제 월드 테스트에 `-PdebugMetrics`를 추가하면 숫자만 포함한 시간 측정 결과를 로그와 채팅에 표시합니다. 배포 클라이언트에서는 Java 실행 옵션 `-Dmineassist.debug=true`로 활성화할 수 있습니다. 기본값은 숨김입니다.
개발용 Context 요약·스캔 목록·JSON 크기도 이 옵션에서만 표시합니다. 기본 채팅은 답변과 최대 3개 제안, 문제 위치, 짧은 출처 제목과 제한에 집중합니다. 출처 제목은 알려진 Minecraft HTTPS 문서만 클릭 가능하며 주소나 명령을 자동 실행하지 않습니다. HUD와 채팅의 모드/모델 라벨은 게임 언어 설정에 맞춰 표시합니다.

```bat
gradlew.bat -PclientGameTests -PdebugMetrics :fabric:runClientGameTest --no-daemon --console=plain
```

`contextMs`는 스캔과 DTO 수집을 포함하며 `scanMs`는 그 부분 시간입니다. `HTTP`는 Backend 분석 시간을 포함하는 왕복 시간이고 `total`은 `/ai` 분기부터 응답 표시까지 포함합니다. Backend `timings`의 `backendTotalMs`는 구조 분석·규칙·검색·모델·응답 생성 시간이며 HTTP 전송/JSON 파싱 시간은 제외합니다. 비활성 모델의 `llmMs`는 0입니다. 이 숫자들은 서로 겹치는 구간이 있어 단순 합산하지 않습니다. 구조 그래프는 한 요청에서 한 번 생성해 규칙 분석과 LLM 요약에서 재사용합니다.

## 화로 계열 지원

일반 화로·용광로·훈연기는 각각 서버의 `SMELTING`, `BLASTING`, `SMOKING` 제작법을 조회합니다. 용광로와 훈연기는 선택적 `inputHasCookingRecipe` 필드로, 일반 화로는 기존 `inputHasSmeltingRecipe` 필드로 관측합니다. schema v3를 유지하며 이전 관측 누락은 unknown으로 읽습니다. 이전 코드 `INVALID_SMELTING_INPUT`은 호환성을 위해 유지하지만 이 세 종류의 장치별 잘못된 입력을 뜻합니다. 연료 존재·불 켜짐·입력 제작법 존재만으로 출력 공간이나 최종 가동을 보장하지 않습니다. 호퍼가 이 장치로 삽입할 때는 면·제작법별 제약이 있으므로 일반 컨테이너의 가득 참 규칙을 적용하지 않습니다.

## 실제 휴대품 기반 준비 점검

`/ai 나 지금 광질 가도 돼?` 같은 Basic 생존 질문은 체력·허기와 함께 실제 휴대품 수를 사용합니다. 36개 인벤토리와 보조손을 집계하며 주손은 중복하지 않습니다. 음식은 실제 `FOOD`와 `CONSUMABLE` component가 모두 있는 아이템, 곡괭이는 `PICKAXES` tag와 사용 가능 내구도, 횃불은 vanilla 횃불/영혼 횃불만 확인합니다. 내구도 10% 이하 곡괭이는 예비 도구 점검을 제안합니다. 음식의 유해 효과나 도구 채굴 등급, 다른 조명, 주변 위험과 안전성은 판정하지 않습니다. 이전 v1/v2 스냅샷은 속성 정보가 없어 보유 여부를 추측하지 않습니다. `/ai context`에서도 이 집계를 확인할 수 있습니다.

## 선택적 로컬 임베딩 검색 (모델 선택·설치 후)

기본값은 비활성입니다. 채팅 모델과 임베딩 모델은 별도 선택이며 모델을 자동 설치하지 않습니다. 이미 설치된 한국어 지원 임베딩 모델을 선택한 뒤에만 다음 변수를 지정하세요.

```bat
set "MINEASSIST_EMBEDDING_MODEL=선택한_임베딩_모델명"
set "MINEASSIST_EMBEDDING_URL=http://127.0.0.1:11434"
py -3 -X utf8 -m mineassist_backend
```

[Ollama `/api/embed`](https://docs.ollama.com/api/embed)의 배열 입력과 `truncate=false`를 사용합니다. 설정했을 때만 시작 시 일반·환경 요약 286개를 임베딩하고 메모리에 보관합니다. 대량 제작법·게임 조건 자료는 키워드 검색을 사용합니다. 질문 시에는 질문/규칙 코드만 임베딩하며 원시 월드·좌표·인벤토리를 보내지 않습니다. Edition/버전/모드 필터는 유지하고 키워드 점수에 cosine 유사도를 더합니다. 키워드가 없는 문서는 cosine 0.6 이상만 후보로 사용하되 이 초기 임계값은 실제 한국어 모델로 조정/평가되지 않았습니다. 인덱싱 실패는 재시작 전까지 키워드 검색으로, 질문 임베딩 오류는 해당 요청만 키워드 검색으로 대체합니다. 문서 batch 소켓 송수신 마감 시간은 10초, 질문은 2초이며 응답 최대 1MiB/벡터 최대 4096차원입니다. 채팅/상태와 같은 transport를 사용해 조금씩 오는 헤더·본문·chunked 응답도 마감 시간을 연장하지 않습니다. 외부 Vector DB나 새 dependency는 없습니다. `/health.retrieval`은 설정/인덱스 준비 상태를, `/retrieve`의 결과는 해당 요청의 검색 방식을 표시합니다. 설치된 모델도 임베딩 호출 시 메모리에 로드될 수 있으므로 나중에 모델을 선택하기 전에는 이 설정을 활성화하지 않습니다.

2026-11-20의 8B 기본 설치와 동굴·네더·엔드 질문 개선은 [생존·차원 맥락 보고서](../../docs/knowledge/SURVIVAL_CONTEXT_2026-11-20.md)를 참고하세요. 8B 모델은 설치 시 Ollama로 다운로드하고, 직접 미세 조정한 4B 모델은 공유 ZIP의 `AI 모델` 폴더에 들어 있습니다([모델 크기·미세 조정](../../docs/knowledge/MODEL_SIZE_2026-12-06.md)).
