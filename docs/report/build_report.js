const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, HeadingLevel, AlignmentType, Table, TableRow, TableCell,
  WidthType, BorderStyle, ShadingType, ImageRun, TableOfContents, PageBreak, Footer, PageNumber,
  LevelFormat, ExternalHyperlink,
} = require("docx");

const ROOT = process.argv[2];
const OUT = process.argv[3];
const EVID = path.join(ROOT, "docs", "presentation", "evidence");
const FONT = { ascii: "Segoe UI", hAnsi: "Segoe UI", eastAsia: "Malgun Gothic", cs: "Malgun Gothic" };
const CONTENT_W = 9638; // A4 11906 - 2*1134

// ---------- helpers ----------
function runs(text, opts = {}) {
  // **bold** 표기 지원
  const parts = text.split(/(\*\*[^*]+\*\*)/g).filter(Boolean);
  return parts.map((s) => s.startsWith("**")
    ? new TextRun({ font: FONT, text: s.slice(2, -2), bold: true, font: FONT, ...opts })
    : new TextRun({ font: FONT, text: s, font: FONT, ...opts }));
}
const P = (text, opts = {}) => new Paragraph({ children: runs(text), spacing: { after: 120, line: 300 }, ...opts });
const H1 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun({ text: t, font: FONT })] });
const H2 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun({ text: t, font: FONT })] });
const H3 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_3, children: [new TextRun({ text: t, font: FONT })] });
const B = (text, level = 0) => new Paragraph({ numbering: { reference: "bullets", level }, children: runs(text), spacing: { after: 60, line: 290 } });
const N = (text) => new Paragraph({ numbering: { reference: "steps", level: 0 }, children: runs(text), spacing: { after: 60, line: 290 } });
const Caption = (t) => new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 60, after: 200 }, children: [new TextRun({ font: FONT, text: t, size: 18, color: "555555" })] });
const Code = (lines) => lines.map((l, i) => new Paragraph({
  spacing: { after: 0, line: 260 },
  shading: { type: ShadingType.CLEAR, fill: "F2F2F2", color: "auto" },
  indent: { left: 200, right: 200 },
  children: [new TextRun({ text: l || " ", font: { ascii: "Consolas", hAnsi: "Consolas", eastAsia: "Malgun Gothic", cs: "Consolas" }, size: 18 })],
  ...(i === lines.length - 1 ? { spacing: { after: 160, line: 260 } } : {}),
}));

const border = { style: BorderStyle.SINGLE, size: 4, color: "A6A6A6" };
const borders = { top: border, bottom: border, left: border, right: border };
function table(headers, rows, widths, opts = {}) {
  const total = widths.reduce((a, b) => a + b, 0);
  const cell = (text, w, head, boldCell) => new TableCell({
    borders,
    width: { size: w, type: WidthType.DXA },
    shading: head ? { fill: "D9E2F3", type: ShadingType.CLEAR, color: "auto" } : undefined,
    margins: { top: 60, bottom: 60, left: 100, right: 100 },
    children: [new Paragraph({ spacing: { after: 0, line: 260 }, children: runs(String(text), { size: 18, bold: head || boldCell }) })],
  });
  return new Table({
    width: { size: total, type: WidthType.DXA },
    columnWidths: widths,
    rows: [
      new TableRow({ tableHeader: true, children: headers.map((h, i) => cell(h, widths[i], true)) }),
      ...rows.map((r, ri) => new TableRow({ children: r.map((c, i) => cell(c, widths[i], false, opts.boldRow === ri)) })),
    ],
  });
}
const gap = () => new Paragraph({ spacing: { after: 120 }, children: [] });
function image(file, w, h) {
  return new Paragraph({
    alignment: AlignmentType.CENTER, spacing: { before: 120 },
    children: [new ImageRun({ type: "png", data: fs.readFileSync(path.join(EVID, file)), transformation: { width: w, height: h },
      altText: { title: file, description: file, name: file } })],
  });
}

