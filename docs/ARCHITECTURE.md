# MineAssist 권장 모듈 구조

현재는 `fabric` 모듈과 표준 라이브러리 기반 `backend` 모듈을 사용한다. 다른 모듈은 해당 Phase에서 필요한 최소 파일과 함께 추가한다.

```text
MineAssist/
├─ fabric/
│  └─ src/
│     ├─ main/java/com/mineassist/
│     │  ├─ command/
│     │  ├─ context/       (Phase 3)
│     │  ├─ scan/          (Phase 5)
│     │  ├─ dto/           (Phase 6)
│     │  ├─ serialization/ (Phase 7)
│     │  └─ network/       (Phase 8)
│     └─ client/java/com/mineassist/client/
│        ├─ hud/            (Phase 16)
│        └─ highlight/      (Phase 17)
├─ backend/
│  ├─ mineassist_backend/   (Phase 8 health/echo API)
│  │  ├─ parser.py          (Phase 9 World Parser)
│  │  ├─ models.py          (불변 domain model)
│  │  ├─ graph.py           (Phase 10 Structure Graph)
│  │  ├─ rules.py           (Phase 11 Rule Engine)
│  │  ├─ rag.py             (Phase 12~13 키워드 검색 기반)
│  │  ├─ llm.py             (Phase 14 local Ollama provider)
│  │  ├─ response.py        (Phase 15 구조화 응답)
│  │  └─ router.py          (Phase 18 Intent Router)
│  ├─ tests/
│  ├─ api/                  (향후 분석 API)
│  ├─ parser/
│  ├─ graph/
│  ├─ rules/
│  ├─ rag/
│  └─ llm/
├─ knowledge/               (출처 포함 UTF-8 한국어 지식)
├─ sources/                 (지식 출처 목록, 실사용 질문 채점 기준)
├─ tools/                   (빌드·지식 수집·실측 평가 스크립트)
├─ distribution/            (Windows 설치기·AI 설치 도우미·삭제 프로그램)
├─ docs/                    (과거 기록은 docs/history/)
├─ PROJECT_CONTEXT.md
└─ README.md
```

Common/server-side 코드는 authoritative world state를 수집한다. Client 코드는 HUD와 렌더링 등 물리적 클라이언트 전용 기능만 담당한다.
