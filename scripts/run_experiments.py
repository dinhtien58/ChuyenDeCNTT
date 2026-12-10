"""Reproduce Project 1 retrieval experiments without calling an LLM API.

Run from any working directory using the repository virtual environment.
Cached pages contain the actual extracted/OCR text and are for this experiment;
PDF SHA-256 values are checked before reusing them.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import pandas as pd
import torch
from sentence_transformers import SentenceTransformer
from huggingface_hub import try_to_load_from_cache

from src.chunking import (
    chunk_statistics, fixed_size_chunking, recursive_chunking,
    semantic_chunking, page_based_chunking,
)
from src.evaluation import run_evaluation
from src.pdf_loader import extract_pdf_pages
from src.retrieval import build_search_resources


def dump_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corpus", type=Path, default=ROOT / "data/sample_corpus")
    parser.add_argument("--questions", type=Path, default=ROOT / "evaluation/questions.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "evaluation/results")
    parser.add_argument("--model", default="sentence-transformers/distiluse-base-multilingual-cased-v2")
    parser.add_argument("--allow-download", action="store_true", help="Allow missing embedding model files to be downloaded.")
    parser.add_argument("--no-ocr", action="store_true")
    parser.add_argument("--extract-only", action="store_true", help="Only extract/cache PDF pages; do not load the model.")
    parser.add_argument("--tesseract", help="Path to a local tesseract executable.")
    parser.add_argument("--ocr-lang", default="vie+eng")
    parser.add_argument("--pages-cache", type=Path, help="Reuse saved pages.json with matching PDF hashes.")
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--strategies", nargs="+", choices=["fixed500", "recursive500", "fixed1000", "recursive1000", "semantic", "page"],
                        default=["fixed500", "recursive500", "fixed1000", "recursive1000", "semantic", "page"])
    parser.add_argument("--methods", nargs="+", choices=["Hybrid Search", "Semantic Search", "Keyword Search"],
                        default=["Hybrid Search", "Semantic Search", "Keyword Search"])
    return parser.parse_args()


def main():
    args = arguments()
    started = time.perf_counter()
    started_utc = datetime.now(timezone.utc).isoformat()
    args.output.mkdir(parents=True, exist_ok=True)
    torch.set_num_threads(args.threads)
    if args.tesseract:
        import pytesseract
        pytesseract.pytesseract.tesseract_cmd = args.tesseract
    pdfs = sorted(args.corpus.glob("*.pdf"))
    if not pdfs:
        raise ValueError("Corpus does not contain PDF files.")
    hashes = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in pdfs}
    if args.pages_cache:
        cached = json.loads(args.pages_cache.read_text(encoding="utf-8"))
        if cached["pdf_sha256"] != hashes:
            raise ValueError("Cached PDF hashes differ from the current corpus.")
        if cached["ocr_enabled"] != (not args.no_ocr) or cached["ocr_lang"] != args.ocr_lang:
            raise ValueError("Cached OCR settings differ from the requested settings.")
        pages, corpus_summary, warnings = cached["pages"], cached["corpus_summary"], cached["warnings"]
        extraction_seconds = cached["extraction_seconds"]
        print(f"Reused {len(pages)} extracted pages", flush=True)
    else:
        extraction_start = time.perf_counter()
        pages, corpus_summary, warnings = [], [], []
        for path in pdfs:
            extracted, extraction_warnings, total = extract_pdf_pages(
                str(path), ocr_enabled=not args.no_ocr, ocr_lang=args.ocr_lang,
            )
            pages.extend(extracted)
            warnings.extend(extraction_warnings)
            corpus_summary.append({
                "source": path.name, "pdf_pages": total,
                "extracted_pages": len(extracted),
                "ocr_pages": sum(page["extraction_method"] == "OCR" for page in extracted),
                "text_chars": sum(len(page["text"]) for page in extracted),
                "sha256": hashes[path.name],
            })
            print(f"Read {path.name}: {len(extracted)}/{total} pages", flush=True)
        extraction_seconds = time.perf_counter() - extraction_start
    manifest_path = args.corpus / "MANIFEST.json"
    if manifest_path.exists():
        catalog = {
            item["file"]: {key: value for key, value in item.items() if key not in {"file", "pages", "bytes"}}
            for item in json.loads(manifest_path.read_text(encoding="utf-8"))
        }
        pages = [{**catalog.get(page["source"], {}), **page} for page in pages]
    for item in corpus_summary:
        source_pages = [page for page in pages if page["source"] == item["source"]]
        item["pages_at_least_150_nonspace_chars"] = sum(page.get("text_chars", 0) >= 150 for page in source_pages)
        item["nonspace_chars"] = sum(page.get("text_chars", 0) for page in source_pages)
    dump_json(args.output / "pages.json", {
        "pdf_sha256": hashes, "ocr_enabled": not args.no_ocr, "ocr_lang": args.ocr_lang,
        "extraction_seconds": extraction_seconds, "corpus_summary": corpus_summary,
        "warnings": warnings, "pages": pages,
    })
    if any("không OCR được" in warning for warning in warnings):
        raise RuntimeError("OCR failed on one or more pages. Review pages.json before benchmarking.")
    pd.DataFrame(corpus_summary).to_csv(args.output / "corpus_summary.csv", index=False, encoding="utf-8-sig")
    if args.extract_only:
        print(f"Saved {len(pages)} extracted pages to {args.output / 'pages.json'}", flush=True)
        return
    questions = pd.read_csv(args.questions)
    model_start = time.perf_counter()
    model = SentenceTransformer(args.model, local_files_only=not args.allow_download, device="cpu")
    model_seconds = time.perf_counter() - model_start
    # Warm-up is excluded from retrieval latency. No query/vector cache is used.
    model.encode(["Khởi động mô hình embedding"], normalize_embeddings=True, show_progress_bar=False)
    factories = {
        "fixed500": ("Fixed-size (500/100)", lambda: fixed_size_chunking(pages, 500, 100)),
        "recursive500": ("Recursive (500/100)", lambda: recursive_chunking(pages, 500, 100)),
        "fixed1000": ("Fixed-size (1000/200)", lambda: fixed_size_chunking(pages, 1000, 200)),
        "recursive1000": ("Recursive (1000/200)", lambda: recursive_chunking(pages, 1000, 200)),
        "semantic": ("Semantic (80/250/900)", lambda: semantic_chunking(pages, model, 80, 250, 900)),
        "page": ("Page-based (1 trang/chunk)", lambda: page_based_chunking(pages)),
    }
    all_frames, stats, build_times = [], [], []
    for key in args.strategies:
        name, factory = factories[key]
        chunk_start = time.perf_counter()
        chunks = factory()
        chunk_seconds = time.perf_counter() - chunk_start
        index_start = time.perf_counter()
        resource = build_search_resources(chunks, model)
        index_seconds = time.perf_counter() - index_start
        token_lengths = [len(model.tokenizer.encode(chunk["text"], truncation=False)) for chunk in chunks]
        stat = chunk_statistics(name, chunks)
        stat.update({
            "chunks_exceeding_model_limit": sum(length > model.max_seq_length for length in token_lengths),
            "model_max_seq_length": model.max_seq_length,
            "average_input_tokens": sum(token_lengths) / len(token_lengths),
        })
        stats.append(stat)
        build_times.append({"strategy": name, "chunking_seconds": chunk_seconds, "index_seconds": index_seconds})
        dump_json(args.output / f"chunks_{key}.json", chunks)
        for method in args.methods:
            frame = run_evaluation({name: resource}, model, questions, method=method,
                                   k=3, candidate_k=8, repeats=args.repeats, include_details=True)
            all_frames.append(frame)
            print(f"Evaluated {name}, {method}: {len(frame)} queries", flush=True)
        # Avoid holding all six BM25/FAISS resources in RAM at once.
        del resource
    details = pd.concat(all_frames, ignore_index=True)
    with (args.output / "contexts.jsonl").open("w", encoding="utf-8") as handle:
        for record in details.to_dict("records"):
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    metrics = details.drop(columns=["context", "retrieved_chunks"])
    metrics.to_csv(args.output / "retrieval_results.csv", index=False, encoding="utf-8-sig")
    columns = ["Precision@3", "Recall@3", "Hit@3", "MRR@3", "nDCG@3", "retrieval_time_ms", "context_chars", "retrieved_unique_pages"]
    for groups, filename in [(["strategy", "method"], "summary.csv"), (["strategy", "method", "query_type"], "summary_by_query_type.csv")]:
        metrics.groupby(groups, sort=False)[columns].mean().reset_index().to_csv(args.output / filename, index=False, encoding="utf-8-sig")
    pd.DataFrame(stats).to_csv(args.output / "chunk_statistics.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(build_times).to_csv(args.output / "build_times.csv", index=False, encoding="utf-8-sig")
    packages = {name: importlib.metadata.version(name) for name in ["torch", "sentence-transformers", "faiss-cpu", "rank-bm25", "pandas", "pymupdf", "langchain-text-splitters"]}
    cached_config = try_to_load_from_cache(args.model, "config.json")
    model_revision = Path(cached_config).parent.name if isinstance(cached_config, str) else None
    source_paths = [ROOT / "src" / name for name in ["pdf_loader.py", "chunking.py", "retrieval.py", "evaluation.py"]] + [Path(__file__)]
    dump_json(args.output / "run_metadata.json", {
        "started_utc": started_utc,
        "command": [sys.executable, *sys.argv], "pdf_sha256": hashes,
        "questions_sha256": hashlib.sha256(args.questions.read_bytes()).hexdigest(),
        "model_name": args.model, "embedding_dimension": model.get_embedding_dimension(),
        "model_revision": model_revision,
        "code_sha256": {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest() for path in source_paths},
        "model_max_seq_length": model.max_seq_length,
        "device": "cpu", "torch_threads": args.threads,
        "os": platform.platform(), "processor": platform.processor(), "python": platform.python_version(),
        "packages": packages, "ocr_enabled": not args.no_ocr, "ocr_lang": args.ocr_lang,
        "pages_cache_reused": str(args.pages_cache) if args.pages_cache else None,
        "extraction_seconds": extraction_seconds, "model_load_seconds": model_seconds,
        "total_elapsed_seconds": time.perf_counter() - started,
        "candidate_k": 8, "rrf_k": 60, "final_k": 3, "timing_repeats": args.repeats,
        "timing_statistic": "Median per query of repeated searches, including query encoding; model warm-up excluded",
        "metric_definition": "First 3 chunks only; each relevant source-page credited once at its original chunk rank. Precision = unique relevant pages / 3; recall = unique relevant pages / labeled pages; MRR@3 truncated at 3.",
        "ground_truth_unit": "source + physical PDF page; sections retained for audit, not scored",
        "query_type_counts": dict(Counter(questions["query_type"])),
        "warnings": warnings,
    })
    print(f"Saved {len(metrics)} rows to {args.output}", flush=True)


if __name__ == "__main__":
    main()
