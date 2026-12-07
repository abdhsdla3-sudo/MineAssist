# 작업 인계: 모델 크기 줄이기 · 4B 미세 조정 · 사양별 모델 선택 (2026-12-06)

Claude Code가 한 작업을 Codex에게 넘기는 문서다. 자세한 수치와 근거는 [MODEL_SIZE_2026-12-06.md](knowledge/MODEL_SIZE_2026-12-06.md)에 있다.

- **변경은 하나도 커밋하지 않았다.** 작업 트리에는 이 세션 이전의 미커밋 변경도 많이 섞여 있다(`git status` 79개 파일). 이 문서의 "바뀐 파일"만 이번 작업이다.
- 평가 결과는 모두 **Claude 예비 판정(AI 평가)**이다. 사람이 검토한 것이 아니다.

## 1. 배경

교수님 피드백: "성능을 떨어뜨리지 않으면서 모델의 크기를 줄여야 한다." 기준 모델은 `qwen3:8b-q4_K_M`(파일 5.2GB, GPU 6.3GB)이다.

답변 형식은 pick 방식이다. LLM은 후보 지식 문장 id만 `{"picks":[...]}`로 고르고, 코드가 고른 문장을 보여 준다. 빈 배열이면 "모름"이 된다.

## 2. 시도하고 되돌린 것 (코드에 남아 있지 않음)

| 시도 | 결과 | 상태 |
|---|---|---|
| 문서 고르기 단계 추가 (`doc_select.py`) | 순이익 없음 | 되돌림. `knowledge/questions/doc_questions.json`(문서 242개 × 질문 1~4개)만 남겨 학습 데이터로 씀 |
| 4B 전용 고르기 규칙 ("답이 되는 문장만, 없으면 빈 배열") | 엉뚱 22→16, 대신 74문항 정답 109→93 | 되돌림 |

## 3. 측정 결과 요약

측정 세트는 두 가지다.
- **61개**: 커뮤니티 질문 `sources/community-questions-heldout-2026-12-06.json`. 맞음/부분/엉뚱/틀림/모름으로 판정한다.
- **74문항**: `tools/live_answer_eval.py` + `tools/score_live_answers.py` 자동 채점. 정답/부분/오답/답 없음이다.

| 모델 | 파일 / GPU | 61개 | 74문항 |
|---|---|---|---|
| 8B q4_K_M (기준) | 5.2 / 6.3GB | 10 / 21 / 12 / 1 / 17 | 111 / 5 / 10 / 3 |
| 8B q3_K_M (unsloth GGUF) | 4.1 / 5.3GB | 10 / 20 / 18 / 1 / 12 | 115 / 5 / 7 / 2 |
| 4B 원본 | 2.5 / 3.9GB | 12 / 18 / 22 / 1 / 8 | 109 / 4 / 12 / 4 |
| 4B 미세 조정 v3 | 2.5 / 3.9GB | 9 / 17 / 17 / 1 / 17 | 103 / 9 / 15 / 2 |
| **4B 미세 조정 v4** | 2.5 / 3.9GB | **10 / 18 / 15 / 1 / 17** | **109 / 6 / 11 / 2** |

- 4B의 약점은 답이 없을 때도 같은 주제의 다른 문장을 고르는 것이다("엉뚱").
- v4는 원본 4B와 정답 수가 같고, 엉뚱이 22개에서 15개로 줄었다.
- 8B와 비교하면 맞음과 모름 개수는 같다. 하지만 부분 3개가 엉뚱으로 바뀌었고, 74문항 정답이 2개 적다.
- 결과 파일:
  - 61개: `build/community-eval/community-heldout-2026-12-06-{8b,4b-norule,4b,Q3_K_M,ft4b,ft4bv4}.*` (`-판정.csv` 포함)
  - 74문항: `build/model-size/live-{8b,4b-norule,4b,8b-q3,ft4b,ft4bv4}.json`

## 4. 4B 미세 조정 (QLoRA)

**데이터**: `tools/finetuning/build_pick_dataset.py`. 질문을 실제 백엔드 파이프라인에 넣어 pick 프롬프트를 얻고, 교사 모델은 8B다.
- **v3** (`training/pick-v3`, `--labels target`, 기본값)
  - 정답: 8B가 고른 문장 중 질문 문서의 문장만.
  - 답 없음 예: 40%.
  - 결과: 문장을 너무 적게 골랐다(평균 답 길이 81자, 8B는 126자).
- **v4** (`training/pick-v4`, `--labels teacher --empty-ratio 0.2`)
  - 정답: 8B가 고른 문장 전부. 8B의 빈 답도 포함한다.
  - 학습 457개(답 있음 366, 답 없음 91), 개발 43개.
