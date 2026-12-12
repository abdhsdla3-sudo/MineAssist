"""Checks structure, provenance hashes, copied evidence, and split isolation."""
import argparse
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


def validate_pick(directory):
    """Check frozen pick bytes, answer references, and document/prompt split isolation."""
    directory = Path(directory)
    manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
    documents, prompts = {}, {}
    all_ids = set()
    for split, metadata in manifest["splits"].items():
        raw = (directory / f"{split}.jsonl").read_bytes()
        if hashlib.sha256(raw).hexdigest() != metadata["sha256"]:
            raise ValueError(f"{split}: frozen dataset hash differs; use LF line endings")
        rows = [json.loads(line) for line in raw.decode("utf-8").splitlines()]
        if len(rows) != metadata["rows"]:
            raise ValueError(f"{split}: row count differs from manifest")
        documents[split], prompts[split] = set(), set()
        for row in rows:
            if row["id"] in all_ids:
                raise ValueError(f"Duplicate row id: {row['id']}")
            all_ids.add(row["id"])
            messages = row["messages"]
            if [message["role"] for message in messages] != ["system", "user", "assistant"]:
                raise ValueError(f"{row['id']}: unexpected message roles")
            context = json.loads(messages[1]["content"])
            picks = json.loads(messages[2]["content"])["picks"]
            candidates = {sentence["id"] for sentence in context["sentences"]}
            if not isinstance(picks, list) or any(not isinstance(pick, str) or pick not in candidates for pick in picks):
                raise ValueError(f"{row['id']}: answer selects an unknown sentence")
            prompts[split].add(messages[1]["content"])
            documents[split].add(row["document"])
    for left in documents:
        for right in documents:
            if left != right and (documents[left] & documents[right] or prompts[left] & prompts[right]):
                raise ValueError(f"{left}/{right}: document or prompt overlap")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=ROOT / "training/pilot-v1")
    args = parser.parse_args()
    if (args.dataset / "source-snapshot.json").is_file():
        manifest = validate(args.dataset)
    else:
        manifest = validate_pick(args.dataset)
    print(json.dumps({key: value.get("count", value.get("rows")) for key, value in manifest["splits"].items()}))
