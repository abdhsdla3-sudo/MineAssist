"""QLoRA for the sentence-pick task (training/pick-v4, built by build_pick_dataset.py).

Same method as run_pilot.py (NF4 base, LoRA on attention and MLP, loss only on the assistant answer,
best dev-loss epoch kept), with a longer length limit because the pick prompt lists up to 40 sentences.
After training it merges the adapter into the bf16 base and saves a full model for GGUF conversion.
Never changes Ollama or the mod configuration.

Usage (training venv):
  python -X utf8 tools/finetuning/run_pick.py --workspace D:/AI/MineAssistTraining/qwen3-4b --run-name pick-v4-4b
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import random
import sys
import time

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig, set_seed
from peft import LoraConfig, PeftModel, get_peft_model, prepare_model_for_kbit_training
from peft.utils import get_peft_model_state_dict, set_peft_model_state_dict

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_pilot import emit, encode, loss_for  # noqa: E402
from validate_dataset import validate_pick  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--run-name", required=True)
    parser.add_argument("--dataset", type=Path, default=ROOT / "training" / "pick-v4")
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--max-length", type=int, default=4096)
    parser.add_argument("--merge-only", action="store_true", help="only merge an existing run's adapter")
    args = parser.parse_args()
    args.workspace = args.workspace.resolve()
    args.dataset = args.dataset.resolve()
    run = args.workspace / "runs" / args.run_name
    if args.merge_only:
        merge((args.workspace / "model-path.txt").read_text(encoding="utf-8").strip(), run)
        return
    manifest = validate_pick(args.dataset)
    base_record = json.loads((args.workspace / "base-model.json").read_text(encoding="utf-8"))
    try:
        dataset_name = str(args.dataset.relative_to(ROOT))
    except ValueError:
        dataset_name = str(args.dataset)
    config = {"epochs": args.epochs, "learningRate": 0.0001, "r": 8, "alpha": 16, "dropout": 0.05,
              "maxLength": args.max_length, "gradientAccumulation": 8, "seed": 1206,
              "targetModules": ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
              "quantization": "NF4 double quantization", "computeDtype": "bfloat16", "optimizer": "torch AdamW",
              "checkpointSelection": "lowest dev assistant-token loss",
              "data": manifest["splits"], "dataset": dataset_name,
              "base": base_record}
    run.mkdir(parents=True, exist_ok=False)
    (run / "config.json").write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    emit({"phase": "frozen", "config": config})
    set_seed(config["seed"])
    if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported():
        raise RuntimeError("Requires a CUDA GPU with bfloat16 support")
    base = (args.workspace / "model-path.txt").read_text(encoding="utf-8").strip()
    tokenizer = AutoTokenizer.from_pretrained(base, trust_remote_code=False, local_files_only=True)
    rows = {split: [json.loads(line) for line in (args.dataset / f"{split}.jsonl").read_text(encoding="utf-8").splitlines()]
            for split in ("train", "dev")}
    encoded = {split: [encode(tokenizer, row, config["maxLength"]) for row in group] for split, group in rows.items()}
    emit({"phase": "tokenized", "lengths": {split: {"min": min(len(s["ids"]) for s in group), "max": max(len(s["ids"]) for s in group)}
                                            for split, group in encoded.items()}})
    quant = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.bfloat16)
    started = time.perf_counter()
    model = AutoModelForCausalLM.from_pretrained(base, quantization_config=quant, device_map={"": 0}, torch_dtype=torch.bfloat16,
                                                 attn_implementation="sdpa", trust_remote_code=False, local_files_only=True)
    model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True, gradient_checkpointing_kwargs={"use_reentrant": False})
    model.get_input_embeddings().to(dtype=torch.bfloat16)
    model.get_output_embeddings().to(dtype=torch.bfloat16)
    model = get_peft_model(model, LoraConfig(r=config["r"], lora_alpha=config["alpha"], lora_dropout=config["dropout"],
                                             target_modules=config["targetModules"], bias="none", task_type="CAUSAL_LM"))
    parameters = [(name, param) for name, param in model.named_parameters() if param.requires_grad]
    assert parameters and all("lora_" in name for name, _ in parameters)
    optimizer = torch.optim.AdamW([param for _, param in parameters], lr=config["learningRate"], weight_decay=0.01)
    steps = config["epochs"] * math.ceil(len(encoded["train"]) / config["gradientAccumulation"])
    history, best_loss, best, best_epoch, step = [], float("inf"), None, None, 0
    torch.cuda.reset_peak_memory_stats()

    def dev_loss():
        model.eval()
        with torch.no_grad(), torch.autocast("cuda", dtype=torch.bfloat16):
            return sum(loss_for(model, sample).item() for sample in encoded["dev"]) / len(encoded["dev"])

    initial_dev = dev_loss()
    emit({"phase": "dev", "epoch": 0, "loss": initial_dev})
    history.append({"phase": "dev", "epoch": 0, "loss": initial_dev})
    for epoch in range(config["epochs"]):
        model.train()
        order = list(encoded["train"])
        random.Random(config["seed"] + epoch).shuffle(order)
        optimizer.zero_grad(set_to_none=True)
        accumulated = 0.0
        for index, sample in enumerate(order):
            with torch.autocast("cuda", dtype=torch.bfloat16):
                loss = loss_for(model, sample)
            if not torch.isfinite(loss):
                raise RuntimeError("Non-finite training loss")
            (loss / config["gradientAccumulation"]).backward()
            accumulated += loss.item()
            if (index + 1) % config["gradientAccumulation"] == 0 or index + 1 == len(order):
                step += 1
                lr = config["learningRate"] * min(1.0, step / 5) * (0.5 + 0.5 * math.cos(math.pi * step / steps))
                for group in optimizer.param_groups:
                    group["lr"] = lr
                torch.nn.utils.clip_grad_norm_([param for _, param in parameters], 1.0)
                optimizer.step()
                optimizer.zero_grad(set_to_none=True)
                event = {"phase": "train", "epoch": epoch + 1, "step": step, "totalSteps": steps,
                         "loss": accumulated / config["gradientAccumulation"], "elapsedSeconds": round(time.perf_counter() - started, 1)}
                history.append(event)
                if step % 10 == 0:
                    emit(event)
                accumulated = 0.0
        loss_now = dev_loss()
        emit({"phase": "dev", "epoch": epoch + 1, "loss": loss_now})
        history.append({"phase": "dev", "epoch": epoch + 1, "loss": loss_now})
        if loss_now < best_loss:
            best_loss, best_epoch = loss_now, epoch + 1
            best = {name: tensor.detach().cpu().clone() for name, tensor in get_peft_model_state_dict(model).items()}
            model.save_pretrained(run / "adapter", safe_serialization=True)
        (run / "history.json").write_text(json.dumps(history, indent=2), encoding="utf-8")
    set_peft_model_state_dict(model, best)
    summary = {"optimizerSteps": step, "bestEpoch": best_epoch, "bestDevLoss": best_loss, "initialDevLoss": initial_dev,
               "torch": torch.__version__, "gpu": torch.cuda.get_device_name(), "peakAllocatedMiB": torch.cuda.max_memory_allocated() / 2**20,
               "trainingSeconds": round(time.perf_counter() - started, 1)}
    (run / "training-summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    emit({"phase": "trained", **summary})
    del model, optimizer
    torch.cuda.empty_cache()
    # Merge into the bf16 base (not NF4) on the CPU for GGUF conversion.
    merge(base, run)


def merge(base: str, run: Path) -> None:
    # No device_map: with device_map="cpu" accelerate left some weights on the meta device and saving failed.
    full = AutoModelForCausalLM.from_pretrained(base, torch_dtype=torch.bfloat16, low_cpu_mem_usage=False, trust_remote_code=False, local_files_only=True)
    merged = PeftModel.from_pretrained(full, run / "adapter").merge_and_unload()
    merged.save_pretrained(run / "merged", safe_serialization=True)
    AutoTokenizer.from_pretrained(base, trust_remote_code=False, local_files_only=True).save_pretrained(run / "merged")
    emit({"phase": "merged", "path": str(run / "merged")})


if __name__ == "__main__":
    main()
