"""Independently reconcile the saved SVD retrieval evidence, without an LLM.

Run after run_svd_experiments.py. This audit reads saved top-three chunks rather
than calling the evaluation helper again, so it can detect arithmetic/export
inconsistencies. It does not judge whether an answer or ground-truth label is
semantically correct.
"""
from __future__ import annotations

from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "evaluation/svd/results"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def page_key(item):
    return Path(item["source"]).name.lower(), int(item["page"])


def signature(chunks):
    # Strategy names/IDs and source metadata are intentionally not text inputs.
    return [(item["source"], int(item["page"]), item["text"]) for item in chunks]


def coverage(chunks):
    intervals = defaultdict(list)
    interval_chars = 0
    for item in chunks:
        start, end = int(item["start_char"]), int(item["end_char"])
        intervals[page_key(item)].append((start, end))
        interval_chars += end - start
    covered = 0
    for items in intervals.values():
        current_start, current_end = sorted(items)[0]
        for start, end in sorted(items)[1:]:
            if start > current_end:
                covered += current_end - current_start
                current_start, current_end = start, end
            else:
                current_end = max(current_end, end)
        covered += current_end - current_start
    return {
        "chunk_count": len(chunks),
        "chunk_text_chars": sum(len(item["text"]) for item in chunks),
        "summed_source_span_chars": interval_chars,
        "unique_source_span_chars": covered,
        "overlapping_source_span_chars": interval_chars - covered,
    }


