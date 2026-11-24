"""Native Windows QLoRA pilot; never changes Ollama or the shipped mod configuration."""
from __future__ import annotations
import argparse
from contextlib import nullcontext
import hashlib
import json
import math
from pathlib import Path
import random
import sys
import time

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig, set_seed
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
from peft.utils import get_peft_model_state_dict, set_peft_model_state_dict

sys.path.insert(0, str(Path(__file__).resolve().parent))
from validate_dataset import score, validate

ROOT = Path(__file__).resolve().parents[2]


def emit(record):
    print(json.dumps(record, ensure_ascii=False), flush=True)


def encode(tokenizer, row, limit):
    prefix = tokenizer.apply_chat_template(row["messages"][:2], tokenize=True, add_generation_prompt=True, enable_thinking=False)
    target = tokenizer.encode(row["messages"][2]["content"] + tokenizer.eos_token, add_special_tokens=False)
    if len(prefix) + len(target) > limit:
        raise ValueError(f"{row['id']}: {len(prefix) + len(target)} tokens exceeds frozen limit {limit}; no silent truncation")
    return {"ids": prefix + target, "target": target, "prefix": prefix, "id": row["id"]}


def loss_for(model, sample):
    ids = torch.tensor([sample["ids"]], device="cuda")
    target = torch.tensor(sample["target"], device="cuda")
    # Predict only assistant tokens, including EOS, with the last prompt token
    # aligned to the first target token. Avoid a full sequence x vocabulary tensor.
    outputs = model(input_ids=ids, attention_mask=torch.ones_like(ids), use_cache=False,
                    logits_to_keep=len(sample["target"]) + 1)
    logits = outputs.logits[:, :-1, :].reshape(-1, outputs.logits.shape[-1])
    assert logits.shape[0] == target.shape[0]
    return torch.nn.functional.cross_entropy(logits.float(), target)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", type=Path, default=Path("D:/AI/MineAssistTraining"))
    parser.add_argument("--run-name", default="pilot-v1-2026-11-24")
    args = parser.parse_args()
    dataset = ROOT / "training/pilot-v1"
    manifest = validate(dataset)
    run = args.workspace / "runs" / args.run_name
    run.mkdir(parents=True, exist_ok=False)
    config = {"epochs": 3, "learningRate": 0.0001, "r": 8, "alpha": 16, "dropout": 0.05,
              "maxLength": 1024, "gradientAccumulation": 8, "seed": 1124,
              "targetModules": ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
              "quantization": "NF4 double quantization", "computeDtype": "bfloat16", "optimizer": "torch AdamW",
              "evaluation": "greedy, max_new_tokens=384; held-out wording index 7, both states in 8 families (16 cases). Wording index 8 reserved.",
              "checkpointSelection": "lowest dev assistant-token loss; test not inspected until training ends",
              "data": manifest["splits"], "base": json.loads((args.workspace / "base-model.json").read_text(encoding="utf-8"))}
    (run / "config.json").write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    emit({"phase": "frozen", "config": config})
    set_seed(config["seed"])
    torch.set_num_threads(4)
    if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported():
        raise RuntimeError("Pilot requires a CUDA GPU with bfloat16 support")
    base = (args.workspace / "model-path.txt").read_text(encoding="utf-8").strip()
    tokenizer = AutoTokenizer.from_pretrained(base, trust_remote_code=False, local_files_only=True)
    rows = {split: [json.loads(line) for line in (dataset / f"{split}.jsonl").read_text(encoding="utf-8").splitlines()] for split in ("train", "dev", "test")}
    encoded = {split: [encode(tokenizer, row, config["maxLength"]) for row in group] for split, group in rows.items()}
    emit({"phase": "tokenized", "lengths": {split: {"min": min(len(s["ids"]) for s in group), "max": max(len(s["ids"]) for s in group)} for split, group in encoded.items()}})
    quant = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.bfloat16)
    started = time.perf_counter()
    model = AutoModelForCausalLM.from_pretrained(base, quantization_config=quant, device_map={"": 0},
        torch_dtype=torch.bfloat16, attn_implementation="sdpa", trust_remote_code=False, local_files_only=True)
    model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True,
                                            gradient_checkpointing_kwargs={"use_reentrant": False})
    # PEFT casts frozen embeddings/head to fp32 by default. Keep those frozen
    # matrices in bf16 to fit 12GB; normalization layers stay fp32.
    model.get_input_embeddings().to(dtype=torch.bfloat16)
    model.get_output_embeddings().to(dtype=torch.bfloat16)
    model = get_peft_model(model, LoraConfig(r=config["r"], lora_alpha=config["alpha"], lora_dropout=config["dropout"],
            target_modules=config["targetModules"], bias="none", task_type="CAUSAL_LM"))
    model.peft_config["default"].base_model_name_or_path = config["base"]["model"]
    model.peft_config["default"].revision = config["base"]["revision"]
    parameters = [(name, param) for name, param in model.named_parameters() if param.requires_grad]
    assert parameters and all("lora_" in name for name, _ in parameters)
    initial = {name: tensor.detach().float().cpu().clone() for name, tensor in get_peft_model_state_dict(model).items()}
    trainable = sum(param.numel() for _, param in parameters)
    optimizer = torch.optim.AdamW([param for _, param in parameters], lr=config["learningRate"], weight_decay=0.01)
    steps = config["epochs"] * math.ceil(len(encoded["train"]) / config["gradientAccumulation"])
    history = []
    best_loss = float("inf")
    best = None
    best_epoch = None
    step = 0
    torch.cuda.reset_peak_memory_stats()
    emit({"phase": "loaded", "trainableParameters": trainable, "allocatedMiB": torch.cuda.memory_allocated() / 2**20})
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
                lr = config["learningRate"] * min(1.0, step / 3) * (0.5 + 0.5 * math.cos(math.pi * step / steps))
                for group in optimizer.param_groups:
                    group["lr"] = lr
                torch.nn.utils.clip_grad_norm_([param for _, param in parameters], 1.0)
                optimizer.step()
                optimizer.zero_grad(set_to_none=True)
                event = {"phase": "train", "epoch": epoch + 1, "step": step, "totalSteps": steps,
                         "loss": accumulated / config["gradientAccumulation"], "lr": lr,
                         "elapsedSeconds": round(time.perf_counter() - started, 1)}
                history.append(event)
                emit(event)
                accumulated = 0.0
        model.eval()
        with torch.no_grad(), torch.autocast("cuda", dtype=torch.bfloat16):
            dev_loss = sum(loss_for(model, sample).item() for sample in encoded["dev"]) / len(encoded["dev"])
        emit({"phase": "dev", "epoch": epoch + 1, "loss": dev_loss})
        history.append({"phase": "dev", "epoch": epoch + 1, "loss": dev_loss})
        if dev_loss < best_loss:
            best_loss, best_epoch = dev_loss, epoch + 1
            best = {name: tensor.detach().cpu().clone() for name, tensor in get_peft_model_state_dict(model).items()}
            model.save_pretrained(run / "adapter", safe_serialization=True)
            tokenizer.save_pretrained(run / "adapter")
        (run / "history.json").write_text(json.dumps(history, indent=2), encoding="utf-8")
    set_peft_model_state_dict(model, best)
    final_state = get_peft_model_state_dict(model)
    delta = sum((final_state[name].detach().float().cpu() - value).square().sum().item() for name, value in initial.items()) ** 0.5
    assert delta > 0, "Adapter weights did not change"
    summary = {"trainingCompleted": True, "optimizerSteps": step, "bestEpoch": best_epoch, "bestDevLoss": best_loss,
               "trainableParameters": trainable, "adapterDeltaL2": delta,
               "torch": torch.__version__, "cuda": torch.version.cuda, "gpu": torch.cuda.get_device_name(),
               "peakAllocatedMiB": torch.cuda.max_memory_allocated() / 2**20,
               "trainingSeconds": round(time.perf_counter() - started, 1),
               "limitations": "Synthetic pilot; deterministic checks are not human correctness ratings. No Ollama deployment or general Minecraft accuracy claim."}
    (run / "training-summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    emit({"phase": "trained", **summary})
    model.eval()
    model.config.use_cache = True
    selected = [(row, sample) for row, sample in zip(rows["test"], encoded["test"]) if "-7-" in row["id"]]
    evaluation = []
    for condition in ("base_nf4", "qlora_nf4"):
        with model.disable_adapter() if condition == "base_nf4" else nullcontext():
            for row, sample in selected:
                begin = time.perf_counter()
                ids = torch.tensor([sample["prefix"]], device="cuda")
                with torch.no_grad(), torch.autocast("cuda", dtype=torch.bfloat16):
                    output = model.generate(input_ids=ids, attention_mask=torch.ones_like(ids), do_sample=False,
                        max_new_tokens=384, pad_token_id=tokenizer.eos_token_id, use_cache=True)
                raw = tokenizer.decode(output[0, ids.shape[1]:], skip_special_tokens=True).strip()
                result = {"id": row["id"], "family": row["family"], "condition": condition, "output": raw,
                          "seconds": round(time.perf_counter() - begin, 2), "checks": score(raw, row)}
                evaluation.append(result)
                (run / "evaluation.json").write_text(json.dumps(evaluation, ensure_ascii=False, indent=2), encoding="utf-8")
                # Do not print answers mid-experiment or use the frozen test to tune.
                emit({"phase": "evaluate", "condition": condition, "completed": sum(x["condition"] == condition for x in evaluation), "total": len(selected)})
    metrics = {condition: {key: sum(bool(row["checks"].get(key)) for row in evaluation if row["condition"] == condition)
                         for key in ("json", "quotes", "scenario", "all")} for condition in ("base_nf4", "qlora_nf4")}
    metrics["examplesPerCondition"] = len(selected)
    (run / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    emit({"phase": "complete", "metrics": metrics})


if __name__ == "__main__":
    main()