- 평가 질문(74문항, `sources/community-questions-*.json`)은 공백과 "?"를 정규화해 비교한 뒤 학습에서 뺐다. 겹치는 질문은 0개다.
- 개발셋은 문서 단위로 나눴다. 개발 문서 23개는 학습셋에 없다.

**학습**: `tools/finetuning/run_pick.py`. 원본은 `Qwen/Qwen3-4B-Instruct-2507`(리비전 `cdbee75f…`, Apache 2.0)이다.
- 설정: NF4 + LoRA r8/α16/dropout 0.05(q,k,v,o,gate,up,down), lr 1e-4, 누적 8, 3에폭, 개발 손실이 가장 낮은 에폭을 선택.
- v4 개발 손실: 0.971 → 0.105(1에폭, 선택) → 0.107 → 0.114. 2에폭부터는 학습 손실만 내려가 외우기가 시작된 것으로 봤다.
- 병합: 처음에는 `device_map="cpu"` 때문에 meta 텐서 오류가 났다. `low_cpu_mem_usage=False`로 고쳤고, 병합만 다시 할 때는 `--merge-only`를 쓴다.

**변환** (자세한 내용은 `tools/finetuning/README.md`)
1. `convert_hf_to_gguf.py`(llama.cpp v1.1.1 소스, `D:\AI\llama.cpp-src`)로 `--outtype f16` 변환한다.
   - `sentencepiece`가 없으면 import에서 멈춘다. `FileNotFoundError`를 내는 대체 모듈을 `PYTHONPATH`에 두면 GPT-2 토크나이저 경로로 넘어간다.
2. Ollama 0.40은 GGUF를 받으면서 q4_K_M으로 양자화하지 못한다. 그래서 `llama-quantize`를 VS 18 MSVC + CMake로 CPU 빌드했다(`D:\AI\llama.cpp-build`, `/D_ALLOW_KEYWORD_MACROS` 필요). 그다음 `Q4_K_M`으로 양자화한다.
3. `FROM <gguf>`에 원본 4B의 TEMPLATE·PARAMETER를 붙여 `ollama create`한다.