// ---------- 표지 ----------
const cover = [
  new Paragraph({ spacing: { before: 2600 }, children: [] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 200 }, children: [new TextRun({ font: FONT, text: "LLM 프로젝트 최종 보고서", size: 28, color: "555555" })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 200 }, children: [new TextRun({ font: FONT, text: "MineAssist", size: 64, bold: true, color: "1F3864" })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 1800 }, children: [new TextRun({ font: FONT, text: "게임 상태를 읽는 마인크래프트 AI 가이드", size: 32 })] }),
  ...[["과목명", "LLM"], ["학번", "20221260"], ["이름", "정민규"], ["제출일", "2026년 12월 9일"]].map(([k, v]) =>
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 120 }, children: [new TextRun({ font: FONT, text: `${k}   `, size: 26, color: "555555" }), new TextRun({ font: FONT, text: v, size: 26, bold: true })] })),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 600 }, children: [
    new ExternalHyperlink({ link: "https://github.com/abdhsdla3-sudo/MineAssist", children: [new TextRun({ font: FONT, text: "https://github.com/abdhsdla3-sudo/MineAssist", style: "Hyperlink", size: 22 })] })] }),
  new Paragraph({ children: [new PageBreak()] }),
  new Paragraph({ spacing: { after: 200 }, children: [new TextRun({ font: FONT, text: "목차", font: FONT, size: 32, bold: true, color: "1F3864" })] }),
  new TableOfContents("목차", { hyperlink: true, headingStyleRange: "1-2" }),
  new Paragraph({ children: [new PageBreak()] }),
];

