"""Checks structure, provenance hashes, copied evidence, and split isolation."""
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[2]


def score(raw, row):
    checks = {"json": False, "quotes": False, "scenario": False}
    try:
        parsed = json.loads(raw)
        sentences = parsed["sentences"]
        if not isinstance(sentences, list) or not 1 <= len(sentences) <= 6:
            return checks
        if any(not isinstance(sentence, dict) or any(not isinstance(sentence.get(key), str) for key in ("text", "evidence", "source")) for sentence in sentences):
            return checks
        checks["json"] = True
        context = json.loads(row["messages"][1]["content"])
        evidence = {doc["id"]: doc["text"] for doc in context["knowledge"]}
        evidence["observation"] = context["observation"]
        checks["quotes"] = all(10 <= len(sentence["evidence"]) <= 80 and sentence["evidence"] in evidence.get(sentence["source"], "") for sentence in sentences)
        answer = " ".join(sentence["text"] for sentence in sentences)
        checks["scenario"] = all(re.search(pattern, answer, re.I) for pattern in row["checks"]["must"]) and not any(re.search(pattern, answer, re.I) for pattern in row["checks"]["forbid"])
    except (ValueError, KeyError, TypeError):
        pass
    return {**checks, "all": all(checks.values())}


def validate(directory):
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    snapshot = (directory / "source-snapshot.json").read_bytes()
    assert hashlib.sha256(snapshot).hexdigest() == (directory / "source-snapshot.sha256").read_text(encoding="utf-8").strip()
    docs = json.loads(snapshot.decode("utf-8"))
    prompts = {}
    for split, metadata in manifest["splits"].items():
        raw = (directory / (split + ".jsonl")).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == metadata["sha256"], "Frozen dataset hash changed"
        rows = [json.loads(line) for line in raw.decode("utf-8").splitlines()]
        assert len(rows) == metadata["count"]
        prompts[split] = set()
        for row in rows:
            assert "NOT human-reviewed" in row["reviewStatus"]
            assert score(row["messages"][-1]["content"], row)["all"], row["id"]
            assert "\ufffd" not in json.dumps(row, ensure_ascii=False)
            prompts[split].add(row["messages"][1]["content"])
            for source in row["provenance"]:
                assert hashlib.sha256(docs[source["id"]]["text"].encode("utf-8")).hexdigest() == source["originalTextSha256"]
        assert len(prompts[split]) == len(rows), "Duplicate training prompt"
    for left in prompts:
        for right in prompts:
            if left != right:
                assert not prompts[left] & prompts[right], "Train/evaluation leakage"
    return manifest


if __name__ == "__main__":
    manifest = validate(ROOT / "training/pilot-v1")
    print(json.dumps({key: value["count"] for key, value in manifest["splits"].items()}))
