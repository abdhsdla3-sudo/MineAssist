// MineAssist 최종 보고서 생성기 (발표본 PPT 기준 + 발표 후 피드백 반영 내용)
// 사용: node build_report.js <저장소 경로> <출력.docx>   (npm docx@9 필요)
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, HeadingLevel, AlignmentType, Table, TableRow, TableCell,
  WidthType, BorderStyle, ShadingType, ImageRun, TableOfContents, PageBreak, Footer, PageNumber,
  LevelFormat, ExternalHyperlink,
} = require("docx");

const ROOT = process.argv[2];
const OUT = process.argv[3];
const FIG = path.join(ROOT, "docs", "report", "figures");
const FONT = { ascii: "Segoe UI", hAnsi: "Segoe UI", eastAsia: "Malgun Gothic", cs: "Malgun Gothic" };
const MONO = { ascii: "Consolas", hAnsi: "Consolas", eastAsia: "Malgun Gothic", cs: "Consolas" };

// ---------- helpers ----------
function runs(text, opts = {}) {
  const parts = text.split(/(\*\*[^*]+\*\*)/g).filter(Boolean);
  return parts.map((s) => s.startsWith("**")
    ? new TextRun({ text: s.slice(2, -2), bold: true, font: FONT, ...opts })
    : new TextRun({ text: s, font: FONT, ...opts }));
}
const P = (text) => new Paragraph({ children: runs(text), spacing: { after: 120, line: 300 } });
const H1 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun({ text: t, font: FONT })] });
const H2 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun({ text: t, font: FONT })] });
const H3 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_3, children: [new TextRun({ text: t, font: FONT })] });
const B = (text, level = 0) => new Paragraph({ numbering: { reference: "bullets", level }, children: runs(text), spacing: { after: 60, line: 290 } });
const N = (text) => new Paragraph({ numbering: { reference: "steps", level: 0 }, children: runs(text), spacing: { after: 60, line: 290 } });
const Caption = (t) => new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 60, after: 200 }, children: [new TextRun({ font: FONT, text: t, size: 18, color: "555555" })] });
const Code = (lines) => lines.map((l, i) => new Paragraph({
  spacing: { after: i === lines.length - 1 ? 160 : 0, line: 260 },
  shading: { type: ShadingType.CLEAR, fill: "F2F2F2", color: "auto" },
  indent: { left: 200, right: 200 },
  children: [new TextRun({ text: l || " ", font: MONO, size: 18 })],
}));
const border = { style: BorderStyle.SINGLE, size: 4, color: "A6A6A6" };
const borders = { top: border, bottom: border, left: border, right: border };
function table(headers, rows, widths, opts = {}) {
  const total = widths.reduce((a, b) => a + b, 0);
  const cell = (text, w, head, bold) => new TableCell({
    borders, width: { size: w, type: WidthType.DXA },
    shading: head ? { fill: "D9E2F3", type: ShadingType.CLEAR, color: "auto" } : undefined,
    margins: { top: 60, bottom: 60, left: 100, right: 100 },
    children: [new Paragraph({ spacing: { after: 0, line: 260 }, children: runs(String(text), { size: 18, bold: head || bold }) })],
  });
  return new Table({
    width: { size: total, type: WidthType.DXA }, columnWidths: widths,
    rows: [
      new TableRow({ tableHeader: true, cantSplit: true, children: headers.map((h, i) => cell(h, widths[i], true)) }),
      ...rows.map((r, ri) => new TableRow({ cantSplit: true, children: r.map((c, i) => cell(c, widths[i], false, opts.boldRow === ri)) })),
    ],
  });
}
const gap = () => new Paragraph({ spacing: { after: 120 }, children: [] });
function slide(n, caption) {
  const file = `slide${String(n).padStart(2, "0")}.png`;
  return [
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 120 }, keepNext: true, children: [new ImageRun({
      type: "png", data: fs.readFileSync(path.join(FIG, file)), transformation: { width: 560, height: 315 },
      altText: { title: caption, description: caption, name: file } })] }),
    Caption(caption),
  ];
}

