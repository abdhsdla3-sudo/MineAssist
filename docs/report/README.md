# 최종 보고서 (LLM 과목, 2026-12-09)

- [MineAssist-최종보고서.pdf](MineAssist-최종보고서.pdf) — 제출용 PDF
- [MineAssist-최종보고서.docx](MineAssist-최종보고서.docx) — Word 원본
- [개발 환경과 실행 방법](../DEVELOPMENT_ENVIRONMENT.md)

보고서는 `build_report.js`(npm `docx@9`)로 만들고 LibreOffice로 목차를 채워 PDF로 내보냈다.

```bat
npm install docx@9
node build_report.js <저장소 경로> 보고서.docx
```

평가 수치의 출처는 `docs/knowledge/PICK_2026-11-25.md`, `docs/knowledge/MODEL_SIZE_2026-12-06.md`, `docs/presentation/PPT_구성_2026-11-25.md`다. 정답 판정은 모두 Claude 예비 판정(AI 평가)이다.
