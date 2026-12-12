"""Archive completed pilot evidence and write a bounded, reproducible report."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import shutil

from validate_dataset import score, validate

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", type=Path, default=Path("D:/AI/MineAssistTraining"))
    parser.add_argument("--run-name", default="pilot-v1-2026-11-24")
    args = parser.parse_args()
    run = args.workspace / "runs" / args.run_name
    dataset = ROOT / "training/pilot-v1"
    manifest = validate(dataset)
    config = json.loads((run / "config.json").read_text(encoding="utf-8"))
    summary = json.loads((run / "training-summary.json").read_text(encoding="utf-8"))
    results = json.loads((run / "evaluation.json").read_text(encoding="utf-8"))
    assert summary["trainingCompleted"] and summary["optimizerSteps"] == 36 and summary["adapterDeltaL2"] > 0
    assert manifest["splits"] == config["data"]
    test = {row["id"]: row for row in map(json.loads, (dataset / "test.jsonl").read_text(encoding="utf-8").splitlines()) if "-7-" in row["id"]}
    assert len(test) == 16
    by_condition = {condition: [row for row in results if row["condition"] == condition] for condition in ("base_nf4", "qlora_nf4")}
    for rows in by_condition.values():
        assert len(rows) == len(test) and {row["id"] for row in rows} == set(test)
        for row in rows:
            assert score(row["output"], test[row["id"]]) == row["checks"]
    metrics = {condition: {key: sum(bool(row["checks"].get(key)) for row in rows) for key in ("json", "quotes", "scenario", "all")}
               for condition, rows in by_condition.items()}
    adapter = run / "adapter/adapter_model.safetensors"
    config_adapter = json.loads((run / "adapter/adapter_config.json").read_text(encoding="utf-8"))
    assert config_adapter["base_model_name_or_path"] == config["base"]["model"]
    assert config_adapter["revision"] == config["base"]["revision"]
    evidence = ROOT / "docs/knowledge/evidence/qlora-pilot-2026-11-24"
    evidence.mkdir(parents=True, exist_ok=True)
    for name in ("config.json", "training-summary.json", "history.json", "evaluation.json", "metrics.json"):
        shutil.copy2(run / name, evidence / name)
    shutil.copy2(ROOT / "build/qlora-environment.txt", evidence / "environment.txt")
    files = {path.name: {"bytes": path.stat().st_size, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()} for path in (adapter, run / "adapter/adapter_config.json")}
    (evidence / "adapter-manifest.json").write_text(json.dumps(files, indent=2), encoding="utf-8")
    (evidence / "code-manifest.json").write_text(json.dumps({path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in Path(__file__).resolve().parent.glob("*.py")}, indent=2), encoding="utf-8")
    text = f"""# Qwen3 8B QLoRA 학습 실험 — 2026-11-24

## 결과의 범위

실제 QLoRA 학습을 수행하고 어댑터 파일을 저장했다. 원본 모델의 파라미터는 고정하고 LoRA 파라미터 {summary['trainableParameters']:,}개를 {summary['optimizerSteps']}번 업데이트했다. 초기 어댑터와 선택된 어댑터의 가중치 차이 L2는 {summary['adapterDeltaL2']:.6f}다. 프롬프트만 바꾼 실험이 아니다.

**이 실험 결과만으로 기존 모드의 모델을 교체하지 않는다.** 비교는 합성 시나리오와 짧은 전용 프롬프트를 사용하는 Transformers NF4 실행이다. 현재 모드의 Ollama Q4_K_M 배포 모델이나 긴 실제 게임 프롬프트와 같은 조건이 아니다. 기존 모드·설치기·Ollama 설정은 이번 실험에서 변경하지 않았다.

## 학습 설정

