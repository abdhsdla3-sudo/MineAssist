# 설계 출처·검증 기록

자료 수집 초안과 일반 사용자용 승인 자료를 구분합니다. sourceId를 고유하게 관리하며 예시는 `docs/next-stage/examples/source-draft.json`을 참고합니다. 공개 링크와 제작자 주장만으로 GAME_VERIFIED가 되지 않습니다.

승인 자료에는 status=GAME_VERIFIED, reviewedBy, rights.status=CONFIRMED, redistributionAllowed=true, evidence.gameTestRuns가 필요합니다. 각 시험 기록은 id, edition=java, minecraftVersion=1.21.10, testedOn, reviewer, rotations=[0,90,180,270], placementPassed/textBuildPassed/correctionPassed/operationPassed/resumePassed=true와 verificationInputHash를 포함합니다.

verificationInputHash는 설계의 contentHash/revision/review/visibility/testedExactVersions를 제외한 나머지 필드를 canonical UTF-8 JSON으로 직렬화한 SHA-256입니다. 검토 승격으로 개정·증거 metadata만 달라질 때에도 실제 검증한 건설 입력이 동일한지 비교하기 위한 값입니다. 배포 contentHash는 contentHash 자신만 제외하고 계산합니다. 설명·단계·좌표·조건을 바꾸면 입력 hash도 바뀌므로 재검증이 필요합니다.

외부 자료나 LLM은 승인 기록을 자동 생성하거나 실행하지 않습니다. 현재 실제 게임 검증 완료 자료는 0개입니다.