**작업 공간**: `D:\AI\MineAssistTraining\qwen3-4b\`
- `runs/pick-v3-4b`, `runs/pick-v4-4b` (어댑터, merged)
- `gguf/pick-v4-4b-q4_K_M.gguf`: 배포용이다. SHA-256 `5e70d895…3ec5`, 2,497,278,912바이트. **지우면 안 된다.**

## 5. 토큰 한도 (`backend/mineassist_backend/llm.py`)

216문항 실측 결과다.
- 입력 최대: 2,042토큰(설명), 1,724(pick), 353(검색어).
- 출력 최대: 224토큰.

| 바꾼 것 | 이유 |
|---|---|
| `"truncate": False` 추가 | Ollama는 기본 설정에서 문맥보다 긴 입력을 조용히 잘라낸다(1,024 문맥에 18,017토큰을 넣으면 514토큰만 읽음). 이제는 400 오류가 나고 규칙 답변으로 돌아간다 |
| `num_predict` 512/1024 → 1024 공통 | 출력 한도는 메모리를 쓰지 않는다 |
| `self.last_usage` 기록 | 마지막 호출의 입력·출력 토큰 수. 측정용 |

- `num_ctx 8192`는 유지했다. 16k에서 4B는 5.0GB, 32k에서 7.6GB가 되어, 크기를 줄이라는 목표와 반대다.
- 테스트는 `backend/tests/test_llm.py`(truncate와 num_predict 확인)에 있다.

이 밖에 `llm.py`에서 think 감지를 넓혔다. 이름에 `qwen3-8b`가 들어간 모델(`hf.co/unsloth/Qwen3-8B-GGUF:Q3_K_M`)도 생각 모드를 끈다.

## 6. 배포: PC 사양에 따라 고르기 (사용자 결정)

기본 모델 하나를 고르지 않고 사양에 따라 고르게 했다.
- 설치기 권장 규칙은 그대로다. 그래픽 메모리가 7.5GiB 이상이면 8B, 그보다 작거나 확인할 수 없으면 RAM 기준으로 고른다.
- 가벼운 선택지는 **MineAssist 4B**(`mineassist-qwen3-4b:pick-v4-q4_K_M`)다.
- 원본 `qwen3:4b-instruct-2507-q4_K_M`은 기존 저장 설정과의 호환을 위해 허용 목록에만 남겼다.
- 이 모델은 Ollama 저장소에 없다(사용자가 "공유 ZIP에 넣기"를 선택). 공유 ZIP에 `AI 모델/`을 만들어 GGUF(STORED)와 `LICENSE.txt`를 넣는다. 공유 ZIP은 약 2.56GB가 된다.
- 설치 exe 리소스에는 넣을 수 없다(.NET 2GB 한도). 그래서 설치기는 자기 위치 기준 `..\AI 모델\`에서 파일을 찾는다.

**바뀐 파일**
- `distribution/ai-setup.json`: `tunedModel {name, file, sha256, bytes}`
- `distribution/ai-setup.py`
  - `MODELS`, `TUNED_4B`, `--model-file` 추가.
  - `find_tuned_model`: 인자로 받은 경로, 없으면 `<game>/mineassist/models/`에서 찾고 크기와 SHA-256을 검사한다.
  - `create_tuned_model`: 임시 Modelfile `FROM "<경로>"` + 템플릿으로 `ollama create`를 실행한다.
- `distribution/qwen3-4b-pick.Modelfile` (신규, 백엔드 묶음에 포함): 원본 4B의 TEMPLATE, PARAMETER, LICENSE
- `distribution/qwen3-4b-pick-LICENSE.txt` (신규): Apache 2.0 원문과 변경 사항 안내
- `tools/build_backend_bundle.py`: 위 Modelfile을 묶음에 넣는다.
- `tools/build_windows_installer.py`
  - `verified_tuned_model`: 경로는 `MINEASSIST_TUNED_MODEL`로 바꿀 수 있다. 기본값은 위 작업 공간의 GGUF다.
  - 공유 ZIP에 `AI 모델/`을 추가한다.
  - removal.json에 `mineassist/models/<gguf>`를 추가한다.
- `distribution/windows/Installer.cs`: `SystemSpecs.Model4B`(미세 조정 4B), `Model4BFile`, `Model4BBase`, `Models`, `BundledModelFile`, `ModelArguments`, 선택 창 문구
- `distribution/windows/AISetupLauncher.cs`: `Command(game, installAI, model, modelFile = null)`, 문구
- `distribution/windows/Uninstaller.cs`: `Models` 3개. 4B 체크박스는 미세 조정 4B와 원본 4B를 함께 지운다.
- 테스트: `InstallerTest.cs`, `AISetupLauncherTest.cs`, `UninstallerTest.cs`, `backend/tests/test_ai_setup.py`(신규 3개: 등록, 바뀐 파일 거부와 경로 대체, 설치기 이름 일치)
- 문서: `distribution/사용 가이드.txt`, `PROJECT_CONTEXT.md`, `docs/knowledge/MODEL_SIZE_2026-12-06.md`, `docs/presentation/LLM_AND_TUNING.md`, `tools/finetuning/README.md`
- 학습 도구: `tools/finetuning/{build_pick_dataset.py, run_pick.py}`(신규), `download_model.py`(`--model`)

**확인한 것**
- 백엔드 테스트 365개 통과.
- `gradlew windowsInstaller` 성공. C# 설치기, 복구 도우미, 삭제기 테스트도 실제 payload로 통과했다.
- 결과물: `build/distributions/MineAssist-0.28.3-Windows-x64-공유용.zip`
- 이 PC의 실제 Ollama에서 공백과 한글이 들어간 경로의 GGUF로 `create`가 됐고, 백엔드가 그 모델로 답변을 만들었다.

**확인하지 않은 것**
- 깨끗한 다른 PC에서 공유 ZIP을 풀어 처음부터 설치하는 과정.
- Windows 기본 압축 풀기로 2.56GB ZIP이 풀리는지.

## 7. 정리한 것

- Ollama에서 측정용 모델 `mineassist-pick:ft4b-q4_K_M`, `mineassist-pick:ft4bv4-q4_K_M`을 지웠다.
- 남은 모델: 배포용 4B, `qwen3:8b-q4_K_M`, `qwen3:4b-instruct-2507-q4_K_M`, `hf.co/unsloth/Qwen3-8B-GGUF:Q3_K_M`(측정용이라 지워도 됨)
- 11-30보다 오래된 공유 ZIP 4개와 `MineAssist-보관\공유배포-교체전-20261130-004229`는 **휴지통**으로 옮겼다.

## 8. 남은 일과 생각해 볼 것

1. 다른 PC에서 실제로 설치해 보기: 간편 설치 4B, 수동 설치 도우미, `AI 연결 설정.cmd`, 삭제기.
2. 새 공유 ZIP을 배포할지 정하고, `모드\1.21\1.21.10`의 11-30 ZIP 두 개를 바꿀지 정하기.
3. 목표 해석(intent-or, "두 레버 중 하나만 켜도")을 4B가 틀린다. 의도 해석 호출은 학습하지 않았다.
4. 4B의 엉뚱 답(15개 대 8B 12개)을 더 줄이려면 다음을 해 볼 수 있다.
   - 데이터를 늘린다(문서 질문 추가).
   - 8B가 빈 답을 낸 사례를 더 모은다.
5. 문맥을 늘려 쓸모가 있으려면 검색 문서 수(`limit=4`)나 후보 문장 수(`MAX_CANDIDATES=40`)를 함께 늘리고 품질을 측정해야 한다.