| 항목 | 실제 값 |
| --- | --- |
| 기반 모델 | `{config['base']['model']}` |
| 고정 리비전 | `{config['base']['revision']}` |
| 장치 | {summary['gpu']} / RAM 약 32GB |
| 원본 로딩 | NF4 4비트, double quantization, BF16 연산 |
| 학습 방식 | SFT + LoRA, 원본 동결, assistant 답변과 EOS에만 손실 적용 |
| LoRA | rank 8, alpha 16, dropout 0.05 |
| 대상 계층 | q/k/v/o_proj, gate/up/down_proj |
| 학습 자료 | 96개, AI가 작성한 합성 자료. 사람 검토 데이터가 아님 |
| 개발 자료 | 16개, 체크포인트 선택에만 사용 |
| 평가 | 고정 16개를 기존/학습 모델에서 각각 실행. 다른 표현의 16개는 예비로 보관 |
| 배치 | 1, gradient accumulation 8, 유효 배치 8 |
| 길이 | 최대 1,024 토큰, 정답 잘림 없이 초과 시 중단 |
| 반복 | 3 epochs, 36 optimizer updates |
| 최적화 | AdamW, 기본 학습률 1e-4, 3-update warmup + cosine decay, weight decay 0.01, max grad norm 1.0 |
| 선택 체크포인트 | {summary['bestEpoch']} epoch, 개발 손실 {summary['bestDevLoss']:.6f} |
| 메모리 절감 | gradient checkpointing, 동결된 embedding/head BF16, 답변 위치의 logits만 계산 |
| 실제 학습 시간 | {summary['trainingSeconds'] / 60:.1f}분 — 다운로드·최종 생성 평가 제외 |
| PyTorch/CUDA | {summary['torch']} / {summary['cuda']} |
| PyTorch 최대 할당 메모리 | {summary['peakAllocatedMiB']:.0f}MiB — 시스템 전체 GPU 메모리와 다름 |
| 어댑터 크기 | {adapter.stat().st_size / 2**20:.2f}MiB |

## 같은 조건에서 비교

두 조건 모두 같은 원본 모델·NF4 양자화·동일한 입력·동일한 자료·greedy 생성·384 새 토큰 제한을 사용했다. 같은 모델 객체에서 어댑터를 비활성/활성으로 바꾸었다. 입력 JSON의 train/dev/test 완전 중복은 검사했다. 같은 지식 문장과 정답 템플릿은 분할 사이에 공유된다. **같은 8개 시나리오의 다른 표현과 일부 수치에 대한 검사이며, 새 주제나 Minecraft 전체 지식 평가가 아니다.**

| 제한된 자동 검사 통과 수 / 16 | 기존 NF4 | QLoRA NF4 |
| --- | ---: | ---: |
| JSON 필수 필드 형식 | {metrics['base_nf4']['json']} | {metrics['qlora_nf4']['json']} |
| 출처 ID와 10~80자 인용 일치 | {metrics['base_nf4']['quotes']} | {metrics['qlora_nf4']['quotes']} |
| 시나리오별 필수·금지 표현 | {metrics['base_nf4']['scenario']} | {metrics['qlora_nf4']['scenario']} |
| 위 세 검사 모두 통과 | {metrics['base_nf4']['all']} | {metrics['qlora_nf4']['all']} |

위 수치는 **사람이 채점한 정답률이 아니다.** JSON 문법, 인용과 제한된 정규식 조건을 검사한 결과다. 형식이 맞아도 조언의 의미가 틀리거나 근거를 잘못 연결할 수 있다. 기본 모델은 자유 생성으로 JSON을 만들며 Ollama의 JSON 문법 강제 기능을 사용하지 않았다. 따라서 형식 개선이 배포 환경의 정확도 개선으로 바로 이어진다고 주장하지 않는다.

## 원문 검토와 적용 판단

Codex가 원문을 추가로 검토했다. 데이터 작성자와 같은 AI의 검토이며 사람 채점이나 독립 평가가 아니다. 학습 모델은 인용 형식과 일부 재료 수량·차원별 침대 조건을 더 명시했지만, 네더의 물 원천 조건을 반대로 설명하고, 철 곡괭이로 다이아몬드 드롭을 얻지 못한다고 잘못 답했다. 준비물이 있는 동굴 사례에서는 같은 문장을 세 번 반복하고 관측 한계를 누락했다.

