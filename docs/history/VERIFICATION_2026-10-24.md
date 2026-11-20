# v0.28.3 검증 기록

> 이 문서는 2026-10-24 배포물의 **과거 검증 기록**이며 저장소 루트에서 `docs/history/`로 옮겼다. 이후 업데이트의 구현/검증/배포 hash는 [PROGRESS.md](../next-stage/PROGRESS.md), 답변 품질 측정은 [답변 성능 평가](../knowledge/PERFORMANCE_2026-11-20.md)를 따른다.

검증일: 2026-10-24 (Windows, 한국어 환경). 런타임 코드 기준 commit: `2eb3571`.
이 기록은 이번 개발 사이클의 검증 범위이며 프로젝트 전체 완성이나 모든 환경의 호환 보증이 아니다.

## 환경과 배포물

- Minecraft Java Edition `1.21.10`, Java `21`, Fabric Loader `0.17.3`, Fabric API `0.136.0+1.21.10`.
- MineAssist `0.28.3`, Python Backend `0.19.2`, 설치된 Python `3.13`.
- 호환 테스트에는 사용자가 지정한 모드 폴더의 `sodium-fabric-0.7.0+mc1.21.9.jar`만 추가했다. Fabric API의 하위 모듈 수를 외부 모드팩 개수로 세지 않는다.
- 실행용: `fabric/build/libs/mineassist-0.28.3.jar` (93,738 bytes).
- SHA-256: `CEEAD9F35396E21F8EF78753C67842550EC06DCEA242A377A36D9D40A1031B6C`.
- 배포 JAR 검사에서 제작자 `abdhs3`, license 식별자 `All-Rights-Reserved`, 정확한 Minecraft 버전 제한, Fabric API 의존성, common/client entrypoint와 한국어 UTF-8을 확인했다. 외부 모드 JAR·테스트 클래스는 포함하지 않는다.
- GitHub 저장소 `abdhsdla3-sudo/MineAssist`는 비공개이며 코드와 `v0.28.3` 태그의 원격 일치를 확인했다.

## 최종 실행 결과

| 구성 | 검증 범위 | 결과 |
| --- | --- | --- |
| `verify-project.cmd` | Backend 설정 검사, Python 156개 테스트, Java/배포 JAR 검사, 빌드 | 통과. 프로젝트 상위 폴더에서 실행한 경로도 확인 |
| Backend 종료 + `-PofflineGameTests` + Sodium | 실제 게임에서 health/질문 실패·재시도·허위 HUD 없음·월드 동작 유지 | 통과 |
| 기본 Backend + Sodium | 실제 Context·규칙·HTTP 왕복·K 질문 창·취소·차원 전환·구조 확장 | 통과 |
| 선택한 Ollama Backend + `-PmodelGameTests` + Sodium | 실제 Basic/호퍼/셜커 상자 생성 답변과 규칙 좌표 보존 | 세 질문 모두 `generated` 확인, 통과 |

`check`는 루트 Backend 테스트와 `fabric:check`를 모두 포함한다. Java 검사는 JSON 직렬화, 응답 계약, 표시 payload, Backend URL/HTTP 안전성, 취소 전파, 실제 배포 JAR를 검사한다. 기본 단위 테스트는 실제 AI 모델을 로드하지 않는다. 실제 게임 테스트는 별도 opt-in이다.

정상 회귀에서는 다음을 실제 Minecraft 월드에서 확인했다.

- 플레이어 수집, 광질 휴대품 수량, 낮은 체력 경고, K 입력·전송과 크기 변경, 취소 후 늦은 응답 차단.
- 호퍼 잠금, 연료 없음과 제작법 없는 입력 구분, 화로·용광로·훈연기의 native 제작법 조회.
- 통 27슬롯, 셜커 상자 기본색+16색의 native 27슬롯, 셜커 중첩 삽입 거부, 공급기·발사기 native 9슬롯, 호퍼 push/pull과 목적지 가득 참.
- 대형 구조의 가까운 64개 선택·생략 안내·UTF-8 요청 크기 제한, Nether 이동/접속 종료의 HUD·문제 표시 초기화.

