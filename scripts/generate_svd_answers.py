"""Generate paired, auditable SVD answers using the saved Hybrid contexts.

Select the highest-recall Hybrid configuration and Fixed500 as a baseline.
If Fixed500 wins, compare it with Recursive500 instead. Requests use the same
prompt and temperature as the application; completed request hashes are reused.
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
from google import genai
from google.genai import types

from src.rag import build_rag_prompt, describe_gemini_error, DEFAULT_GEMINI_MODEL


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=ROOT / "evaluation/svd/results")
    parser.add_argument("--attempts", type=int, default=3)
    args = parser.parse_args()
    load_dotenv(ROOT / ".env")
    model = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL)
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        raise ValueError("GEMINI_API_KEY is not configured.")
    hybrid = pd.read_csv(args.results / "summary.csv")
    hybrid = hybrid[hybrid.method == "Hybrid Search"]
    # Prefer less text when retrieval metrics tie; file order is the final tie-break.
    best = hybrid.sort_values(["Recall@3", "nDCG@3", "context_chars"], ascending=[False, False, True], kind="stable").iloc[0].strategy
    baseline = "Fixed-size (500/100)" if best != "Fixed-size (500/100)" else "Recursive (500/100)"
    strategies = [baseline, best]
    selection = {
        "baseline": baseline, "candidate": best,
        "selection_rule": "Highest Hybrid Recall@3, then nDCG@3, then shorter context; baseline Fixed500 (Recursive500 if Fixed500 wins).",
        "generation_scope": "All 15 questions, two Hybrid chunking configurations; not a test-set-independent model selection.",
        "model": model, "temperature": 0,
    }
    (args.results / "answer_selection.json").write_text(json.dumps(selection, ensure_ascii=False, indent=2), encoding="utf-8")
    contexts = [json.loads(x) for x in (args.results / "contexts.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    selected = [x for x in contexts if x["method"] == "Hybrid Search" and x["strategy"] in strategies]
    if len(selected) != 30:
        raise ValueError(f"Expected 30 contexts, found {len(selected)}")
    log = args.results / "answers.jsonl"
    old = [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines() if x.strip()] if log.exists() else []
    successful = {x["request_sha256"]: x for x in old if x.get("answer")}
    final = []
    with genai.Client(api_key=key, http_options=types.HttpOptions(timeout=60000)) as client:
        for row in selected:
            prompt = build_rag_prompt(row["query"], row["context"])
            fingerprint = hashlib.sha256((model + "\n" + prompt + "\ntemperature=0").encode()).hexdigest()
            if fingerprint in successful:
                final.append(successful[fingerprint])
                print(f"Reused {row['query_id']} / {row['strategy']}", flush=True)
                continue
            for attempt in range(1, max(1, args.attempts) + 1):
                start = time.perf_counter()
                answer, error, usage = "", "", {}
                try:
                    response = client.models.generate_content(model=model, contents=prompt, config=types.GenerateContentConfig(temperature=0))
                    answer = response.text or ""
                    if not answer:
                        raise RuntimeError("Empty response")
                    usage = response.usage_metadata.model_dump(mode="json", exclude_none=True) if response.usage_metadata else {}
                except Exception as exc:
                    error = describe_gemini_error(exc)
                record = {
                    **row, "model": model, "temperature": 0,
                    "request_sha256": fingerprint,
                    "generated_utc": datetime.now(timezone.utc).isoformat(),
                    "generation_time_ms": round((time.perf_counter() - start) * 1000, 2),
                    "usage_metadata": usage, "answer": answer, "error": error,
                }
                with log.open("a", encoding="utf-8") as handle:
                    handle.write(json.dumps(record, ensure_ascii=False) + "\n")
                if answer:
                    successful[fingerprint] = record
                    final.append(record)
                    print(f"Saved {row['query_id']} / {row['strategy']}", flush=True)
                    break
                print(f"Failed attempt {attempt}: {row['query_id']} / {row['strategy']}: {error}", flush=True)
                if attempt < args.attempts:
                    time.sleep(2 * attempt)
    (args.results / "answers_final.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in final), encoding="utf-8")
    print(f"Final successful answers: {len(final)}/30", flush=True)
    if len(final) != 30:
        raise SystemExit(1)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
