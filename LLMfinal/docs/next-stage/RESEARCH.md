# 외부 자료 조사·확인 수준

조사일 2026-10-24. 이 파일의 링크는 조사 기록이지 다운로드/설치 승인이나 작동 보증이 아니다. 이번 작업에서는 영상 재생·자막 다운로드·월드/설계 파일 다운로드·실제 Minecraft 재현을 수행하지 않았다. 검색 결과 제목과 실제 열어 읽은 제작자 설명을 구분한다. 아래 자료를 서로 섞어 하나의 설계로 자동 등록하지 않는다.

## 1. 설계/기전 후보

| 자료 | 원작자·확인 수준 | 사용할 수 있는 근거 | 아직 모르는 것 / 채택 판단 |
| --- | --- | --- | --- |
| [Hopper](https://www.minecraft.net/en-us/article/hopper) | Minecraft 공식 문서, 본문 열람. 저자명은 이번 조사에서 별도 추출하지 않음 | 상·하부 호퍼로 화로와 상자를 연결하고 측면 호퍼로 연료를 공급하는 자동화 원리, crouch 설치 설명 | 정확한 1.21.10 재현/설치 순서/생존 모드 접근성/배포 허가를 증명하지 않음. **첫 자체 소형 초안의 기전 참고로 우선 채택** |
| [Perfect Furnace Array 1.11/1.16+](https://www.youtube.com/watch?v=NTkdxZRVbzI) | YouTube 검색 결과에서 ilmango 채널·제목 발견. 직접 영상 페이지 fetch 실패 | 오래된 대형 화로 배열의 후속 조사 후보라는 사실만 | 영상 내용/타임코드/자막/재료/정확한 지원 버전·재사용 조건 모두 미확인. 제목의 1.16+로 1.21.10 호환을 채우지 않음. MVP 제외 |
| [INFINITE Furnace Fuel using Crafters in Minecraft 1.21](https://www.thatmumbojumbo.net/video/SzOnYCRxVBM/) | Mumbo Jumbo 제작자 사이트의 제목·설명 본문 열람. 영상 장면은 미확인 | 설명에 자동 kelp farm→화로 배열→kelp block 공급, **Snapshot 23w42a**라고 명시되어 있음. 공개 월드 다운로드 링크 존재만 확인, 파일 미다운로드 | 제목의 1.21과 실제 snapshot 설명의 차이를 기록. 1.21.10/현재 crafter·회로 동작·재료/생산량은 미검증. 규모·외부 월드 검토 부담 때문에 MVP 제외, 복합 공장 연구 후보 |
| [INFINITE Fuel Automatic Smelter in Minecraft 1.21+](https://www.youtube.com/watch?v=bTvjtEnoNeI) | YouTube 검색 결과에서 제목과 Java 1.21 이하라는 설명 발견. 직접 fetch 실패, 제작자 신원 미확인 | 버전/설명 충돌 검토가 필요한 링크 초안 후보라는 사실만 | 장면·자막·연료 생산 기법·생산량·권리 미확인. 일반 추천 금지. 수집 상태는 COLLECTED, 접근 제한 플래그 |

공식 호퍼 문서는 기능 설명이고 완전한 위치별 설계 파일이 아니다. `blueprint-draft.json`의 좌표·절차는 별도 제안이며, 위 영상들 중 하나를 재현했다고 주장하지 않는다. 외부 설계의 gameVerified 신규 등록 수는 0이다.

## 2. 기술/수집 경계의 1차 문서

- [Fabric Text and Translations](https://docs.fabricmc.net/develop/text-and-translations): Component와 translatable key를 유지하는 방향의 근거. 이번에 열린 기본 문서는 **26.2**이며 1.21.10 native API 서명을 증명하지 않는다. 구현자는 현재 mappings/캐시 소스·컴파일로 실제 서명을 검증해야 한다. 기존 프로젝트에 이미 Component.translatable 사용이 있다는 것은 별도의 로컬 근거다.
- [YouTube search.list](https://developers.google.com/youtube/data/reference/rest/v3/search/list): 검색 결과/메타데이터 발견 기능. 검색 결과는 영상 재현이나 권리 승인 증거가 아니다. 인증·할당량은 실제 관리 도구 구현 시 재확인하고 예산/키가 없으면 링크 등록 경로를 유지한다. 이번에 API 키를 발급하거나 실제 API 호출을 하지 않았다.
- [YouTube captions.download](https://developers.google.com/youtube/data/reference/rest/v3/captions/download): 공식 문서상 인증과 영상 편집 권한이 필요하다. 임의의 공개 영상 링크에서 언제나 자막을 받을 수 있다는 제품 약속을 하지 않는다. 실패는 권한 부족/자막 없음/접근 실패를 구분해 source draft에 남긴다.
- [YouTube Developer Policies](https://developers.google.com/youtube/terms/developer-policies): API 사용·자료 보관·갱신·표시에 대해 구현 시 검토할 공식 정책. 여기서 모든 자료의 재사용 허가를 도출하지 않는다. 별도의 원작자 허가나 라이선스가 불명확하면 원문/영상/설계 파일 재배포를 보류한다.

## 3. source 기록 규칙

로컬 native 보조 확인: 저장소 `.gradle/loom-cache/minecraftMaven/net/minecraft/minecraft-common-42d054c137/1.21.10-loom.mappings.1_21_10.layered+hash.2198-v2/`의 Minecraft common JAR을 `javap -private`로 읽었다. HopperBlock에는 FACING/ENABLED가 있고 ChestBlock에는 FACING/TYPE/WATERLOGGED가 있다. 이에 따라 초안에서 호퍼 waterlogged 속성을 제외했다. 이는 클래스 선언 확인이며 registry 인스턴스의 전체 상태 조합·배치/가동·수동 접근성 검증은 아니다.

`accessedAt`, 원본 URL/videoId, author 식별 근거, authorClaim, 정확 버전 gameTestEvidence, transcript/visual/worldFile 확보 여부, 검토자/승격 근거, rights 상태를 별도 보관한다. source의 `reviewedAt`을 게임 검증 날짜로 재사용하지 않는다. 자막에 '완벽히 작동한다'는 말이 있어도 observed fact가 아니라 author claim으로 넣는다.

자료가 변경/삭제되면 과거 검증과 원본 hash를 보존하되 신규 추천은 STALE로 중단하고 재검토한다. 게임 버전이 바뀌면 testedExactVersions를 자동 확장하지 않는다. 제작자·조건·검증 상태를 보여 주는 소수 후보부터 운영하고, 영상 자동 복원은 장기 연구로 분리한다.
