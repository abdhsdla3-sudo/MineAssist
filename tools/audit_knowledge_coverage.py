"""Audit retrieval coverage separately from generated-answer correctness."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from mineassist_backend.rag import KnowledgeRetriever, load_documents, retrieve_for_player
from mineassist_backend.router import route_question


def audit(catalog: dict, directory: Path = ROOT / "knowledge") -> dict:
    documents = load_documents(directory)
    retriever = KnowledgeRetriever(documents)
    results = []
    for case in catalog["cases"]:
        route = route_question(case["question"])
        hits = (retrieve_for_player(retriever, case["question"], case.get("dimension", "minecraft:overworld"))
                if route.mode == "basic" else retriever.retrieve(case["question"], route.mode))
        ids = [hit.document.document_id for hit in hits]
        passed = route.mode == case["mode"] and any(identifier.startswith(prefix) for identifier in ids for prefix in case["expected_prefixes"])
        results.append({**case, "retrieved_ids": ids, "actual_mode": route.mode, "covered": passed})
    return {"target_version": "1.21.10", "scope": "Curated retrieval regression cases; not answer accuracy, complete game coverage, or user-world observation.",
            "documents": len(documents), "semantic_documents": len(retriever.semantic_documents),
            "mechanics": dict(sorted(Counter(doc.mechanic for doc in documents).items())),
            "cases": len(results), "covered": sum(case["covered"] for case in results),
            "unresolved_observations": catalog["unresolved_observations"], "results": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=ROOT / "sources/knowledge-coverage.json")
    parser.add_argument("--output", type=Path, default=ROOT / "build/knowledge-coverage.json")
    args = parser.parse_args()
    report = audit(json.loads(args.catalog.read_text(encoding="utf-8")))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Retrieval cases covered: {report['covered']}/{report['cases']}; documents: {report['documents']}")
    for case in report["results"]:
        if not case["covered"]:
            print("MISSING", case["question"], case["retrieved_ids"])
    sys.exit(0 if report["covered"] == report["cases"] else 1)
