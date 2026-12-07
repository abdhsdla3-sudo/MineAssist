"""Build the sentence-pick training set for a smaller model (docs/knowledge/MODEL_SIZE_2026-12-06.md).

Questions: knowledge/questions/doc_questions.json (questions each knowledge document answers, written from the
documents, not from the evaluation sets). Each question goes through the real Backend pipeline in-process
(route -> parse -> retrieval -> candidate sentences -> pick prompt), so the training input is exactly what the
model sees in the game.

Labels:
- positive: the teacher model (8B, the current default) picks; only picks from the question's own document are
  kept, because the question was written for that document. Examples where the teacher picked nothing from it are
  dropped rather than guessed.
- empty (easy): the pick prompt of one question with the question replaced by another question whose retrieved
  documents share none with the shown sentences. The answer is {"picks": []}.
- empty (hard): the question's own document's sentences removed, only the neighbouring documents retrieved with it
  left (same topic). Made only when the teacher picked nothing from those neighbours. This is the case the 4B
  model failed: a sentence on the same topic that does not answer the question.

With --labels teacher (pick-v4) the positive label is every sentence the teacher picked, its empty answers are
kept as empty examples, and hard empties are made only where the teacher picked from the question's document alone.

Split by document (dev documents are never in train). The 61 community questions and the live 74 are not used.
Usage (project root, Ollama running the teacher):
  py -3 -X utf8 tools/finetuning/build_pick_dataset.py [--teacher qwen3:8b-q4_K_M] [--out training/pick-v1]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "tools"))

from mineassist_backend.llm import LLMConfig, OllamaProvider  # noqa: E402
from mineassist_backend.parser import parse_request  # noqa: E402
from mineassist_backend.pick import PICK_SCHEMA  # noqa: E402
from mineassist_backend.rag import KnowledgeRetriever, load_documents, retrieve_for_player  # noqa: E402
from mineassist_backend.response import generate_response  # noqa: E402
from mineassist_backend.router import route_question  # noqa: E402
import live_answer_eval as live  # noqa: E402

EMPTY = json.dumps({"picks": []}, ensure_ascii=False)


class Capturing:
    """Forwards to the teacher and keeps the pick call (system, prompt, raw)."""

    def __init__(self, provider):
        self.provider, self.config, self.pick = provider, provider.config, None

    def generate(self, *args, **kwargs):
        return self.provider.generate(*args, **kwargs)

    def generate_structured(self, system, prompt, schema, **kwargs):
        raw = self.provider.generate_structured(system, prompt, schema, **kwargs)
        if schema is PICK_SCHEMA:
            self.pick = (system, prompt, raw)
        return raw


def dimension_for(document_id: str) -> str:
    if "nether" in document_id:
        return "minecraft:the_nether"
    if document_id.startswith("wiki_end_"):
        return "minecraft:the_end"
    return "minecraft:overworld"


def player_for(document_id: str) -> dict:
    items = [live.pick("iron"), live.stack("minecraft:torch", 16), live.stack("minecraft:bread", 8)]
    return live.player(dimension_for(document_id), 20.0, 20, items, y=64.0)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--teacher", default="qwen3:8b-q4_K_M")
    parser.add_argument("--out", type=Path, default=ROOT / "training" / "pick-v3")
    parser.add_argument("--empty-ratio", type=float, default=0.4)
    parser.add_argument("--seed", type=int, default=1206)
    # target (pick-v3): only the teacher's picks from the question's own document, examples without one dropped.
    # teacher (pick-v4): every pick the teacher made (distillation), including its empty answers; pick-v3 taught
    # the 4B to pick too few sentences.
    parser.add_argument("--labels", choices=("target", "teacher"), default="target")
    args = parser.parse_args()
    if args.out.exists():
        raise SystemExit(f"{args.out} exists; make a new version instead of overwriting")
    questions = json.loads((ROOT / "knowledge" / "questions" / "doc_questions.json").read_text(encoding="utf-8"))
    # Never train on a question an evaluation asks (the live 74 + fresh questions, every community set).
    evaluation = {case[3] for case in live.S} | {case[2] for case in live.R} | {case[1] for case in live.INTENTS}
    for path in (ROOT / "sources").glob("community-questions-*.json"):
        evaluation |= {item["question"] for item in json.loads(path.read_text(encoding="utf-8"))["questions"]}
    normal = lambda text: "".join(text.split()).rstrip("?").casefold()
    evaluation = {normal(text) for text in evaluation}
    questions = {document_id: [item for item in items if normal(item) not in evaluation] for document_id, items in questions.items()}
    retriever = KnowledgeRetriever(load_documents())
    teacher = OllamaProvider(LLMConfig("ollama", args.teacher, timeout_seconds=60))
    captured, skipped = [], {"no_pick_call": 0, "target_not_shown": 0, "teacher_missed_target": 0}
    total = sum(len(items) for items in questions.values())
    for document_id, items in questions.items():
        for number, question in enumerate(items):
            provider = Capturing(teacher)
            mode = route_question(question).mode
            request = {"schemaVersion": 3, "mode": mode, "question": question, "player": player_for(document_id), "structure": None}
            if mode == "engineering":
                request["structure"] = {"target": live.block("TARGET", "minecraft:grass_block", (10, 63, -21), {"snowy": "false"}), "structureBlocks": []}
            response = generate_response(parse_request(request), retriever, provider, llm_enabled=True)
            if provider.pick is None:
                skipped["no_pick_call"] += 1
                continue
            system, prompt, raw = provider.pick
            context = json.loads(prompt)
            shown = {item["id"] for item in context["sentences"]}
            sources = {}
            # Candidate ids are k{document index}-{n} over the response's sources, in order.
            response_sources = [hit.document.document_id for hit in response.sources]
            for sentence_id in shown:
                index = int(sentence_id[1:].split("-")[0]) - 1
                if index < len(response_sources):
                    sources[sentence_id] = response_sources[index]
            target_ids = [sentence_id for sentence_id, source in sources.items() if source == document_id]
            if not target_ids and args.labels == "target":
                skipped["target_not_shown"] += 1
                continue
            try:
                picks = [str(item) for item in json.loads(raw)["picks"]]
            except (ValueError, KeyError, TypeError):
                picks = []
            neighbour_picked = any(item in sources and sources[item] != document_id for item in picks)
            if args.labels == "teacher":
                kept = list(dict.fromkeys(item for item in picks if item in shown))
                if not kept:
                    skipped["teacher_empty"] = skipped.get("teacher_empty", 0) + 1  # kept as an empty example
            else:
                kept = [item for item in picks if item in target_ids]
                if not kept:
                    skipped["teacher_missed_target"] += 1
                    continue
            captured.append({"document": document_id, "number": number, "question": question, "system": system, "prompt": prompt,
                             "answer": json.dumps({"picks": kept}, ensure_ascii=False), "teacherRaw": raw,
                             "shownDocuments": sorted(set(sources.values())), "neighbourPicked": neighbour_picked,
                             "onlyTarget": bool(kept) and all(item in target_ids for item in kept)})
            print(json.dumps({"done": len(captured) + sum(skipped.values()), "total": total, "kept": len(captured)}), flush=True)
    rng = random.Random(args.seed)
    documents = sorted({row["document"] for row in captured})
    rng.shuffle(documents)
    dev_documents = set(documents[: max(1, len(documents) // 10)])
    retrieved = {}
    for row in captured:
        retrieved[row["question"]] = {hit.document.document_id for hit in retrieve_for_player(retriever, row["question"], dimension_for(row["document"]))}
    splits = {"train": [], "dev": []}
    for row in captured:
        split = "dev" if row["document"] in dev_documents else "train"
        kind = "answer" if json.loads(row["answer"])["picks"] else "teacher_empty"
        splits[split].append({"id": f"pos-{row['document']}-{row['number']}", "kind": kind, "document": row["document"],
                              "messages": [{"role": "system", "content": row["system"]}, {"role": "user", "content": row["prompt"]},
                                           {"role": "assistant", "content": row["answer"]}]})
    for split in ("train", "dev"):
        for row in captured:
            if (row["document"] in dev_documents) != (split == "dev") or row["neighbourPicked"] or not row["onlyTarget"]:
                continue
            context = json.loads(row["prompt"])
            target_index = json.loads(row["answer"])["picks"][0][1:].split("-")[0]
            rest = [item for item in context["sentences"] if item["id"][1:].split("-")[0] != target_index]
            if not rest:
                continue
            order = list(dict.fromkeys(item["id"][1:].split("-")[0] for item in rest))
            context["sentences"] = [{"id": f"k{order.index(item['id'][1:].split('-')[0]) + 1}-{item['id'].split('-')[1]}", "text": item["text"]} for item in rest]
            splits[split].append({"id": f"hard-{row['document']}-{row['number']}", "kind": "empty_hard", "document": row["document"], "messages": [
                {"role": "system", "content": row["system"]},
                {"role": "user", "content": json.dumps(context, ensure_ascii=False, separators=(",", ":"))},
                {"role": "assistant", "content": EMPTY}]})
        hard = sum(item["kind"] in ("empty_hard", "teacher_empty") for item in splits[split])
        answers = sum(item["kind"] == "answer" for item in splits[split])
        pool = [row for row in captured if (row["document"] in dev_documents) == (split == "dev")]
        wanted = max(0, int(answers * args.empty_ratio / (1 - args.empty_ratio)) - hard)
        attempts = 0
        made = 0
        while made < wanted and attempts < wanted * 50:
            attempts += 1
            host, other = rng.choice(pool), rng.choice(pool)
            if other["document"] in host["shownDocuments"] or retrieved[other["question"]] & set(host["shownDocuments"]):
                continue
            context = json.loads(host["prompt"])
            context["question"] = other["question"]
            context.pop("questionMeaning", None)
            splits[split].append({"id": f"empty-{host['document']}-{host['number']}-{other['document']}-{other['number']}", "kind": "empty",
                                  "document": host["document"], "messages": [
                                      {"role": "system", "content": host["system"]},
                                      {"role": "user", "content": json.dumps(context, ensure_ascii=False, separators=(",", ":"))},
                                      {"role": "assistant", "content": EMPTY}]})
            made += 1
        rng.shuffle(splits[split])
    args.out.mkdir(parents=True)
    manifest = {"teacher": args.teacher, "labels": args.labels, "seed": args.seed, "emptyRatio": args.empty_ratio, "skipped": skipped,
                "devDocuments": sorted(dev_documents), "splits": {}}
    for split, rows in splits.items():
        text = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
        (args.out / f"{split}.jsonl").write_text(text, encoding="utf-8")
        manifest["splits"][split] = {"rows": len(rows), "answer": sum(row["kind"] == "answer" for row in rows),
                                     "empty": sum(row["kind"] == "empty" for row in rows),
                                     "emptyHard": sum(row["kind"] == "empty_hard" for row in rows),
                                     "teacherEmpty": sum(row["kind"] == "teacher_empty" for row in rows),
                                     "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()}
    (args.out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(manifest["splits"], ensure_ascii=False), json.dumps(skipped))


if __name__ == "__main__":
    main()