Python 회귀에는 잘못된/과대한 JSON, 슬롯/관측 검증, 연결·분석 동시성 제한, 교차 출처/Host/본문 framing 거부, 느린 수신·모델 응답 deadline을 포함한다. 수신 deadline의 느린 헤더·본문/슬롯 반환/늦은 정상 분석 응답 테스트는 수정 후 3회 연속 통과했다. 잘못된 `JAVA_HOME`이나 Backend provider에서 검증 실행기가 실패 코드를 반환하는 것도 확인했다.

## 로컬 AI 상태

사용자의 추가 승인 후 공식 Ollama Windows 앱 `0.40.9`를 설치하고, 사용자가 `qwen3:4b-instruct-2507-q4_K_M` 다운로드를 완료했다. 설치 목록과 최신 버전의 실제 게임 생성 테스트를 확인했다. 검증 환경에서 `OLLAMA_MODELS`와 `OLLAMA_NO_CLOUD=1` 설정을 확인했다. 유료 API나 별도 임베딩 모델을 사용하지 않았다.

`start-ai-backend.cmd`는 이 모델/로컬 주소/최대 60초 추론 대기를 선택한다. 기본 `start-backend.cmd`는 모델 없이 규칙·지식 답변을 제공한다. 두 Backend를 같은 포트에서 동시에 실행하지 않는다.

## 남은 한계와 재현 기록

- 실제 런처의 개인 mods 폴더에 JAR를 복사하거나 개인 월드를 변경하지 않았다. 자동 게임 테스트는 개발용 Fabric Client GameTest이며, 배포 JAR 자체를 개인 런처에서 구동한 종단 간 검증을 대신하지 않는다.
- 다른 1.21.x, Bedrock, 전용 서버/멀티플레이 종단 간, 전체 사용자 모드팩과 임의의 mechanics 변경 모드는 미검증이다.
- AI 문장에는 오역·환각·다른 언어 혼입이 관측됐다. `확인:`의 관측/규칙 진단을 앞에 유지하지만 모델 문장 전체의 의미 정확성을 자동 검증하지는 않는다.
- 큰 상자의 합산 저장 공간, 휴대한 셜커 상자 내부, 모든 회로/신호 펄스 이력, 발사/설치 성공, 안전성과 일정 FPS는 보장하지 않는다. 분석은 질문 시점의 스냅샷이다.
- 테스트 중 Nether 이동 직후 종료에서 Fabric GameTest NetworkSynchronizer 오류 1회가 있었다. 동기화 검사를 끄지 않고 종료 전 20tick 대기를 추가했다. 이후 재검증 및 이번 최종 기본 회귀는 통과했지만 간헐성이 완전히 제거됐다고 단정하지 않는다.
- 가짜 테스트 계정의 Realms 인증 경고는 테스트 로그에 존재하며 실제 계정 로그인 실패나 MineAssist 충돌로 해석하지 않는다.

최종 실행의 스크린샷/게임 로그는 원래 로컬 `fabric/build/verification-0.28.3/`에 있었고, 2026-11-20 정리 때 저장소 밖 `MineAssist-보관/fabric-build-이전자료/`로 옮겼다. Git에는 포함하지 않는다. 테스트 월드는 매 실행 전 다시 만들어지므로 그 폴더에 개인 파일을 넣지 않는다.

## 다시 확인하는 CMD 명령

명령의 `C:\Projects\MineAssist`는 MineAssist를 저장한 실제 경로로 바꾸세요.

```bat
cd /d "C:\Projects\MineAssist"
set "JAVA_HOME=C:\Program Files\Java\jdk-21"
verify-project.cmd
```

실제 월드 검증은 README의 기본/오프라인/모델별 명령과 해당 Backend 조건을 따른다. 상태 조회 성공만으로 실제 모델 생성이 검증됐다고 판단하지 않는다.
