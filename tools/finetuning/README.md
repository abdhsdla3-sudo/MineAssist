# MineAssist QLoRA 실험 도구

게임 Backend와 분리된 학습 전용 도구다. 실행해도 Ollama의 모델, 모드 설정, 공유 설치기는 바꾸지 않는다. 런타임 의존성에 학습 라이브러리를 추가하지 않는다.

## 방식

- 공식 `Qwen/Qwen3-8B`의 고정된 리비전, safetensors 파일을 사용한다. 원격 Python 코드는 실행하지 않는다.
- NF4 4비트 + double quantization으로 원본을 불러오고 원본 파라미터를 동결한다.
- attention과 MLP의 7종 선형 계층에 rank 8 / alpha 16 / dropout 0.05 LoRA를 붙인다.
- BF16 연산, gradient checkpointing, 배치 1, gradient accumulation 8, AdamW, 학습률 1e-4, 3 epochs를 사용한다.
- 학습 손실은 assistant의 답변과 EOS 토큰에만 적용한다. 질문과 시스템 프롬프트를 정답으로 학습하지 않는다.
- 최대 길이 1,024 토큰을 넘으면 실패한다. 정답이 잘리는 것을 숨기지 않는다.
- 검증 손실이 가장 낮은 epoch의 어댑터를 저장한다. 평가 답변을 보고 설정을 바꾸지 않는다.
- 모델/가중치는 저장소나 공유 ZIP에 포함하지 않는다. 기본 작업 공간은 `D:\AI\MineAssistTraining`이다.

## 자료의 성격

`training/pilot-v1`에는 AI가 작성한 합성 사례와 출처가 있다. 사람이 채점한 실사용 데이터가 아니다. 검사 도구는 출처 문서 해시, JSON 형식, 원문 인용, 데이터 분리와 일부 필수·금지 표현을 확인한다. 의미적 정확성 전체를 자동 보증하는 도구가 아니다.

학습 96개 / 개발 검증 16개 / 평가·예비 평가 32개이며 같은 8개 시나리오의 표현과 일부 수치를 나눈 자료다. 처음 보는 주제에 대한 일반화나 Minecraft 전체 정확도를 측정하지 않는다. 실제 비교에는 평가 문항 중 표현 번호 7의 16개(분야별 두 상태)를 고정하여 사용하고, 표현 번호 8의 16개는 예비로 남긴다.

기존 `sources/eval-question-bank.json`과 과거 회차의 보류 문항은 학습 자료로 가져오지 않는다. 평가 자료를 학습 자료와 합치지 않는다. 동결 후 자료를 수정해야 한다면 기존 실험을 유지하고 새 데이터 버전으로 실험한다.

## 재현 명령: Windows CMD

프로젝트 루트에서 실행한다. 아래는 이번 PC에 이미 설치된 CUDA 지원 PyTorch 2.6.0+cu118을 공유하는 격리 환경을 사용한다. 다른 PC에서는 해당 GPU와 호환되는 PyTorch를 먼저 별도 환경에 준비해야 한다.

```bat
py -3 -m venv --system-site-packages D:\AI\MineAssistTraining\venv
D:\AI\MineAssistTraining\venv\Scripts\python.exe -m pip install -r tools\finetuning\requirements.txt
py -3 -X utf8 tools\finetuning\validate_dataset.py
D:\AI\MineAssistTraining\venv\Scripts\python.exe -X utf8 tools\finetuning\download_model.py
D:\AI\MineAssistTraining\venv\Scripts\python.exe -X utf8 tools\finetuning\run_pilot.py --run-name pilot-new-run
```

기존 `pilot-v1`를 재현할 때는 `build_dataset.py`를 다시 실행하지 않고 고정된 JSONL과 해시를 사용한다. 새 자료를 만들 때만 생성기를 사용한다. 어댑터 출력 폴더가 이미 있으면 덮어쓰지 않고 실패한다. 사용한 환경의 `pip freeze --local` 결과도 함께 보관한다.

## 결과 해석

`training-summary.json`은 실제 업데이트 수·가중치 변화·검증 손실·GPU 메모리를 기록한다. `evaluation.json`에는 기존 모델과 학습 모델의 원문 답변이 있다. `metrics.json`의 검사는 JSON, 인용, 시나리오별 제한된 표현 검사다. 이 비율을 ‘전체 정답률’이라고 부르지 않는다.

비교 대상은 **같은 NF4 기반 모델 + 같은 프롬프트 + 같은 자료 + 같은 greedy 생성**에서 어댑터 유무만 바꾼 것이다. 기존 Ollama의 Q4_K_M 실행 결과와 동일한 조건이라고 주장하지 않는다. 간단한 형식 검사 점수가 오르더라도 조언이 부적절하거나 제작법·관측 해석이 틀릴 수 있어 원문을 별도로 확인해야 한다.

## 공식 참고

- Qwen 모델: https://huggingface.co/Qwen/Qwen3-8B
- PEFT 양자화·QLoRA: https://huggingface.co/docs/peft/developer_guides/quantization
- Windows bitsandbytes: https://huggingface.co/docs/bitsandbytes/installation
