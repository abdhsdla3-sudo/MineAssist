# MineAssist 학습 실험

`pilot-v1`는 Qwen3 8B의 상태 해석·근거 연결을 위한 QLoRA SFT 소규모 실험 자료다. 실제 사용자 플레이 기록이나 사람이 검토한 정답 데이터가 아니다.

- [실행 도구와 재현 방법](../tools/finetuning/README.md)
- [실험 결과와 한계](../docs/presentation/FINE_TUNING_PILOT_2026-11-24.md)
- [고정 자료·분리·해시](pilot-v1/manifest.json)

학습용 라이브러리와 모델 가중치는 게임 배포물에 들어가지 않는다. 어댑터는 별도 학습 작업 공간에 저장하며, 실험만으로 기존 Ollama 모델을 교체하지 않는다. JSON·인용·시나리오 자동 검사 수치를 사람 채점 정답률이나 전체 Minecraft 성능으로 표시하지 않는다.