// ---------- 표지·목차 ----------
const cover = [
  new Paragraph({ spacing: { before: 2600 }, children: [] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 200 }, children: [new TextRun({ font: FONT, text: "LLM 프로젝트 최종 보고서", size: 28, color: "555555" })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 200 }, children: [new TextRun({ font: FONT, text: "MineAssist", size: 64, bold: true, color: "1F3864" })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 100 }, children: [new TextRun({ font: FONT, text: "게임 상태를 읽는 마인크래프트 가이드", size: 32 })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 1800 }, children: [new TextRun({ font: FONT, text: "로컬 LLM 기반 야생 안내 · 레드스톤 회로 질문", size: 24, color: "555555" })] }),
  ...[["과목명", "LLM"], ["학번", "20221260"], ["이름", "정민규"], ["제출일", "2026년 12월 10일"]].map(([k, v]) =>
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 120 }, children: [new TextRun({ font: FONT, text: `${k}   `, size: 26, color: "555555" }), new TextRun({ font: FONT, text: v, size: 26, bold: true })] })),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 600 }, children: [
    new ExternalHyperlink({ link: "https://github.com/abdhsdla3-sudo/MineAssist", children: [new TextRun({ font: FONT, text: "https://github.com/abdhsdla3-sudo/MineAssist", style: "Hyperlink", size: 22 })] })] }),
  new Paragraph({ children: [new PageBreak()] }),
  new Paragraph({ spacing: { after: 200 }, children: [new TextRun({ text: "목차", font: FONT, size: 32, bold: true, color: "1F3864" })] }),
  new TableOfContents("목차", { hyperlink: true, headingStyleRange: "1-2" }),
  new Paragraph({ children: [new PageBreak()] }),
];