def main():
    pages = read_json(RESULTS / "pages.json")["pages"]
    available = {page_key(item) for item in pages}
    with (ROOT / "evaluation/svd/questions.csv").open(encoding="utf-8-sig", newline="") as handle:
        questions = list(csv.DictReader(handle))
    counts = Counter(item["query_type"] for item in questions)
    assert len(questions) == 15 and counts == {
        "Keyword": 5, "Semantic": 5, "Multi-information": 5,
    }, counts
    question_map = {item["query_id"]: item for item in questions}
    assert len(question_map) == 15
    for question in questions:
        truth = {page_key(item) for item in json.loads(question["ground_truth_pages"])}
        assert truth and truth <= available, question["query_id"]
        if question["query_type"] == "Multi-information":
            assert len(truth) >= 2, question["query_id"]

    contexts = [json.loads(line) for line in (RESULTS / "contexts.jsonl").read_text(encoding="utf-8").splitlines() if line]
    assert len(contexts) == 270, len(contexts)
    with (RESULTS / "retrieval_results.csv").open(encoding="utf-8-sig", newline="") as handle:
        exported = list(csv.DictReader(handle))
    row_key = lambda item: (item["strategy"], item["method"], item["query_id"])
    exports = {row_key(item): item for item in exported}
    assert len(exports) == len(contexts)
    groups = defaultdict(list)
    duplicate_rows = []
    for row in contexts:
        assert row["query"] == question_map[row["query_id"]]["query"]
        truth = {page_key(item) for item in json.loads(row["ground_truth_pages"])}
        assert truth == {page_key(item) for item in json.loads(question_map[row["query_id"]]["ground_truth_pages"])}
        chunks = row["retrieved_chunks"]
        assert len(chunks) <= 3
        seen, relevant_ranks = set(), []
        for rank, chunk in enumerate(chunks, 1):
            assert int(chunk["rank"]) == rank and page_key(chunk) in available
            key = page_key(chunk)
            if key in truth and key not in seen:
                relevant_ranks.append(rank)
            seen.add(key)
        found = len(relevant_ranks)
        dcg = sum(1 / math.log2(rank + 1) for rank in relevant_ranks)
        idcg = sum(1 / math.log2(rank + 1) for rank in range(1, min(3, len(truth)) + 1))
        expected = {
            "Precision@3": found / 3, "Recall@3": found / len(truth),
            "Hit@3": float(bool(found)),
            "MRR@3": 1 / relevant_ranks[0] if found else 0,
            "nDCG@3": dcg / idcg,
        }
        for name, value in expected.items():
            assert math.isclose(row[name], value, abs_tol=1e-12), (row_key(row), name)
            assert math.isclose(float(exports[row_key(row)][name]), value, abs_tol=1e-12)
        assert int(row["context_chars"]) == len(row["context"])
        assert int(row["retrieved_unique_pages"]) == len(seen)
        if len(seen) < len(chunks):
            duplicate_rows.append({"strategy": row["strategy"], "method": row["method"], "query_id": row["query_id"], "retrieved_pages": row["retrieved_pages"]})
        groups[row["strategy"], row["method"]].append(row)
    assert len(groups) == 18 and all(len(rows) == 15 for rows in groups.values())
    for filename, grouping in [("summary.csv", ["strategy", "method"]), ("summary_by_query_type.csv", ["strategy", "method", "query_type"])]:
        with (RESULTS / filename).open(encoding="utf-8-sig", newline="") as handle:
            summary_rows = list(csv.DictReader(handle))
        regrouped = defaultdict(list)
        for row in contexts:
            regrouped[tuple(row[column] for column in grouping)].append(row)
        assert len(summary_rows) == len(regrouped)
        for row in summary_rows:
            members = regrouped[tuple(row[column] for column in grouping)]
            for metric in ["Precision@3", "Recall@3", "Hit@3", "MRR@3", "nDCG@3", "retrieval_time_ms", "context_chars", "retrieved_unique_pages"]:
                value = sum(item[metric] for item in members) / len(members)
                assert math.isclose(float(row[metric]), value, abs_tol=1e-9), (filename, grouping, metric)
    chunk_sets = {path.stem.removeprefix("chunks_"): read_json(path) for path in sorted(RESULTS.glob("chunks_*.json"))}
    assert len(chunk_sets) == 6
    buckets = defaultdict(list)
    for name, chunks in chunk_sets.items():
        serialized = json.dumps(signature(chunks), ensure_ascii=False).encode("utf-8")
        buckets[hashlib.sha256(serialized).hexdigest()].append(name)
    same_groups = [names for names in buckets.values() if len(names) > 1]
    for names in same_groups:
        # The display labels differ from chunk-internal names. Match using stats.
        if set(names) == {"fixed1000", "recursive1000", "page"}:
            display_names = ["Fixed-size (1000/200)", "Recursive (1000/200)", "Page-based (1 trang/chunk)"]
            for method in ["Hybrid Search", "Semantic Search", "Keyword Search"]:
                rows = [{item["query_id"]: item for item in groups[name, method]} for name in display_names]
                for query_id in question_map:
                    assert len({item[query_id]["retrieved_pages"] for item in rows}) == 1
                    for metric in ["Precision@3", "Recall@3", "Hit@3", "MRR@3", "nDCG@3", "context_chars"]:
                        assert len({item[query_id][metric] for item in rows}) == 1
    files = [ROOT / "scripts/run_svd_experiments.py", ROOT / "scripts/run_experiments.py", Path(__file__), ROOT / "data/svd_corpus/MANIFEST.json", ROOT / "evaluation/svd/questions.csv", RESULTS / "contexts.jsonl", RESULTS / "retrieval_results.csv"]
    audit = {
        "audited_utc": datetime.now(timezone.utc).isoformat(),
        "command": [sys.executable, *sys.argv],
        "status": "passed",
        "independent_checks": "All 270 saved top-three results: unique page P/R/Hit/MRR/nDCG independently recalculated; CSV/detail equality; both summary exports reconciled; 18 groups x 15; 5/5/5 question labels; GT pages exist; multi-information questions have >=2 source pages; context lengths and duplicate pages verified.",
        "query_type_counts": dict(counts),
        "result_rows": len(contexts),
        "source_page_count": len(pages),
        "source_page_chars": {"min": min(len(item["text"]) for item in pages), "mean": sum(len(item["text"]) for item in pages) / len(pages), "max": max(len(item["text"]) for item in pages)},
        "identical_chunk_input_groups": same_groups,
        "chunk_span_coverage": {name: coverage(chunks) for name, chunks in chunk_sets.items()},
        "top3_rows_with_duplicate_source_pages": duplicate_rows,
        "sha256": {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest() for path in files},
        "limits": [
            "Ground truth semantic correctness is a human/source review, not validated by this arithmetic audit.",
            "Selected source/page labels are not a pooled exhaustive relevance assessment; a relevant alternate slide can score as a miss.",
            "Precision denominator is 3 even when only one page is labeled: maximum Precision@3 is then 1/3.",
            "Span overlap counts source character positions, including whitespace; this differs from duplicate semantic information and from token counts.",
            "Query latency depends on shared machine load; no significance claim is supported by three repetitions.",
        ],
    }
    (RESULTS / "retrieval_audit.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"status": audit["status"], "rows": len(contexts), "identical_input_groups": same_groups, "duplicate_page_rows": len(duplicate_rows)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
