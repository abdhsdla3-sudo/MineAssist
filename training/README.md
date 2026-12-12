# MineAssist 고정 학습 데이터

아래 파일은 GitHub에서 확보한 원래 학습 데이터다. 2026-12-12 제출 정리에서는 예제·정답·분할을 다시 생성하거나 수정하지 않았다.

| 자료 | 용도 | 학습 | 개발 검증 | 평가·예비 평가 |
| --- | --- | ---: | ---: | ---: |
| [pilot-v1](pilot-v1) | 초기 Qwen3 8B QLoRA 실험 | 96 | 16 | 32 |
| [pick-v3](pick-v3) | 4B 문장 선택, 첫 비교 버전 | 495 | 45 | 별도 평가 질문 사용 |
| [pick-v4](pick-v4) | 배포 4B 문장 선택, 교사 모델 정답 | 457 | 43 | 별도 평가 질문 사용 |

`pilot-v1/test.jsonl`의 32개 중 16개는 평가했고 16개는 예비로 남겼다. [평가 사용 기록](pilot-v1/evaluation-status.json)에 ID가 있다.
초기 실험의 [학습 설정·학습 기록·원본 평가 답변](../docs/knowledge/evidence/qlora-pilot-2026-11-24)도 보관되어 있다.

## 자료 성격

- `pilot-v1`는 출처를 연결한 AI 작성 합성 사례다. 실제 플레이 로그나 사람이 검토한 정답 데이터가 아니다.
- `pick-v4`의 정답은 8B 교사 모델이 고른 후보 문장 ID다. 사람이 문항별로 검토한 정답이 아니며 교사 모델의 오류를 포함할 수 있다.
- 이 폴더는 MineAssist 미세 조정용 데이터다. Qwen 기반 모델의 전체 사전학습 데이터나 모델 가중치는 포함하지 않는다.
- 최신 4B 평가 원본 중 현재 확보하지 못한 파일은 [제출 자료 안내](../SUBMISSION.md)에 구분했다.

## 다운로드 없이 검사

저장소 루트에서 Python 3.11 이상으로 실행한다. GPU·Ollama·학습 패키지는 필요하지 않다.

```bat
py -3 -X utf8 tools\finetuning\validate_dataset.py
py -3 -X utf8 tools\finetuning\validate_dataset.py --dataset training\pick-v3
py -3 -X utf8 tools\finetuning\validate_dataset.py --dataset training\pick-v4
```

고정 파일의 해시와 행 수, 초기 자료의 출처·인용, pick 자료의 선택 ID와 학습/검증 문서 분리를 검사한다. 의미적 정확성을 보증하는 검사는 아니다. `pick-v4` 학습셋 안에는 동일 사용자 프롬프트가 반복된 추가 행 5개가 있으며, 학습/검증 간 프롬프트 중복은 없다. 원래 데이터를 보존해 중복 행을 제거하지 않았다.

Windows에서도 고정 해시가 유지되도록 `.gitattributes`에서 학습 JSON·JSONL을 LF로 지정했다.
학습을 재현할 때는 기존 JSONL을 그대로 사용한다. 새 실험용 데이터를 생성할 때만 생성기에 새로운 출력 폴더를 지정한다.

- [개발 환경·4B 재현 명령](../docs/DEVELOPMENT_ENVIRONMENT.md)
- [초기 8B 학습 절차](../tools/finetuning/README.md)
- [초기 실험 해석과 한계](../docs/presentation/FINE_TUNING_PILOT_2026-11-24.md)
