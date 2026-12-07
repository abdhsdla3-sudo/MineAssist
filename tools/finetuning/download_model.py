"""Pin and download public safetensors/tokenizer files; no remote Python code."""
import argparse
import json
from pathlib import Path
from huggingface_hub import HfApi, snapshot_download

parser = argparse.ArgumentParser()
parser.add_argument("--workspace", type=Path, default=Path("D:/AI/MineAssistTraining"))
parser.add_argument("--model", default="Qwen/Qwen3-8B")
parser.add_argument("--revision", default="b968826d9c46dd6066d109eabc6255188de91218")
args = parser.parse_args()
ROOT = args.workspace
ROOT.mkdir(parents=True, exist_ok=True)
info = HfApi(token=False).model_info(args.model, revision=args.revision, files_metadata=True)
record = {"model": info.id, "revision": info.sha, "license": "apache-2.0",
          "weightBytes": sum(file.size or 0 for file in info.siblings if file.rfilename.endswith(".safetensors"))}
(ROOT / "base-model.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
print(json.dumps(record), flush=True)
path = snapshot_download(info.id, revision=info.sha, token=False, cache_dir=str(ROOT / "hf-cache"),
                         allow_patterns=["*.safetensors", "*.json", "merges.txt", "vocab.json", "LICENSE", "README.md"], max_workers=3)
(ROOT / "model-path.txt").write_text(path, encoding="utf-8")
print("Public base model download complete", flush=True)