특히 철 곡괭이의 잘못된 답변은 제한적인 자동 검사까지 모두 통과했다. 반대로 NOT의 올바른 설명은 ‘부합’처럼 검사에 없는 표현을 사용해 실패했다. 따라서 위 통과 수치를 실제 정답 수로 해석하면 안 된다. 세부 사례는 [AI 원문 검토](../knowledge/evidence/qlora-pilot-2026-11-24/AI_REVIEW.md)와 원문 결과에 남겼다.

**판단: 이번 소규모 SFT는 형식 준수 개선을 보여 주지만 내용 정확성 개선을 충분히 입증하지 못했다. 기존 모드의 기본 모델은 유지하고 이 어댑터는 실험 결과로만 보관한다.** 다음 실험에는 사람이 검토한 실제 플레이 사례, 더 다양한 반례, 의미 중심의 개발 검증을 준비해야 한다. 이번 결과를 보고 같은 평가 문항으로 재학습·재평가한 점수를 ‘처음 보는 질문 성능’으로 보고하지 않는다.

## 학습 자료와 근거

체력 회복, 나무의 제작 단계, 동굴 위험의 관측 한계, 다이아몬드 채굴 도구, 차원별 침대·물, NOT 관측 비교, 현재 키 설정 읽기를 다룬다. 위키 전체를 가중치에 학습한 것이 아니다. 원본 출처의 스냅샷·해시와 AI가 작성한 요약을 구분했다. 실제 사용자 플레이 기록이나 사람 검토 정답으로 표시하지 않는다. 이전 회차의 보류 질문 은행을 학습 자료로 사용하지 않았다.

- 자료: `training/pilot-v1`의 JSONL과 manifest
- 출처 스냅샷: `training/pilot-v1/source-snapshot.json`
- 실행 방법: `tools/finetuning/README.md`
- 원문 결과·설정·환경·가중치 해시: `docs/knowledge/evidence/qlora-pilot-2026-11-24`
- 학습 어댑터: 학습 작업 공간의 `runs/{args.run_name}/adapter`

## 발표에서 구분할 설명

기존 서비스는 게임 상태 수집·규칙 점검·RAG·프롬프트 설계로 구성했다. 추가 실험에서는 Qwen3 8B를 4비트로 불러오고, 상태와 근거를 연결하는 합성 사례로 LoRA SFT를 실제 수행했다. 이후 고정된 평가 입력에서 어댑터 유무를 비교했다. 다만 자료와 평가 범위가 작아 일반화 성능을 주장하지 않으며, 실제 모드 적용에는 사람 검토와 Ollama 변환 후 재평가가 필요하다.

공식 참고: [Qwen3 8B](https://huggingface.co/Qwen/Qwen3-8B), [PEFT 양자화·QLoRA](https://huggingface.co/docs/peft/developer_guides/quantization), [Windows bitsandbytes](https://huggingface.co/docs/bitsandbytes/installation).
"""
    report = ROOT / "docs/presentation/FINE_TUNING_PILOT_2026-11-24.md"
    report.write_text(text, encoding="utf-8")
    examples = ["# 고정 평가 입력의 기존/학습 모델 원문\n", "자동 후처리로 수정하지 않은 결과다. 사람이 검토한 정답이라고 표시하지 않는다.\n"]
    for identifier in sorted(test):
        row = test[identifier]
        context = json.loads(row["messages"][1]["content"])
        examples += [f"## {identifier}\n", f"질문: {context['question']}\n", f"관측: {context['observation']}\n"]
        for condition in ("base_nf4", "qlora_nf4"):
            result = next(record for record in by_condition[condition] if record["id"] == identifier)
            examples += [f"### {condition}\n", "```json\n" + result["output"] + "\n```\n"]
    (evidence / "comparison.md").write_text("\n".join(examples), encoding="utf-8")
    for path in [report, evidence / "comparison.md", *dataset.glob("*.jsonl")]:
        assert "\ufffd" not in path.read_text(encoding="utf-8")
    print(report)
    print(json.dumps(metrics, ensure_ascii=False))


if __name__ == "__main__":
    main()
