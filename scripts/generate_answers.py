"""Generate auditable RAG answers from saved retrieval contexts.

This command calls the configured Gemini API. It never assigns quality scores.
Existing answers are reused only when the question, context, prompt and model match.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
import pandas as pd
from src.rag import build_rag_prompt, generate_answer, describe_gemini_error, DEFAULT_GEMINI_MODEL


def main():
    load_dotenv(ROOT / ".env")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contexts", type=Path, default=ROOT / "evaluation/results/contexts.jsonl")
    parser.add_argument("--output", type=Path, default=ROOT / "evaluation/results/answers.jsonl")
    parser.add_argument("--query-ids", nargs="+", required=True)
    parser.add_argument("--model", default=os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL))
    args = parser.parse_args()
    if not os.getenv("GEMINI_API_KEY"):
        raise ValueError("Chưa cấu hình GEMINI_API_KEY trong môi trường hoặc .env.")
    contexts = [json.loads(line) for line in args.contexts.read_text(encoding="utf-8").splitlines() if line.strip()]
    selected = [row for row in contexts if row["method"] == "Hybrid Search" and row["query_id"] in args.query_ids]
    absent = set(args.query_ids) - {row["query_id"] for row in selected}
    if absent:
        raise ValueError(f"Không có context cho các câu: {sorted(absent)}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    previous = []
    if args.output.exists():
        previous = [json.loads(line) for line in args.output.read_text(encoding="utf-8").splitlines() if line.strip()]
    completed = {row["request_sha256"] for row in previous if row.get("answer")}
    for row in selected:
        prompt = build_rag_prompt(row["query"], row["context"])
        fingerprint = hashlib.sha256((args.model + "\n" + prompt + "\ntemperature=0").encode()).hexdigest()
        if fingerprint in completed:
            print(f"Reuse {row['query_id']} / {row['strategy']}", flush=True)
            continue
        start = time.perf_counter()
        answer, error = "", ""
        try:
            answer = generate_answer(row["query"], row["context"], model_name=args.model)
        except Exception as exc:
            error = describe_gemini_error(exc)
        record = {
            **row, "model": args.model, "temperature": 0,
            "request_sha256": fingerprint,
            "generated_utc": datetime.now(timezone.utc).isoformat(),
            "generation_time_ms": round((time.perf_counter() - start) * 1000, 2),
            "answer": answer, "error": error,
        }
        with args.output.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        previous.append(record)
        if error:
            print(f"FAILED {row['query_id']} / {row['strategy']}: {error}", flush=True)
        else:
            completed.add(fingerprint)
            print(f"Saved {row['query_id']} / {row['strategy']}", flush=True)
    # Blank scoring columns are intentional: an actual reviewer must read sources.
    scores = [
        {"query_id": row["query_id"], "strategy": row["strategy"], "query": row["query"],
         "answer": row["answer"], "correctness_1to5": "", "completeness_1to5": "",
         "groundedness_1to5": "", "citation_accuracy_1to5": "", "evidence": ""}
        for row in previous if row.get("answer")
    ]
    pd.DataFrame(scores).to_csv(args.output.with_name("answer_scoring_blank.csv"), index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    main()