// ---------- 본문 ----------
const body = [
  H1("1. 프로젝트 개요"),
  H2("1.1 배경"),
  P("마인크래프트를 처음 하는 사람은 \"지금 동굴에 가도 될까?\", \"이 다이아몬드를 캐려면 어떻게 해?\" 같은 질문을 자주 한다. 인터넷 검색이나 일반 챗봇은 내 체력, 가방 속 도구, 지금 만든 회로의 상태를 모른다. 그래서 같은 질문에도 상황에 맞지 않는 답을 하거나, 게임에 없는 방법을 지어내기도 한다."),
  P("MineAssist는 게임 안에서 질문을 받으면 **실제 게임 상태를 읽고**, 버전에 맞는 게임 지식을 찾아서, **이 PC에서 돌아가는 LLM**으로 답을 만드는 Minecraft Java Edition 1.21.10용 모드다. 인터넷 연결이나 유료 API 없이 동작한다."),
  H2("1.2 목표"),
  B("**서바이벌 초보자 길잡이:** 체력·허기·장비를 보고 지금 해야 할 일을 알려 준다."),
  B("**레드스톤 학습 도우미:** 사용자가 원하는 NOT·AND·OR 동작과 실제로 측정한 회로의 입출력을 비교하고, 원인 가설과 확인 실험을 제안한다. 고친 뒤 다시 측정해 확인한다."),
  B("**LLM을 믿을 수 있게 쓰기:** 확실한 사실은 코드가 판정하고, LLM은 설명·선택·가설만 맡긴다. LLM이 틀릴 수 있는 곳을 평가로 찾아 역할을 조정한다."),
  B("**보통 PC에서 실행:** 수업 피드백(모델 크기를 줄일 것)에 따라 4B 모델을 직접 미세 조정하고, PC 사양에 따라 8B와 4B 중 고를 수 있게 했다."),
  H2("1.3 최종 결과 요약"),
  table(["항목", "내용"], [
    ["대상", "Minecraft Java Edition 1.21.10, Fabric Loader 0.17.3, Fabric API 0.136.0+1.21.10"],
    ["버전", "모드 0.28.3, Python Backend 0.19.2"],
    ["LLM", "Ollama 로컬 실행. 권장 Qwen3 8B(Q4_K_M), 가벼운 선택은 직접 QLoRA 미세 조정한 MineAssist 4B(Q4_K_M)"],
    ["지식(RAG)", "출처 포함 지식 5,394개 (위키 요약 265, 제작법 1,461, 게임 조건 자료 3,647 등)"],
    ["답변 방식", "LLM이 검토된 지식 문장의 번호만 고르는 '고르기(pick)' 형식. 처음 보는 59개 질문에서 오답 0개 (Claude 예비 판정)"],
    ["미세 조정 효과", "4B 원본 대비 관련 없는 문장을 고르는 답 22개→15개, GPU 메모리 8B 6.3GB → 4B 3.9GB"],
    ["배포", "Windows 간편 설치 EXE + 공유 ZIP, GitHub Release v0.28.3-20261207"],
    ["코드 규모", "Java 77개 파일, Backend Python 76개 파일(테스트 포함), 도구 스크립트 24개, 설치기 C# 6개, 저장소 파일 577개"],
  ], [2000, 7638]),

  H1("2. 시스템 구성"),
  H2("2.1 전체 흐름"),
  ...Code([
    "게임 안 질문 (K 키 / /ai)",
    "  → [Fabric 모드] 질문 분기 → 필요한 상태만 수집 (체력·가방·회로 부품)",
    "  → localhost HTTP + JSON (127.0.0.1:8765)",
    "  → [Python Backend] 검증 → 구조 그래프 → 규칙 판정 → 지식 검색(RAG)",
    "  → [Ollama, 127.0.0.1:11434] Qwen3 모델: 문장 고르기 / 원인 가설",
    "  → [Backend] 출력 검사 (형식·참조·사실) → 실패하면 규칙·지식 답변으로 대체",
    "  → [Fabric 모드] 채팅·HUD·문제 위치 표시",
  ]),
  P("전체 월드를 LLM에 보내지 않는다. 질문 종류에 필요한 상태만 모으고, 모든 통신은 이 PC 안(loopback)에서만 일어난다. Backend나 LLM이 꺼져 있어도 게임은 정상 동작하며 답은 규칙·지식 답변으로 바뀐다."),
  H2("2.2 모듈"),
  table(["경로", "역할"], [
    ["fabric/", "Fabric 모드. 서버 쪽이 실제 상태(플레이어, 블록, 컨테이너, 레드스톤)를 수집하고 클라이언트 쪽은 질문 창·HUD·파티클 표시만 맡는다."],
    ["backend/mineassist_backend/", "parser(요청 검증) · graph(호퍼 연결 그래프) · rules(규칙 판정) · rag(지식 검색) · llm(Ollama 연결) · response(응답 구성·검사) · router(질문 분기)"],
    ["knowledge/, sources/", "출처·라이선스가 붙은 한국어 지식 JSON과 수집 출처, 평가 질문"],
    ["distribution/", "Windows 설치기·삭제기(C#), AI 설치 도우미(ai-setup.py), 사용 가이드"],
    ["tools/", "빌드, 지식 수집, 평가, 미세 조정 스크립트"],
    ["training/", "미세 조정 학습 자료(pick-v3, pick-v4)"],
  ], [2600, 7038]),
  H2("2.3 역할 분담 원칙"),
  table(["담당", "하는 일", "예"], [
    ["코드 (Java·Python)", "확실한 사실 수집과 판정", "체력 6/20 확인, 돌 곡괭이로 다이아몬드를 못 캔다는 판정, 진리표 계산, 호퍼 잠김 판정"],
    ["지식 검색 (RAG)", "버전에 맞는 근거 찾기", "Java 1.21.10 기준 지식만 검색, 상위 문서의 후보 문장 제공"],
    ["LLM", "질문에 맞는 문장 고르기, 레드스톤 원인 가설과 확인 실험, 자연어 목표 해석", "\"둘 중 하나만 켜도 켜져야 해\" → OR 목표로 해석"],
    ["코드 (검사)", "LLM 출력 검사", "고른 번호가 실제 후보인지, 관측에 없는 부품을 고치라고 하지 않는지"],
  ], [2000, 3000, 4638]),

  H1("3. 주요 기능"),
  H2("3.1 생존 길잡이"),
  P("같은 질문이라도 상태에 따라 답이 달라진다. 아래는 같은 Backend에 두 가지 상태를 넣은 결과다."),
  table(["", "상태 A: 다친 초보", "상태 B: 준비된 플레이어"], [
    ["체력·허기", "6/20, 4/20", "20/20, 20/20"],
    ["장비", "돌 곡괭이, 썩은 살점, 횃불 0개", "철 곡괭이·검·방패, 철 갑옷, 횃불 48개, 음식 16개"],
    ["\"지금 동굴에 가도 될까?\" 첫 줄", "지금 체력이 6/20으로 절반 이하예요. 출발하기 전에 먼저 체력을 회복할 방법부터 챙겨 주세요.", "가방을 보니 먹을 음식 16개, 쓸 수 있는 곡괭이 1개, 횃불 48개가 있어요."],
  ], [2400, 3619, 3619]),
  gap(),
  P("체력이 절반 이하일 때의 경고는 코드가 고정으로 붙이므로 LLM이 지울 수 없다. 곡괭이 등급 판정도 코드가 한다. 철 곡괭이를 든 상태에서 \"이 다이아 캐려면 어떻게 해?\"라고 물으면 \"지금 손에 든 철 곡괭이는 이 조건에 맞아요.\"라고 답한다."),
  H2("3.2 레드스톤 회로 진단 (/ai logic)"),
  N("사용자가 원하는 동작을 말로 입력한다. LLM이 NOT·AND·OR 중 하나로 해석하고, 사용자가 확인한 뒤 시작한다."),
  N("입력 레버와 출력 램프를 지정하면, 코드가 각 입력 조합을 20게임 틱 동안 관측해 목표 진리표와 비교한다."),
  N("불일치가 있으면 LLM이 실제 부품 목록과 관측 행을 근거로 원인 가설, 다른 가능성, 확인 실험(입력 조합과 예상 출력)을 JSON으로 만든다."),
  N("사람이 회로를 고치고 다시 측정해 목표와 맞는지 확인한다."),
  image("8b-native-goal-interpretation.png", 520, 292),
  Caption("그림 1. LLM이 \"둘 중 하나만 켜도\"라는 설명을 OR 목표로 해석하고 확인을 요청하는 화면"),
  image("8b-native-not-mismatch.png", 520, 292),
  Caption("그림 2. 목표 NOT인데 A=0에서 꺼짐, A=1에서 켜짐 — 두 조합 모두 불일치 (2026-11-18 테스트 화면, 이전 UI)"),
  table(["A", "목표 NOT", "수정 전", "수정 후 (횃불로 반전 추가)"], [
    ["0", "1", "0 (불일치)", "1 (일치)"],
    ["1", "0", "1 (불일치)", "0 (일치)"],
  ], [1400, 2200, 2600, 3438]),
  gap(),
  P("LLM은 \"반전 단계가 없다\"는 가설과 확인 방법을 제안했고, 회로는 사람이 고쳤다. AI가 회로를 고친 것이 아니며, 정확한 고장 부품을 확정하지도 않는다."),
  H2("3.3 기타 기능"),
  B("호퍼·상자·통·셜커 상자·공급기·발사기·화로·용광로·훈연기 연결을 스캔해 잠김, 연료 없음, 잘못된 입력, 가득 참을 규칙으로 판정하고 문제 블록을 주황색 파티클로 표시한다."),
  B("K 키 질문 창(500자), 예시 버튼, 대기 취소(/ai cancel), 상태 확인(/ai status)."),
  B("실제 플레이 기록(start-play-log.cmd): 질문과 게임 상태, 답을 기록하고 사람이 결과를 입력해 평가 자료로 쓴다. 기본은 꺼져 있다."),

  H1("4. LLM 활용 설계"),
  H2("4.1 모델과 생성 설정"),
  table(["항목", "값"], [
    ["실행", "사용자 PC의 Ollama /api/chat (비스트리밍)"],
    ["모델", "qwen3:8b-q4_K_M (권장), mineassist-qwen3-4b:pick-v4-q4_K_M (직접 미세 조정)"],
    ["temperature", "0 (평가에서 흔들림을 잴 때만 올림)"],
    ["문맥 / 최대 출력", "8,192 / 1,024 토큰, truncate: false (넘치면 잘라내지 않고 실패 처리)"],
    ["생각 모드", "끔 (응답 시간과 형식 안정성)"],
    ["시간 제한", "최대 60초. 실패하면 규칙·지식 답변"],
  ], [2600, 7038]),
  H2("4.2 프롬프트와 Context 설계"),
  B("**길잡이 역할:** 모든 답변 프롬프트 앞에 같은 역할(해요체, 첫 문장에 답, 내부 용어 금지, 모르면 모른다고 말하기)을 붙였다. 남은 '~다.' 문장은 코드가 해요체로 바꾼다."),
  B("**Context:** 플레이어 요약(체력·허기·보유품 집계), 코드의 판정과 한계, 레드스톤 목표·관측 진리표·부품 위치와 방향을 넣는다. 전체 블록·인벤토리 원문은 넣지 않는다."),
  B("**Few-shot:** 레드스톤은 관측 조건(NOT 반전 없음, 입력 쪽 빈 칸, 중계기 방향 반대 등)에 맞는 예시를 코드가 골라 붙인다."),
  B("**자기 수정:** 레드스톤 가설이 형식·참조 검사에 실패하면 오류를 알려 주고 한 번 다시 생성한다."),
  H2("4.3 지식 검색 (RAG)"),
  P("활성 지식은 총 5,394개다. 기존 16개, 위키 요약 265개, 차원·다이아몬드 조건 4개, 용도 요약 1개, 제작법 1,461개, 게임 조건 자료 3,647개(채굴 도구 조건 108, 전리품 조건 2,180, 전리품 후보 1,292, 마법 부여 속성 42, 광석 생성 25)로 이루어진다. 위키 원문 515개(약 900만 자)를 모았고 검토한 일부만 활성화했다. 출처·수정 번호·라이선스는 sources/에 보관한다."),
  P("검색은 Java Edition / 1.21.10 / 질문 종류로 거른 뒤 정규화한 키워드 매칭으로 상위 문서를 고른다. 로컬 임베딩과 cosine 유사도 결합 코드도 있지만 기본 배포에서는 끄고 있다. 모델 가중치에 지식을 넣는 것이 아니라 질문할 때마다 검색해 입력에 붙이는 방식이다."),
  H2("4.4 출력 검사"),
  B("고른 문장 번호가 실제 후보에 있는지, JSON 형식과 크기가 맞는지 검사한다."),
  B("알려진 오개념, 가방에 없는 보유품, 근거 없는 숫자, 근거 없는 안심 문장을 뺀다."),
  B("레드스톤에서는 관측에 없는 횃불·중계기를 이미 있는 것처럼 고치라고 하는 명백한 경우를 거른다."),
  B("검사에 실패하면 AI 문장을 보여 주지 않고 규칙·지식 답변과 관측 요약을 보여 준다."),

  H1("5. 답변 형식 개선과 평가"),
  H2("5.1 평가 방법"),
  P("평가 질문은 답을 보기 전에 고정했다. 답을 보고 프롬프트나 지식을 고친 회차의 질문은 '소모'로 표시하고 다시 쓰지 않았다. 평가 질문은 학습 자료에서 뺐다. 정답 판정은 사람이 아니라 Claude가 한 것이므로 이 보고서의 판정은 모두 **Claude 예비 판정 (AI 평가)**이다. 실사용 74문항은 채점 기준이 정해져 있어 스크립트가 자동 채점했다."),
  H2("5.2 게임 상태를 주면 답이 달라지는가"),
  P("같은 Qwen3 8B로 '질문만', '질문+상태', 'MineAssist(상태+규칙+검색)' 세 입력을 비교했다(온도 0, 1회 실행 사례)."),
  table(["질문", "질문+상태만 준 LLM", "MineAssist"], [
    ["지금 동굴에 가도 될까? (체력 6/20, 음식 0)", "지금 동굴에 가도 괜찮아요. 건강도 6으로 괜찮고… (위험 판단 실패)", "지금 체력이 6/20으로 절반 이하예요. 먼저 체력을 회복할 방법부터 챙겨 주세요."],
    ["이 다이아 캐려면? (철 곡괭이)", "철 곡괭이로는 어렵고 다이아몬드 곡괭이를 만들어야… (틀림)", "철·다이아몬드·네더라이트 곡괭이로 캐야 해요. 지금 철 곡괭이는 조건에 맞아요."],
    ["네더에 물 양동이 가져가면 돼?", "(질문만) 블랙스톤을 물과 함께 뒤집으면 물이 생기는데요… (지어냄)", "네더에서 물을 놓으면 증발해서 물 원천이 남지 않아요."],
  ], [2600, 3519, 3519]),
  gap(),
  P("상태만 넘겨 주면 LLM이 상태를 읽고도 틀리게 판단했다. 그래서 체력·도구 판정은 코드가 하고, 게임 지식은 검색해서 붙이는 구조로 정했다."),
  H2("5.3 LLM에게 답을 쓰게 할까, 고르게 할까"),
  P("처음에는 LLM이 답을 자유롭게 썼고(free), 다음에는 문장마다 근거 원문을 인용하게 했다(cited). 그래도 8B 모델이 맞는 근거를 보고 옮겨 쓰다가 뜻을 바꾸는 오류가 남았다. 예를 들어 가스트 처치 질문에 근거는 맞게 찾고도 \"철 곡괭이로 화염구를 공격하세요\"라고 썼다. 그래서 LLM은 검토된 지식 문장의 번호만 고르고({\"picks\": [...]}), 화면에는 원문을 그대로 보여 주는 **고르기(pick)** 형식으로 바꿨다."),
  table(["방식", "정답", "부분", "오답", "모름", "평균 응답"], [
    ["고르기 (pick)", "41", "9", "0", "9", "0.6초"],
    ["근거 인용 (cited)", "28", "12", "13", "6", "3.8초"],
    ["LLM 없음 (규칙·검색만)", "35", "16", "2", "6", "-"],
  ], [2838, 1360, 1360, 1360, 1360, 1360], { boldRow: 0 }),
  Caption("표 1. 처음 보는 질문 59개 (5회차 30문항 × 두 말투, 1개 제외) — Claude 예비 판정 (AI 평가)"),
  P("고르기로 바꾸자 오답이 13개에서 0개가 되고 응답이 약 6배 빨라졌다. 대신 지식에 없는 내용은 '잘 몰라요'로 답한다. LLM 없이 키워드 검색만 쓰는 것보다도 정답이 6개 많아, 질문에 맞는 문장을 고르는 일에서 LLM이 실제로 쓸모가 있음을 확인했다."),

  H1("6. 모델 크기 줄이기와 4B 미세 조정"),
  H2("6.1 문제"),
  P("중간 발표 뒤 '모델 크기를 줄이라'는 피드백을 받았다. 기존 Qwen3 8B(Q4_K_M)는 GPU 메모리를 약 6.3GB 쓴다. 고르기 형식에서는 모델의 일이 쉬워졌으므로 4B(약 3.9GB)로도 충분한지 측정했다."),
  P("측정 결과 원본 4B는 맞는 문장을 찾는 능력은 8B와 비슷했지만, **답이 되는 문장이 없을 때 고르지 않는 판단**을 못 했다. 같은 주제의 관련 없는 문장(예: 셜커 상자 질문에 괭이 문장)을 골라 '엉뚱' 답이 8B의 두 배(22개)였다. 프롬프트에 \"없으면 빈 배열이 낫다\"는 규칙을 넣자 엉뚱은 줄었지만 맞는 문장까지 빼서 실사용 정답이 109개에서 93개로 떨어졌다. 프롬프트만으로는 해결되지 않아 직접 학습하기로 했다."),
  H2("6.2 학습 방법 (QLoRA)"),
  table(["항목", "값"], [
    ["기반 모델", "Qwen/Qwen3-4B-Instruct-2507 (Apache 2.0)"],
    ["방식", "QLoRA: 4비트 NF4로 원본을 불러오고 LoRA 어댑터만 학습 (r=8, alpha=16)"],
    ["입력", "실제 Backend가 만드는 고르기 프롬프트 (지식 문서별 질문)"],
    ["정답", "8B가 고른 문장 번호 (지식 증류). v3는 질문 문서의 문장만, v4는 8B가 고른 문장 전부"],
    ["자료 수", "v3: 학습 495 / 개발 45, v4: 학습 457 / 개발 43 (답 없음 예 v3 40%, v4 20%)"],
    ["평가 질문 분리", "74문항·커뮤니티 질문은 학습에서 제외, 겹치는 질문 0개 확인. 개발셋은 문서 단위로 분리"],
    ["학습", "3에폭, 최대 길이 4,096, RTX 4070 SUPER 12GB에서 약 30분"],
    ["변환", "어댑터 병합 → GGUF f16 (llama.cpp) → Q4_K_M 양자화 (llama-quantize 직접 빌드) → ollama create"],
  ], [2400, 7238]),
  gap(),
  P("v4 개발셋 손실은 0.971 → **0.105(1에폭)** → 0.107 → 0.114였다. 학습셋 손실은 2·3에폭에 0.02~0.04까지 계속 내려갔지만 개발셋(학습에 쓰지 않은 문서) 손실은 다시 올라갔다. 학습 자료를 외우기 시작한 것으로 보고 개발셋 손실이 가장 낮은 1에폭 어댑터를 썼다."),
  H2("6.3 결과"),
  table(["", "8B q4_K_M", "8B q3_K_M", "4B 원본", "4B v3", "4B v4 (배포)"], [
    ["파일 / GPU 메모리", "5.2 / 6.3GB", "4.1 / 5.3GB", "2.5 / 3.9GB", "2.5 / 3.9GB", "2.5 / 3.9GB"],
    ["61개 맞음", "10", "10", "12", "9", "10"],
    ["61개 부분", "21", "20", "18", "17", "18"],
    ["61개 엉뚱", "12", "18", "22", "17", "15"],
    ["61개 틀림", "1", "1", "1", "1", "1"],
    ["61개 모름", "17", "12", "8", "17", "17"],
    ["74문항 정답", "111", "115", "109", "103", "109"],
    ["74문항 오답", "10", "7", "12", "15", "11"],
    ["평균 응답", "0.9초", "0.7초", "0.8초", "0.6초", "0.6초"],
  ], [2038, 1520, 1520, 1520, 1520, 1520]),
  Caption("표 2. 커뮤니티 질문 61개(Claude 예비 판정, AI 평가)와 실사용 74문항(자동 채점)"),
  B("**v3:** 엉뚱은 22→17개로 줄었지만 문장을 너무 적게 골라(평균 답 길이 126자→81자) 정답이 103개로 줄었다. 정답을 '질문 문서의 문장만'으로 좁힌 것이 원인으로 보였다."),
  B("**v4:** 정답을 8B가 고른 문장 전부로 바꿔 다시 학습했다. 원본 4B와 정답 수는 같고(109), **엉뚱이 22개에서 15개로** 줄었다. 학습 효과는 '답이 없을 때 고르지 않기'에서 나타났다."),
  B("**8B와 비교:** 61개의 맞음·모름은 같지만 엉뚱이 3개 많고 74문항 정답이 2개 적다. 8B보다 낫지는 않지만, GPU 메모리를 38%(6.3→3.9GB) 줄이면서 거의 가까운 결과를 냈다."),
  B("레드스톤 목표 해석 1문항(OR)은 원본 4B와 v4 모두 틀린다. 이 호출은 학습 범위에 넣지 않았다."),
  H2("6.4 입력·출력 토큰 한도"),
  P("216문항, 218번의 LLM 호출에서 실제 사용량을 쟀다. 가장 긴 입력은 2,042토큰(문맥 8,192의 25%), 가장 긴 출력은 224토큰이었다. Ollama는 문맥보다 긴 입력을 조용히 잘라내므로(1,024 문맥에 18,017토큰을 넣으면 514토큰만 읽음) truncate: false를 보내 넘치면 실패로 처리하게 했다. 출력 한도는 512에서 1,024로 올렸다. 문맥은 늘려도 지금 답이 달라지지 않고 GPU 메모리만 늘어(4B 기준 16k 5.0GB, 32k 7.6GB) 8,192로 유지했다."),

  H1("7. 배포"),
  B("**사양에 따른 모델 선택:** 설치기가 그래픽 메모리를 읽어 7.5GB 이상이면 8B, 그보다 작거나 알 수 없으면 미세 조정 4B를 권장한다. 사용자는 둘 다 고를 수 있다."),
  B("**미세 조정 모델 배포:** 이 모델은 Ollama 공식 저장소에 없으므로 공유 ZIP의 'AI 모델' 폴더에 GGUF(2.5GB)와 라이선스 안내를 넣었다. 설치 도우미가 크기와 SHA-256을 확인한 뒤 ollama create로 등록한다."),
  B("**설치기:** Windows x64 간편 설치 EXE가 Fabric Loader, 모드 JAR, Backend, 내장 Python을 설치하고 선택 시 Ollama와 모델까지 준비한다. 실제 생성 검사가 성공해야 설정을 저장한다. 삭제 프로그램도 제공한다."),
  B("**GitHub Release:** 파일 하나당 2GB 제한 때문에 공유 ZIP을 두 조각(.001/.002)으로 나누고 합치는 Join-MineAssist.cmd를 함께 올렸다(v0.28.3-20261207)."),

  H1("8. 한계와 향후 과제"),
  B("평가 판정은 Claude가 한 AI 평가다. 사람이 다시 확인하지 않았다."),
  B("고르기 형식은 지식에 없는 질문에 '잘 몰라요'로 답한다. 지식을 넓히는 것이 정확도를 올리는 가장 직접적인 방법이다."),
  B("주변 몹, 밝기, 바라보는 블록, 주변 용암은 읽지 않는다. 답에도 이 한계를 밝힌다."),
  B("레드스톤은 NOT·AND·OR 목표만 지원하며, 정확한 고장 부품을 확정하지 않는다. LLM의 가설은 재측정으로 확인해야 한다."),
  B("미세 조정 4B는 8B보다 엉뚱한 답이 조금 많다. 레드스톤 목표 해석까지 학습 자료에 넣거나, 사람이 검토한 정답으로 학습하면 더 나아질 수 있다."),
  B("단계별 건설 안내는 검사 기반만 만들었고 아직 완성하지 못했다."),

  H1("9. 개발 환경과 실행 방법"),
  P("자세한 내용은 저장소의 docs/DEVELOPMENT_ENVIRONMENT.md에 있다. 요약은 다음과 같다."),
  table(["구분", "도구·버전"], [
    ["게임·모드", "Minecraft Java 1.21.10, Fabric Loader 0.17.3, Fabric API 0.136.0+1.21.10, Loom 1.17.20, Gradle 9.5.1, JDK 21"],
    ["Backend", "Python 3.11 이상 (표준 라이브러리만 사용, 배포본은 내장 Python 3.14.10)"],
    ["LLM 실행", "Ollama 0.40.x, qwen3:8b-q4_K_M / mineassist-qwen3-4b:pick-v4-q4_K_M"],
    ["설치기", ".NET Framework 4.x C# 컴파일러"],
    ["미세 조정", "PyTorch 2.6.0+cu118, transformers 4.57.3, peft 0.17.1, accelerate 1.10.1, bitsandbytes 0.48.2, llama.cpp, Visual Studio MSVC + CMake, RTX 4070 SUPER 12GB"],
    ["개발 보조", "Git, GitHub, Claude Code·Codex(코드 작성 보조와 AI 평가)"],
  ], [2000, 7638]),
  gap(),
  H3("빌드와 테스트"),
  ...Code([
    "verify-project.cmd                                 (설정 확인 + check build)",
    "gradlew.bat clean check build --no-daemon          (Java·Python 테스트, 모드 JAR)",
    "gradlew.bat windowsInstaller --no-daemon           (설치 EXE와 공유 ZIP)",
  ]),
  H3("개발 중 실행"),
  ...Code([
    "ollama pull qwen3:8b-q4_K_M",
    "start-ai-backend.cmd                               (AI Backend, 127.0.0.1:8765)",
    "gradlew.bat :fabric:runClient --no-daemon          (개발 클라이언트)",
    "게임 안: /ai status → K 키 또는 /ai <질문>, 레드스톤은 /ai logic",
  ]),
  P("최종 검증: Backend 단위 테스트 365개 통과, 설치기 C# 테스트 통과, windowsInstaller 빌드 성공(2026-12-06~07)."),

  H1("10. 제출물 구성"),
  table(["제출물", "내용"], [
    ["최종 보고서", "이 문서 (Word, PDF)"],
    ["소스 코드 ZIP", "Git 저장소 전체(모드, Backend, 지식, 설치기, 도구, 학습 자료, 문서, 개발 환경 문서). 모델 가중치와 빌드 산출물은 제외"],
    ["실행물 ZIP", "공유 ZIP: 간편 설치 EXE, 모드 JAR, Backend, 내장 Python, 미세 조정 4B GGUF, 한국어 사용 가이드"],
    ["GitHub", "https://github.com/abdhsdla3-sudo/MineAssist (소스, 문서, 보고서), Releases에 실행물"],
  ], [2400, 7238]),
];

