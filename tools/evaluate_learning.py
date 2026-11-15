"""Save reproducible local-model comparisons for presentation review."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from mineassist_backend.llm import DisabledProvider, LLMConfig, LLMProvider, LLMUnavailableError, OllamaProvider
from mineassist_backend.parser import parse_request
from mineassist_backend.rag import KnowledgeRetriever, load_documents
from mineassist_backend.response import generate_response, system_prompt_for


class RecordedProvider:
    def __init__(self, provider: LLMProvider) -> None:
        self.provider = provider
        self.system_prompt: str | None = None
        self.user_prompt: str | None = None
        self.schema: dict | None = None
        self.raw_answer: str | None = None
        self.attempts: list[dict] = []

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        self.system_prompt = system_prompt
        self.user_prompt = user_prompt
        self.raw_answer = self.provider.generate(system_prompt, user_prompt)
        return self.raw_answer

    def generate_structured(self, system_prompt: str, user_prompt: str, schema: dict, *, timeout_seconds: float | None = None) -> str:
        self.system_prompt = system_prompt
        self.user_prompt = user_prompt
        self.schema = schema
        structured = getattr(self.provider, "generate_structured", None)
        self.raw_answer = structured(system_prompt, user_prompt, schema, timeout_seconds=timeout_seconds) if callable(structured) else self.provider.generate(system_prompt, user_prompt)
        self.attempts.append({"systemPrompt": system_prompt, "userPrompt": user_prompt, "format": schema, "rawModelAnswer": self.raw_answer})
        return self.raw_answer


def main() -> None:
    parser = argparse.ArgumentParser(description="교육용 고정 스냅샷의 구성별 비교. 점수는 사람이 검토합니다.")
    parser.add_argument("--llm", action="store_true", help="설치된 로컬 모델로 실제 생성을 수행")
    parser.add_argument("--model", default="qwen3:4b-instruct-2507-q4_K_M")
    parser.add_argument("--output", type=Path, default=ROOT / "build" / "presentation-evaluation")
    args = parser.parse_args()
    cases_path = ROOT / "docs" / "presentation" / "cases.json"
    cases = json.loads(cases_path.read_text(encoding="utf-8"))
    model = args.model
    provider = OllamaProvider(LLMConfig("ollama", model, timeout_seconds=60)) if args.llm else DisabledProvider()
    retriever = KnowledgeRetriever(load_documents())
    results = []
    for case in cases:
        request = parse_request(case["request"])
        conditions = ("rules", "question_only", "context_only", "context_rag") if args.llm else ("rules",)
        for condition in conditions:
            started = perf_counter()
            recorded = RecordedProvider(provider)
            try:
                if condition == "question_only":
                    answer = recorded.generate(system_prompt_for(request), request.question)
                    result = {"answer": answer, "llmStatus": "generated", "sources": []}
                else:
                    selected = KnowledgeRetriever(()) if condition == "context_only" else retriever
                    response = generate_response(request, selected, recorded, llm_enabled=condition != "rules")
                    result = response.to_dict()
            except LLMUnavailableError as error:
                result = {"answer": str(error), "llmStatus": "unavailable", "sources": []}
            results.append({"case": case["id"], "condition": condition, "durationSeconds": round(perf_counter() - started, 3),
                            "expectedObservation": case["expectedObservation"], "systemPrompt": recorded.system_prompt, "userPrompt": recorded.user_prompt,
                            "format": recorded.schema, "rawModelAnswer": recorded.raw_answer,
                            "structuredAttempts": recorded.attempts,
                            "response": result, "humanCorrectness": "", "humanUsefulness": "", "humanContradiction": ""})
            print(case["id"], condition, result["llmStatus"], flush=True)
    args.output.mkdir(parents=True, exist_ok=True)
    report = {"model": model if args.llm else None, "datasetType": "synthetic fixed snapshots, not live game observations",
              "sourceSha256": {str(path.relative_to(ROOT)).replace("\\", "/"): hashlib.sha256(path.read_bytes()).hexdigest()
                               for path in (ROOT / "backend/mineassist_backend/response.py", ROOT / "backend/mineassist_backend/redstone.py", ROOT / "backend/mineassist_backend/reasoning.py")},
              "casesSha256": hashlib.sha256(cases_path.read_bytes()).hexdigest(),
              "options": {"temperature": 0, "plain_num_predict": 512, "structured_num_predict": 1024, "num_ctx": 8192}, "results": results}
    (args.output / "results.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with (args.output / "human-review.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(("case", "condition", "llmStatus", "durationSeconds", "expectedObservation", "answer", "correctness_0_to_2", "usefulness_0_to_2", "contradiction_yes_no"))
        for row in results:
            writer.writerow((row["case"], row["condition"], row["response"]["llmStatus"], row["durationSeconds"],
                             row["expectedObservation"], "\n".join(line.rstrip() for line in row["response"]["answer"].splitlines()), "", "", ""))


if __name__ == "__main__":
    main()