// ---------- 본문 ----------
const body = [
  P("이 보고서는 프로젝트 발표본(13쪽)의 내용을 기준으로 정리하고(1~6장), 발표 뒤 받은 피드백에 따라 무엇을 어떻게 고쳤는지(7장)를 덧붙였다. 그림의 대부분은 발표본의 해당 쪽이다."),

  H1("1. 배경과 목표"),
  H2("1.1 왜 게임 안에 가이드가 필요할까?"),
  P("마인크래프트를 처음 하는 사람은 두 곳에서 자주 막힌다."),
  B("**야생:** \"지금 동굴에 가도 될까?\", \"이 다이아몬드는 어떻게 캐?\" 같은 질문은 내 체력과 가방에 따라 답이 달라진다. 검색이나 일반 챗봇은 내 상태를 모른다."),
  B("**레드스톤:** \"레버를 켰는데 왜 램프가 안 켜져?\" 같은 질문은 내가 만든 회로의 배치를 봐야 답할 수 있다."),
  P("MineAssist는 Minecraft Java Edition 1.21.10용 Fabric 모드로, 게임 안에서 질문을 받으면 **실제 게임 상태를 읽고**, 버전에 맞는 게임 지식을 찾아, **이 PC에서 돌아가는 LLM(Qwen3)**으로 답한다. 인터넷이나 유료 API가 필요 없다."),
  H2("1.2 기존 AI 도우미 모드와의 차이"),
  table(["", "하는 일", "MineAssist와 다른 점"], [
    ["TECHNIS (Modrinth)", "체력·인벤토리를 읽는 음성 도우미, 위험 알림. Groq API(클라우드) 사용", "MineAssist는 로컬 모델로 동작하고, 회로 배치까지 읽어 답한다"],
    ["Packwise AI Assistant (CurseForge)", "아이템·모드·제작법 검색 정보 설명, 로컬 Ollama 옵션", "MineAssist는 검색 정보에 더해 지금 플레이어 상태를 근거로 다음 행동을 안내한다"],
  ], [2600, 3519, 3519]),
  Caption("표 1. 기존 모드와의 비교 (각 모드의 공개 기능 설명 기준, 발표본 4쪽)"),
  H2("1.3 목표"),
  B("**야생:** 체력과 소지품을 읽고 지금 먼저 할 행동을 안내한다."),
  B("**레드스톤:** 회로에 대한 기초 질문에, 실제로 놓인 부품의 배치와 신호 상태를 근거로 원인을 짚어 준다."),
  B("**믿을 수 있는 LLM 사용:** 확실한 사실은 코드가 판정하고, LLM은 검토된 문장을 고르거나 원인 가설을 세우는 일만 맡긴다."),

  H1("2. 사용 방법"),
  ...slide(5, "그림 1. 게임에서 MineAssist 사용하기 (발표본 5쪽)"),
  N("K 키로 질문 창을 열거나 채팅에 /ai [질문]을 입력한다."),
  N("게임 채팅에서 자세한 답을, 화면 알림(HUD)에서 요약을 본다."),
  N("안내에 따라 탐험 준비를 보완하거나, 회로를 고친 뒤 다시 확인한다."),

  H1("3. 결과: 야생 안내와 회로 질문"),
  H2("3.1 지금 상태로 야생에 나가도 될까?"),
  ...slide(6, "그림 2. 야생 질문과 안내 결과 (발표본 6쪽)"),
  P("체력 약 6.4/20, 허기 15/20, 음식 15개, 횃불 15개인 상태에서 \"지금 상태로 야생에 나가도 될까?\"라고 물었다. MineAssist는 실제 수치를 먼저 확인해 보여 주고 **\"출발 전에 체력 회복부터\"** 하라고 안내했다. 체력이 절반 이하일 때의 이 경고는 코드가 고정으로 붙이므로 LLM이 지우거나 바꿀 수 없다."),
  H2("3.2 레버를 켰는데 왜 램프가 안 켜졌을까?"),
  ...slide(7, "그림 3. 회로 질문과 수정 전후 (발표본 7쪽)"),
  P("레버를 켜고 레드스톤 신호 세기가 15인데도 램프가 꺼져 있는 회로에서 그대로 질문했다. MineAssist는 플레이어가 바라보는 주변의 실제 부품(레버, 레드스톤 가루, 중계기, 램프)과 방향·신호 상태를 읽고, **중계기의 입력 쪽에 램프가 놓여 있다**는 배치 문제를 짚었다. 사용자가 중계기 출력이 램프를 향하도록 방향을 바꾸자 같은 레버 상태에서 램프가 켜졌다."),
  P("회로는 사람이 고쳤다. MineAssist가 하는 일은 질문을 받았을 때 관측한 배치를 근거로 \"어디를 확인할지\"를 알려 주는 것이다. 관측하지 않은 부품을 있는 것처럼 고치라고 하는 답은 코드가 걸러 낸다."),

  H1("4. 시스템 구조"),
  ...slide(8, "그림 4. 게임 상태를 반영한 답변 흐름 (발표본 8쪽)"),
  table(["단계", "담당", "하는 일"], [
    ["① 게임 상태 수집", "Fabric 모드 (Java)", "체력·허기·장비·인벤토리, 바라보는 주변의 회로 부품과 신호 세기를 읽는다. 질문에 필요한 상태만 모은다"],
    ["② 상태 확인·검색", "Python Backend", "측정값을 검증하고 규칙으로 판정한다(체력 절반 이하, 곡괭이 등급 등). 버전에 맞는 지식 5,394개에서 관련 문서를 찾는다(RAG)"],
    ["③ LLM", "Ollama + Qwen3", "야생·지식 질문은 검토된 문장 중 질문에 맞는 것을 고른다. 회로 질문은 관측을 근거로 원인 가설과 점검 방법을 만든다"],
    ["④ 표시", "Fabric 모드", "채팅에 상세 답변, HUD에 요약을 보여 준다"],
  ], [2000, 2000, 5638]),
  gap(),
  P("모든 통신은 이 PC 안(127.0.0.1)에서만 일어난다. Backend나 LLM이 꺼져 있어도 게임은 정상 동작하고, 답은 규칙·지식 답변으로 바뀐다. LLM 출력은 코드가 형식·참조·사실 검사를 하고, 실패하면 보여 주지 않는다."),

  H1("5. LLM 설계"),
  H2("5.1 Qwen3 8B를 선택한 근거 (발표 시점)"),
  ...slide(9, "그림 5. Qwen3 8B를 선택한 근거 (발표본 9쪽)"),
  P("처음에는 Qwen3 4B를 썼다. 그런데 레버와 램프만 있고 횃불이 없는 회로에서 4B가 \"횃불의 부착 방향이 잘못되었다\"처럼 없는 부품을 진단했다. 그래서 같은 74개 합성 시나리오로 두 모델을 수동 채점해 비교했고, 정답이 더 많은 8B(Q4_K_M)를 택했다."),
  table(["", "Qwen3 4B", "Qwen3 8B"], [
    ["정답", "48/74", "60/74"],
    ["부분 정답", "15", "10"],
    ["오답 / 무응답", "10 / 1", "4 / 0"],
    ["응답 시간 중앙값", "1.4~1.6초", "1.7~1.8초"],
  ], [3638, 3000, 3000]),
  Caption("표 2. 동일한 합성 시나리오 74개, 수동 채점, 3회 실행별 중앙값 범위 (발표본 9쪽)"),
  H2("5.2 LLM에게 답을 쓰게 할까, 고르게 할까?"),
  ...slide(10, "그림 6. 직접 작성과 문장 선택 비교 (발표본 10쪽)"),
  P("8B 모델에게 근거 문서를 주고 답을 직접 쓰게 하자, 맞는 근거를 보고도 옮겨 쓰다가 뜻을 바꿨다. \"가스트 처치 방법\"에 \"철 곡괭이로 화염구를 공격하세요\"라고 쓴 것이 대표적이다. 그래서 LLM은 검토된 지식 문장의 번호만 고르고({\"picks\": [...]}), 화면에는 그 원문을 그대로 보여 주는 **고르기(pick)** 형식으로 바꿨다."),
  table(["방식", "정답", "부분", "오답", "모름"], [
    ["근거를 보고 직접 작성", "28", "12", "13", "6"],
    ["검토된 문장 선택 (현재)", "41", "9", "0", "9"],
  ], [3638, 1500, 1500, 1500, 1500], { boldRow: 1 }),
  Caption("표 3. 평가 입력 59개, Claude AI 채점 (발표본 10쪽)"),
  H2("5.3 QLoRA 학습 시도 (발표 시점)"),
  ...slide(11, "그림 7. QLoRA 학습 과정과 실제 예시 (발표본 11쪽)"),
  P("Qwen3 8B를 4비트(NF4)로 불러와 원본 가중치는 고정하고 LoRA 어댑터만 학습했다. 합성 학습 사례 96개를 3에폭(가중치 업데이트 36회) 학습했다. 예: 질문 \"다이아몬드가 보여. 어떻게 해?\", 입력 근거 \"현재 도구는 돌 곡괭이, 철 곡괭이 이상 필요\", 목표 답변 \"돌 곡괭이로는 다이아몬드를 얻을 수 없어요. 철 곡괭이를 준비해 주세요.\""),
  ...slide(12, "그림 8. QLoRA 학습 결과와 배포 판단 (발표본 12쪽)"),
  P("같은 평가 사례 16개에서 출처 ID와 인용문이 일치한 사례가 3건에서 16건으로 늘었다. 하지만 \"철 곡괭이로 다이아몬드를 얻을 수 없다\"는 오답도 자동 검사를 통과했다. 내용 정확도를 검증할 수 없어 어댑터 배포를 보류하고 기존 Qwen3 8B를 유지했다."),

  H1("6. 발표 시점의 결론"),
  table(["구분", "결과"], [
    ["모드 구현", "야생 준비 안내, 레드스톤 회로 질문에 대한 배치 기반 안내와 수정 후 재확인"],
    ["LLM 설계", "로컬 Qwen3 8B가 검토된 안내 문장을 선택"],
    ["QLoRA", "인용 형식은 개선, 내용 정확도 검증 부족으로 배포 보류"],
    ["후속 과제", "다양한 플레이 상황에서 답변 정확성 검증"],
  ], [2400, 7238]),

  // ===================== 7. 피드백 반영 =====================
  H1("7. 발표 후 피드백과 수정 내용"),
  H2("7.1 받은 피드백"),
  table(["번호", "피드백", "문제가 된 점"], [
    ["①", "AI가 만든 문장으로 시험하지 말고, 직접 만든 질문이나 커뮤니티의 실제 질문으로 평가하라", "발표의 74개 시나리오와 59개 평가 입력, QLoRA 학습 사례가 모두 합성(AI 생성) 문장이었다. 잘못된 문장이 섞이거나 실제 질문과 말투·난이도가 달라 성능이 부풀려질 수 있다"],
    ["②", "실시간으로 플레이하면서 쓰려면 모델이 가벼워야 한다. 성능을 떨어뜨리지 않으면서 모델 크기를 줄여라", "8B는 GPU 메모리를 약 6.3GB 써서 게임과 함께 돌리기 무겁다. 4B는 발표 때 성능이 아쉬웠다"],
  ], [900, 4000, 4738]),
  gap(),
  P("아래는 각 피드백에 대해 진행한 수정이다. 표의 수치 판정은 Claude가 했으므로 **Claude 예비 판정 (AI 평가)**로 표시한다. 결과는 직접 살펴보고 수정 방향을 정했다."),

  H2("7.2 피드백 ①: 실제 질문으로 평가하기"),
  H3("(1) 실제 플레이 기록 기능"),
  P("직접 플레이하며 한 질문을 평가에 쓰기 위해 기록 기능을 만들었다. start-play-log.cmd로 Backend를 켜면 질문마다 질문 원문, 당시 게임 상태 전체, 모델 이름, 답변, 응답 시간이 play-log/날짜.jsonl에 쌓인다. 플레이 뒤 play-log.cmd review로 실제 결과(해결 여부, 답변 평가, 스크린샷)를 사람이 입력하고 export로 엑셀용 CSV를 만든다. 인벤토리·주변 블록이 들어가므로 기본은 꺼져 있고 Git에 올리지 않는다. 처음 모은 질문은 용도를 '평가'로 표시해 학습에 쓰지 않게 했다."),
  H3("(2) 커뮤니티 질문 18개로 첫 점검"),
  P("한마포(koreaminecraft.net) 질문 게시판에서 바닐라 Java 질문 18개(야생 10, 레드스톤 회로 8)를 본문 그대로 물었다. 회로 질문은 \"버튼을 부숴도 회로가 켜져 있음\", \"리피터가 자꾸 바뀜\", \"끈끈이 피스톤이 줄어들지 않음\"처럼 초보자의 기초 질문이다."),
  table(["정답", "부분", "오답", "답 없음"], [["0", "6", "7", "5"]], [2409, 2409, 2410, 2410]),
  Caption("표 4. 한마포 질문 18개 첫 결과 — Claude 예비 판정 (AI 평가)"),
  P("합성 질문(59개 중 오답 0)과 달리 실제 질문에서는 정답이 하나도 없었다. 원인은 모델보다 앞 단계에 있었다."),
  B("**검색이 엉뚱한 단어에 끌림:** \"다이아처럼\", \"다이아몬드 곡괭이\" 같은 사연 속 단어가 검색을 정했다. 맞는 지식이 있는데 못 찾은 경우가 5개였다."),
  B("**지식 공백:** 기반암, 든 횃불은 빛나지 않음, 리피터 우클릭으로 지연 변경 등 초보 상식이 없었다."),
  B("**회로 사진이 없는 회로 질문은 부품 정의만 답함:** 원인 대신 \"레드스톤 횃불은 반전 부품\" 같은 정의를 말했다."),
  P("이에 따라 긴 글에서는 실제로 묻는 문장만 검색 기준으로 쓰고(사연에만 나온 단어는 낮은 점수), 질문이 직접 부른 가이드 문서를 원자료보다 먼저 두도록 검색을 고쳤다. 기존 질문 472개의 검색 결과를 비교해 16개가 바뀌었고 나빠진 것은 없었다."),
  H3("(3) 처음 보는 질문으로 다시 측정 (held-out)"),
  P("고친 질문으로 다시 재면 '처음 보는 질문' 측정이 아니므로, 매번 새 질문을 모았다. 질문은 사람이 쓴 글을 그대로 옮기고, **답을 보기 전에 목록을 확정**했다. 답글에서 여러 사람이 같은 답을 했으면 그것을, 한 사람만 답했으면 그 답을 기준 답으로 삼았다."),
  table(["세트", "출처", "결과", "수정 후 (같은 세트)"], [
    ["12-05 (37개)", "한마포 26, 디시인사이드 11", "기준 답과 일치 0/24", "10/24 (개발셋이 됨)"],
    ["12-06 (61개)", "한마포 26, 디시인사이드 35, 바닐라 야생 질문만", "맞음 5 · 부분 14 · 엉뚱 11 · 틀림 1 · 모름 30", "맞음 10 · 부분 21 · 엉뚱 12 · 틀림 1 · 모름 17"],
  ], [1700, 2800, 2569, 2569]),
  Caption("표 5. 커뮤니티 실제 질문 평가 (8B) — Claude 예비 판정 (AI 평가)"),
  H3("직접 검토와 그에 따른 방향 수정"),
  P("12-05 세트(37개)의 결과는 직접 채점하려고 답변 파일을 모두 살펴봤다. 정답·오답 표시는 하지 않았는데, 검토해 보니 이 결과는 **처음부터 평가에 쓰기 어렵다**고 판단했기 때문이다."),
  B("질문 대부분이 MineAssist가 도우려는 야생 초반이 아니라 그 이후의 과정(농장·레이드·엔드 이후)이거나 **게임 버그**를 묻는 글이었다. 이런 질문은 지금의 AI가 답하기 어렵고, 모드의 목적과도 다르다."),
  B("질문 의도가 모드와 달라 정답·부분정답·오답의 **채점 기준이 애매**했다. 커뮤니티 답글도 농담이나 오래된 버전 기준인 경우가 많았다."),
  B("다만 **지식이 실제로 틀린 내용을 답한 부분은 반드시 고쳐야** 한다고 보았다."),
  P("이 피드백에 따라 두 가지를 바꿨다. 첫째, 틀린 지식으로 답한 부분부터 고쳤다(아래). 둘째, 12-06 세트는 질문을 모으기 전에 **범위를 모드의 의도에 맞췄다.** 바닐라 Java 야생 중 게임 지식·진행 질문만 고르고, 버그·크래시·설정·성능, 모드·서버, 명령어·세이브 복구, 잡담, 베드락 전용, 1.21.10에 없는 기능, 사진 없이는 알 수 없는 글은 뺐다."),
  P("12-05 세트에서 틀린 지식으로 답한 부분을 보고 주민 행동(번식·수확·거래 가격), 수상한 자갈과 솔, 엔더의 눈, F3+P 같은 지식을 minecraft.wiki에서 확인해 추가하고, 문장을 떼어 보여 줄 때 주어가 빠지는 문제(\"주민을 공격해 좀비 주민으로…\")와 잘못된 모드 분류(\"평화로움\" 속 \"화로\")를 고쳤다. 같은 37개에서는 0개가 10개로 늘었지만 이는 개발셋에 맞춘 결과였다. **한 번도 보지 않은 12-06 세트에서의 실제 수준은 61개 중 맞음 5개**였다. 이 세트를 보고 두 단어 키워드, 붙여 쓴 말 나누기(\"철주괴\"), 경로 오판을 고친 뒤 맞음 10, 모름 17이 되었다(이 수치도 이제 개발셋 결과다)."),
  P("문장을 고르기 전에 문서를 먼저 고르게 하는 방법과, 질문 단어와 겹치는 문장을 앞에 두는 방법도 시도했지만 나아지지 않아 되돌렸다. 시도와 되돌림은 모두 기록으로 남겼다."),
  H3("(4) 평가 원칙"),
  B("평가 질문은 사람이 쓴 실제 질문만 쓴다. 학습 자료에서 빼고, 겹치는 질문이 0개인지 확인한다."),
  B("답을 보고 고친 세트는 '개발셋'으로 표시하고, 성능은 새로 모은 세트로만 말한다."),
  B("평가 범위는 모드가 도우려는 질문(바닐라 야생의 게임 지식·진행)으로 먼저 정한다. 범위 밖 질문으로 낸 점수는 모드의 성능을 말해 주지 못한다."),
  B("수치 판정은 Claude 예비 판정이다. 결과는 사람이 직접 살펴보고 평가 방향(범위, 고칠 대상)을 정하는 데 썼다."),

  H2("7.3 피드백 ②: 모델을 가볍게"),
  H3("(1) 4B 원본과 8B 저양자화 측정"),
  P("고르기 형식에서는 모델의 일이 쉬워졌으므로 4B로 충분한지 다시 쟀다. 측정은 커뮤니티 질문 61개(Claude 예비 판정)를 기준으로 하고, 발표 때의 74문항(합성 질문이지만 채점 기준이 정해져 있어 자동 채점)을 회귀 확인용으로 함께 봤다."),
  B("**원본 4B:** 맞는 문장을 찾는 능력은 8B와 비슷했지만, 답이 되는 문장이 없을 때도 같은 주제의 다른 문장을 골랐다(셜커 상자 질문에 괭이 문장). '엉뚱' 답이 22개로 8B(12개)의 두 배였다."),
  B("**프롬프트 규칙 추가:** \"답이 되는 문장만 고르고, 없으면 빈 배열이 낫다\"를 넣자 엉뚱은 16개로 줄었지만 맞는 문장까지 빼서 74문항 정답이 109개에서 93개로 떨어졌다. 효과가 없어 되돌렸다."),
  B("**8B Q3_K_M:** GPU 메모리를 1GB 줄였지만 엉뚱이 18개로 늘었다."),
  P("프롬프트로는 해결되지 않아, 발표 때 보류했던 QLoRA를 방식을 바꿔 다시 했다."),
  H3("(2) 4B QLoRA 미세 조정 — 발표 때와 바꾼 점"),
  table(["", "발표 때 시도", "피드백 후"], [
    ["대상 모델", "Qwen3 8B", "Qwen3-4B-Instruct-2507 (모델 크기 축소)"],
    ["학습할 일", "근거를 인용하며 답 쓰기", "검토된 문장 번호 고르기 (실제 배포 형식과 같음)"],
    ["입력", "합성 학습 사례 96개", "실제 Backend가 만드는 고르기 프롬프트 (지식 문서별 질문)"],
    ["정답", "합성 사례의 목표 답변", "8B가 고른 문장 (지식 증류)"],
    ["자료 수", "96개", "v3: 학습 495 / 개발 45, v4: 학습 457 / 개발 43"],
    ["평가", "같은 16개 사례의 자동 검사", "학습에서 뺀 커뮤니티 실제 질문 61개 + 회귀 확인용 74문항, 겹침 0개 확인"],
    ["내용 오류 문제", "자유 문장이라 틀린 내용이 검사를 통과", "모델은 번호만 고르고 화면에는 검토된 원문이 나오므로 새 오류 문장을 만들 수 없다"],
  ], [1700, 3600, 4338]),
  Caption("표 6. QLoRA 학습 방식 비교"),
  P("학습 설정은 NF4 + LoRA r8/α16, 3에폭, 최대 길이 4,096, RTX 4070 SUPER 12GB에서 약 30분이다. 학습 뒤 어댑터를 병합하고 llama.cpp로 GGUF 변환과 Q4_K_M 양자화를 한 다음 Ollama에 등록했다."),
  P("v3는 정답을 '질문 문서의 문장'으로 좁혀 문장을 너무 적게 고르게 되었다(74문항 정답 103개). v4는 8B가 고른 문장 전부를 정답으로 다시 학습했다. v4의 개발셋 손실은 0.971 → **0.105(1에폭)** → 0.107 → 0.114였다. 학습셋 손실은 계속 내려갔지만 학습에 쓰지 않은 문서의 손실이 다시 올라 외우기가 시작된 것으로 보고 1에폭 어댑터를 썼다."),
  table(["", "8B Q4_K_M", "8B Q3_K_M", "4B 원본", "4B v3", "4B v4 (배포)"], [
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
  Caption("표 7. 모델별 결과 — 61개(실제 질문)는 Claude 예비 판정(AI 평가), 74문항(합성, 회귀 확인용)은 자동 채점"),
  B("**원본 4B 대비:** 정답 수는 그대로(74문항 109)이고 엉뚱이 22개에서 15개로 줄었다. 학습 효과는 '답이 없을 때 고르지 않기'에서 나타났다."),
  B("**8B 대비:** 61개의 맞음·모름은 같고 엉뚱이 3개 많으며 74문항 정답이 2개 적다. 8B보다 낫지는 않지만 GPU 메모리를 6.3GB에서 3.9GB로 38% 줄이면서 거의 가까운 결과를 냈다."),
  H3("(3) 입력·출력 토큰 한도"),
  P("216문항에서 실제 사용량을 재 보니 가장 긴 입력은 2,042토큰, 가장 긴 출력은 224토큰이었다. Ollama는 문맥보다 긴 입력을 조용히 잘라내므로 truncate: false로 넘치면 실패 처리하게 했고, 출력 한도는 512에서 1,024로 올렸다. 문맥(8,192)은 늘려도 답이 달라지지 않고 GPU 메모리만 늘어(4B 기준 16k 5.0GB, 32k 7.6GB) 그대로 두었다."),
  H3("(4) PC 사양에 따라 모델 선택"),
  P("기본 모델 하나를 강요하지 않고 설치기가 그래픽 메모리를 읽어 7.5GB 이상이면 8B, 그보다 작으면 미세 조정 4B를 권장하게 했다. 사용자는 둘 다 고를 수 있다. 미세 조정 모델은 Ollama 공식 저장소에 없으므로 공유 ZIP의 'AI 모델' 폴더에 넣고, 설치 도우미가 크기와 SHA-256을 확인한 뒤 Ollama에 등록한다. GitHub Release에는 2GB 제한 때문에 두 조각으로 나눠 올렸다."),

  H2("7.4 발표 때와 지금 비교"),
  table(["항목", "발표 때", "지금"], [
    ["평가 질문", "합성(AI 생성) 74개·59개", "커뮤니티 실제 질문(한마포·디시인사이드) 18+37+61개, 실제 플레이 기록 기능"],
    ["평가 원칙", "합성 질문 회차 평가(답을 보고 고친 회차는 소모 처리)", "모드 범위(바닐라 야생)에 맞춘 질문만, 답 보기 전 목록 확정, 고친 세트는 개발셋으로 분리, 학습과 겹침 0개"],
    ["검색", "키워드 매칭", "묻는 문장 중심 검색, 두 단어 키워드, 붙여 쓴 말 나누기, 경로 오판 수정, 지식 보강"],
    ["모델", "Qwen3 8B 하나 (6.3GB)", "8B 또는 미세 조정 4B (3.9GB)를 사양에 따라 선택"],
    ["QLoRA", "8B 인용 형식, 배포 보류", "4B 고르기 형식, 원본 4B보다 엉뚱 답 감소, 배포"],
    ["토큰 한도", "출력 512, 넘치면 잘림 가능", "출력 1,024, 넘치면 실패 처리(잘라내지 않음)"],
  ], [1700, 3400, 4538]),

  H1("8. 한계와 향후 과제"),
  B("**실제 질문 정확도는 아직 낮다.** 처음 보는 커뮤니티 질문 61개에서 수정 전 맞음은 5개였고, 모름이 절반이었다. 가장 큰 원인은 지식 공백이므로 지식 문서를 넓히는 것이 가장 직접적인 개선 방법이다."),
  B("**수치 판정은 AI 평가다.** 결과는 직접 살펴봤지만, 질문 의도와 채점 기준이 애매해 문항별 사람 판정은 남기지 않았다. 모드의 범위에 맞춘 질문으로 사람이 기준을 정해 채점하는 것이 다음 과제다."),
  B("**학습 자료의 질문은 지식 문서에서 만든 질문이다.** 평가에는 실제 질문만 쓰도록 분리했지만, 학습 정답은 사람이 검토하지 않은 8B의 선택이다. 사람이 검토한 정답으로 다시 학습하면 더 나아질 수 있다."),
  B("**회로 질문은 사진이나 실제 회로가 없으면 원인을 짚기 어렵다.** 커뮤니티 회로 질문은 부품 정의만 답하는 경우가 많았다. 리피터 우클릭, 신호가 인접 블록으로 퍼지는 원리 같은 초보 회로 지식을 더 넣어야 한다."),
  B("주변 몹, 밝기, 바라보는 블록 너머의 위험은 읽지 않는다."),

  H1("9. 개발 환경과 실행 방법"),
  P("자세한 내용은 저장소의 docs/DEVELOPMENT_ENVIRONMENT.md에 있다."),
  table(["구분", "도구·버전"], [
    ["게임·모드", "Minecraft Java 1.21.10, Fabric Loader 0.17.3, Fabric API 0.136.0+1.21.10, Loom 1.17.20, Gradle 9.5.1, JDK 21"],
    ["Backend", "Python 3.11 이상 (표준 라이브러리만 사용, 배포본은 내장 Python 3.14.10)"],
    ["LLM 실행", "Ollama 0.40.x, qwen3:8b-q4_K_M / mineassist-qwen3-4b:pick-v4-q4_K_M"],
    ["설치기", ".NET Framework 4.x C# 컴파일러"],
    ["미세 조정", "PyTorch 2.6.0+cu118, transformers 4.57.3, peft 0.17.1, accelerate 1.10.1, bitsandbytes 0.48.2, llama.cpp, Visual Studio MSVC + CMake, RTX 4070 SUPER 12GB"],
    ["개발 보조", "Git, GitHub, Claude Code·Codex (코드 작성 보조와 AI 평가)"],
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
    "start-play-log.cmd                                 (실제 플레이 기록을 남길 때)",
    "gradlew.bat :fabric:runClient --no-daemon          (개발 클라이언트)",
    "게임 안: /ai status 로 연결 확인 → K 키 또는 /ai <질문>",
  ]),
  P("최종 검증: Backend 단위 테스트 365개 통과, 설치기 C# 테스트 통과, windowsInstaller 빌드 성공."),
  H2("제출물"),
  table(["제출물", "내용"], [
    ["최종 보고서", "이 문서 (Word, PDF)"],
    ["소스 코드 ZIP", "Git 저장소 전체(모드, Backend, 지식, 설치기, 도구, 학습 자료, 문서, 개발 환경 문서). 모델 가중치와 빌드 산출물은 제외"],
    ["실행물 ZIP", "공유 ZIP: 간편 설치 EXE, 모드 JAR, Backend, 내장 Python, 미세 조정 4B 모델, 한국어 사용 가이드"],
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
    { reference: "bullets", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 500, hanging: 300 } } } }] },
    { reference: "steps", levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 500, hanging: 300 } } } }] },
  ] },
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
