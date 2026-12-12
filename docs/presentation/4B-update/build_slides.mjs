// Reusable Artifact Session callback. Call with the connected presentation and
// input { stage: 'cover' | 'training' | 'results', background: absolute PNG path }.
const C = { white:'#F7F9FF', muted:'#BAD0EE', green:'#B8E2BF', orange:'#FFD49D', border:'#8EA8CA', panel:'#17304F' };
const BASE = 'https://github.com/abdhsdla3-sudo/MineAssist/blob/main/';
function text(s, value, x, y, w, h, size=24, bold=false, color=C.white) {
  const t=s.shapes.add({geometry:'textbox',position:{left:x,top:y,width:w,height:h},fill:'none',line:{fill:'none',width:0}});
  t.text=value;
  t.text.style={typeface:'Malgun Gothic',fontSize:size,bold,color,verticalAlignment:'top',wrap:'square',autoFit:'none',insets:0};
  return t;
}
function base(p,bg,page,title) {
  const s=p.slides.add({width:1280,height:720});
  s.background.fill='#091831';
  s.images.add({path:bg,alt:'AI로 생성한 마인크래프트 분위기의 장식 배경. 실제 게임 시연 화면이 아님.',fit:'cover',position:{left:0,top:0,width:1280,height:720}});
  text(s,String(page),1212,42,34,24,15,true);
  if(title) text(s,title,98,78,1090,78,44,true);
  return s;
}
function panel(s,x,y,w,h) {
  s.shapes.add({geometry:'rect',position:{left:x,top:y,width:w,height:h},fill:'none',line:{fill:C.border,width:2.5,style:'solid'}});
}
function table(s,values,x,y,w,h,widths) {
  const t=s.tables.add({rows:values.length,columns:values[0].length,left:x,top:y,width:w,height:h,columnWidths:widths,values});
  t.cells.block({row:0,column:0,rowCount:values.length,columnCount:values[0].length}).assign({fill:C.panel,textStyle:{typeface:'Malgun Gothic',fontSize:23,color:C.white},margins:{left:14,right:12,top:10,bottom:8},anchor:'center'});
  t.borders.assign({fill:'#C8D6EA',width:1,style:'solid'});
  t.cells.block({row:0,column:0,rowCount:1,columnCount:values[0].length}).assign({fill:'#38516F',textStyle:{typeface:'Malgun Gothic',fontSize:23,bold:true,color:C.white}});
  for(let r=0;r<values.length;r++) t.rows[r].height=h/values.length;
  return t;
}
function note(s,body,paths) {
  s.speakerNotes.text=body+'\n\n자료 출처\n'+paths.map(p=>BASE+p).join('\n')+'\n\n배경: OpenAI 내장 image_gen으로 생성한 장식용 복셀 일러스트. 실제 시연 화면이 아님. 기존 슬라이드 9·11·12의 남색 배경, 제목 위치, 테두리와 표 배치를 참고함.';
}
export async function build({presentation,input}) {
  const bg=input.background;
  if(input.stage==='cover') {
    // This deck is created for this task and currently contains only its cover/blank.
    if(presentation.slides.items.length) presentation.slides.delete(presentation.slides.items.map((_,i)=>i));
    const s=base(presentation,bg,14);
    text(s,'4B 모델 경량화와\n미세 조정',98,190,1060,170,56,true);
    text(s,'MineAssist 발표 이후 보완',100,391,1050,45,29,true,C.muted);
    text(s,'모델 도입 배경 · 학습 방법 · 비교 결과 · 배포와 한계',100,453,1050,46,24,false,C.muted);
    note(s,'기존 발표 이후 추가한 4B 경량화와 미세 조정 내용을 설명한다. 초기 발표의 8B QLoRA 파일럿과 이후 배포용 4B 문장 선택 학습은 서로 다른 실험이다. 이 보완본은 기존 13쪽 발표 뒤에 붙일 수 있도록 14쪽부터 번호를 매겼다.',['README.md','docs/knowledge/MODEL_SIZE_2026-12-06.md']);
    return {slides:presentation.slides.items.length};
  }
  if(input.stage==='training') {
    const a=base(presentation,bg,15,'4B 모델을 도입한 이유');
    text(a,'기록된 모델 크기와 GPU 메모리',98,185,540,45,29,true);
    table(a,[['항목','8B','4B v4'],['모델 파일','5.2GB','2.5GB'],['GPU 메모리','약 6.3GB','약 3.9GB']],98,244,512,235,[230,141,141]);
    text(a,'발표 이후 받은 피드백',671,185,510,45,29,true);
    panel(a,671,244,511,235);
    text(a,'게임과 함께 실행할 때의\n모델 메모리 부담 줄이기',696,267,458,78,27,true);
    text(a,'접근 방법',696,365,458,36,25,true,C.muted);
    text(a,'기존 문장 선택 작업에 맞춰\n4B 모델을 QLoRA로 미세 조정',696,407,458,62,23);
    text(a,'GPU 메모리 약 38% 감소',100,510,1070,45,30,true,C.green);
    text(a,'2026-12-06 실험 기록 기준 · 게임 동시 실행 시 FPS·지연은 추가 측정 필요',100,563,1090,48,18,false,C.muted);
    note(a,'8B는 파일 약 5.2GB, 기록된 GPU 메모리 약 6.3GB이며 미세 조정 4B는 파일 약 2.5GB, GPU 메모리 약 3.9GB다. 메모리 감소율은 (6.3-3.9)/6.3=약 38.1%다. 이는 서로 다른 모델 크기 간 비교다. QLoRA가 같은 4B의 실행 메모리를 줄였다고 주장하지 않는다. 게임과 동시에 실행한 FPS나 지연을 새로 측정한 결과는 아니다.',['README.md','docs/knowledge/MODEL_SIZE_2026-12-06.md']);
    const b=base(presentation,bg,16,'4B 문장 선택 학습 과정과 예시');
    panel(b,98,194,512,330);panel(b,671,194,511,330);
    text(b,'학습 과정',124,216,458,42,29,true);
    text(b,'① 기반 모델 고정',124,272,458,36,25,true,C.muted);
    text(b,'Qwen3-4B-Instruct-2507 · NF4 4비트',124,309,458,40,21);
    text(b,'② LoRA 어댑터 학습',124,359,458,36,25,true,C.muted);
    text(b,'원래 가중치 고정 · r8 / alpha16 · 3에폭',124,396,458,40,21);
    text(b,'③ 개발 손실로 체크포인트 선택',124,446,458,36,25,true,C.muted);
    text(b,'1에폭 선택 · 손실 0.971에서 0.105',124,483,458,33,21);
    text(b,'실제 고정 학습 사례',697,216,458,42,29,true);
    text(b,'질문',697,271,458,35,24,true,C.muted);
    text(b,'“연료 하나로 몇 개를 구워?”',697,309,458,40,25,true);
    text(b,'후보 문장 k1-2 (발췌)',697,360,458,34,23,true,C.muted);
    text(b,'석탄·숯 8개, 석탄 블록 80개,\n용암 양동이 100개 …',697,398,458,64,22);
    text(b,'목표 출력   {"picks": ["k1-2"]}',697,483,458,34,22,true,C.green);
    text(b,'학습 457개 · 개발 검증 43개 · 문서 단위 분리',100,549,1090,40,25,true);
    text(b,'정답은 8B 교사 모델의 문장 선택 결과이며, 사람이 문항별로 검토한 정답은 아님',100,593,1090,30,17,false,C.muted);
    note(b,'배포용 pick-v4는 학습 457개와 개발 검증 43개다. 학습 문서와 개발 문서를 분리했고 기존 평가 질문은 학습에서 제외했다. 학습 목표는 답변 문장 전체를 새로 쓰는 것이 아니라 실제 Backend가 제시한 후보 문장 ID를 고르는 것이다. 예시는 training/pick-v4/train.jsonl의 pos-wiki_smelting_fuel-0이다. 원본 후보 문장 전체: 연료 1개로 구울 수 있는 수: 석탄·숯 8개, 석탄 블록 80개, 용암 양동이 100개, 블레이즈 막대 12개, 말린 켈프 블록 20개, 원목·판자 1.5개, 막대기 0.5개. 고정 데이터의 예제를 발췌한 것이며 새 모델 응답을 생성한 시연이 아니다. pick-v4 학습셋 안에는 동일 사용자 프롬프트가 반복된 추가 행 5개가 있지만 학습/검증 간 프롬프트 중복은 없다.',['training/pick-v4/manifest.json','training/pick-v4/train.jsonl','tools/finetuning/run_pick.py','docs/knowledge/MODEL_SIZE_2026-12-06.md']);
    return {slides:presentation.slides.items.length};
  }
  if(input.stage==='results') {
    const a=base(presentation,bg,17,'원본 4B·미세 조정 4B·8B 비교');
    text(a,'같은 커뮤니티 질문 61개',98,185,720,44,29,true);
    const t=table(a,[['판정','원본 4B','학습 4B v4','8B'],['맞음','12','10','10'],['부분정답','18','18','21'],['관계없는 답','22','15','12'],['틀린 사실','1','1','1'],['모름','8','17','17']],98,244,718,294,[216,162,178,162]);
    t.cells.block({row:3,column:2,rowCount:1,columnCount:1}).assign({textStyle:{typeface:'Malgun Gothic',fontSize:25,bold:true,color:C.green}});
    text(a,'관계없는 답 감소',858,246,326,40,27,true,C.green);
    text(a,'원본 4B 22건\n학습 4B 15건',858,291,326,68,24);
    text(a,'맞음은 늘지 않음',858,380,326,40,27,true,C.orange);
    text(a,'원본 4B 12건\n학습 4B 10건',858,425,326,68,24);
    text(a,'8B와 동등한 성능을 확보했다고 결론 내리지는 않음',100,557,1080,39,26,true);
    text(a,'2026-12-06 실험 기록 · Claude 예비 판정 · 개선에 반복 사용한 개발 비교용 질문',100,601,1090,28,17,false,C.muted);
    note(a,'표는 README 및 모델 경량화 기록의 pick-v4 최종 비교를 따른다. 각 모델의 합은 61개다. 원본 4B는 12+18+22+1+8, 학습 4B는 10+18+15+1+17, 8B는 10+21+12+1+17이다. 관계없는 답은 7개 줄었지만 맞음은 2개 줄었고 모름은 9개 늘었다. 문항을 여러 개선에 사용했으므로 독립 최종 시험으로 해석하지 않는다. 판정은 사람 채점이 아니라 Claude 예비 판정이다. 이 슬라이드는 기존 문서의 집계표에 근거한다. 최신 원본 답변 JSON·판정 CSV 일부는 현재 Git 소스에 없어 재검산하지 못했고, 이번에 재평가한 결과로 제시하지 않는다.',['README.md','docs/knowledge/MODEL_SIZE_2026-12-06.md','sources/community-questions-heldout-2026-12-06.json']);
    const b=base(presentation,bg,18,'배포 구성과 남은 검증');
    panel(b,98,194,512,330);panel(b,671,194,511,330);
    text(b,'배포에 반영한 내용',124,216,458,42,29,true);
    text(b,'사양에 따른 4B·8B 선택',124,279,458,38,25,true,C.muted);
    text(b,'설치기가 PC 사양을 확인해 모델 권장',124,321,458,50,22);
    text(b,'미세 조정 4B 모델 제공',124,388,458,38,25,true,C.muted);
    text(b,'GGUF Q4_K_M 변환 후 Ollama 등록\n전체 배포 묶음에 4B 모델 포함',124,430,458,72,22);
    text(b,'현재 한계와 추가 검증',697,216,458,42,29,true);
    text(b,'답변 성능',697,279,458,36,25,true,C.orange);
    text(b,'관계없는 문장 선택·지식 공백이 남음',697,320,458,45,22);
    text(b,'평가와 실행 환경',697,385,458,36,25,true,C.muted);
    text(b,'사람 검토와 새 질문의 독립 평가 필요\n게임 동시 실행 FPS·지연 측정 필요\n다른 PC의 최초 설치 검증 필요',697,428,458,87,22);
    text(b,'메모리 부담을 줄이는 선택지를 추가했으며, 성능 검증은 계속 필요',100,552,1090,72,27,true);
    note(b,'Qwen3 8B Q4_K_M과 직접 미세 조정한 4B pick-v4 Q4_K_M을 설치기에서 선택한다. 기존 사용자용 배포 모델 이름은 mineassist-qwen3-4b:pick-v4-q4_K_M이다. 모델 파일의 크기와 SHA-256을 확인해 등록한다. 지원 기준은 Minecraft Java Edition 1.21.10, Windows x64다. 한계는 README의 현재 기록을 따른다. 초기 8B 파일럿과 4B 배포용 학습의 데이터·목표를 구분해 설명한다.',['GETTING_STARTED.md','README.md','distribution/ai-setup.json','docs/DEVELOPMENT_ENVIRONMENT.md']);
    return {slides:presentation.slides.items.length};
  }
  throw new Error('Unknown build stage');
}
