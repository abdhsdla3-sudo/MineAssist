# 최종 보고서 (LLM 과목, 2026-12-10)

GitHub 첫 화면에서 기획·구현·시연·모델 실험을 먼저 보려면 [프로젝트 소개](../../README.md)를 확인하세요. 보고서에 사용한 그림은 [시연·발표 이미지 목록](figures/README.md)에서 확인할 수 있습니다.

- [MineAssist-최종보고서.pdf](MineAssist-최종보고서.pdf) — 제출용 PDF
- [MineAssist-최종보고서.docx](MineAssist-최종보고서.docx) — Word 원본
- [개발 환경과 실행 방법](../DEVELOPMENT_ENVIRONMENT.md)

## 구성

- 1~6장: 프로젝트 발표본(13쪽)의 내용. 그림은 발표본 해당 쪽(`figures/slideNN.png`)이다.
- 7장: 발표 뒤 받은 피드백 두 가지와 수정 내용
  1. AI가 만든 문장 대신 실제 질문으로 평가 → 플레이 기록 기능, 커뮤니티 질문 수집·held-out 평가, 검색·지식 수정
  2. 모델을 가볍게 → 4B 측정, 4B QLoRA 미세 조정(고르기 형식), 토큰 한도, 사양별 모델 선택 배포

## 다시 만들기

보고서는 `build_report.js`(npm `docx@9`)로 만들고 LibreOffice로 목차를 채워 PDF로 내보냈다.

```bat
npm install docx@9
node build_report.js <저장소 경로> 보고서.docx
```

수치의 출처: `docs/knowledge/COMMUNITY_QA_2026-12-05.md`, `COMMUNITY_HELDOUT_2026-12-05.md`, `COMMUNITY_HELDOUT_2026-12-06.md`, `MODEL_SIZE_2026-12-06.md`, `PICK_2026-11-25.md`. 정답 판정은 모두 Claude 예비 판정(AI 평가)이다.