const doc = new Document({
  creator: "정민규",
  title: "MineAssist 최종 보고서",
  styles: {
    default: { document: { run: { font: FONT, size: 21 } } },
    paragraphStyles: [
      { id: "Normal", name: "Normal", quickFormat: true, run: { font: FONT, size: 21 } },
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 32, bold: true, color: "1F3864" }, paragraph: { spacing: { before: 360, after: 160 }, keepNext: true, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 26, bold: true, color: "2E5496" }, paragraph: { spacing: { before: 240, after: 120 }, keepNext: true, outlineLevel: 1 } },
      { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 22, bold: true }, paragraph: { spacing: { before: 160, after: 80 }, keepNext: true, outlineLevel: 2 } },
    ],
  },
  numbering: { config: [
    { reference: "bullets", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 500, hanging: 300 } } } },
                                     { level: 1, format: LevelFormat.BULLET, text: "–", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 900, hanging: 300 } } } }] },
    { reference: "steps", levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 500, hanging: 300 } } } }] },
  ] },
  features: { updateFields: true },
  sections: [{
    properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: 1134, bottom: 1134, left: 1134, right: 1134 } }, titlePage: true },
    footers: {
      default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ font: FONT, children: [PageNumber.CURRENT], size: 18 })] })] }),
      first: new Footer({ children: [] }),
    },
    children: [...cover, ...body],
  }],
});

Packer.toBuffer(doc).then((buf) => { fs.writeFileSync(OUT, buf); console.log("wrote", OUT, buf.length); });
