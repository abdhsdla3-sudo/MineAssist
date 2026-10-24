# 검증된 설계 catalog

현재 게임 검증을 마친 설계는 0개입니다. `docs/next-stage/examples`의 미검증 초안을 이 폴더에 복사해 일반 추천으로 쓰지 않습니다.

초기 schema1은 chest/hopper/furnace, 정수 상대 좌표·4회전, 상한이 있는 단일 화로 시험을 지원합니다. 자동 건설·임시 블록·대체재·유체·엔티티를 포함한 설계는 아직 지원하지 않습니다. 좌표와 BlockState 표는 해당 버전의 native 게임 검사를 대신하지 않습니다.

일반 catalog 등록에는 immutable 개정/contentHash, 정확 버전, GAME_VERIFIED, reviewer, 출처 권리 확인, 검증 입력 hash와 배치·텍스트 건설·수정·작동·재개 및 4회전 증거가 모두 필요합니다. 검증 증거는 신뢰된 관리자가 기록하는 자료이며 JSON의 true 값만으로 실제 실험을 수행했다고 증명되는 것은 아닙니다. 외부 수집 초안은 별도 검토 대기열에 두어야 합니다.

현재 `/build/catalog`와 `/build/resolve`는 Backend 관리 API입니다. 게임 내 단계별 건설 명령·세션·검사기는 후속 구현이며, catalog capability만으로 건설 전체 지원을 표시하지 않습니다.
