# -*- coding: utf-8 -*-
"""Đánh giá Retrieval ở mức source-page theo ground truth trong CSV."""

import json
import math
import os
import statistics
import time
import pandas as pd

from .retrieval import search, build_context


def _ground_truth_set(raw_value):
    items = json.loads(raw_value) if isinstance(raw_value, str) else raw_value
    if not isinstance(items, list) or not items:
        raise ValueError("ground_truth_pages phải là mảng JSON không rỗng.")
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("Mỗi ground truth phải là object có source và page.")
        page = item.get("page", 0)
        if isinstance(page, bool) or int(page) != float(page) or int(page) < 1 or not str(item.get("source", "")).strip():
            raise ValueError("Mỗi nhãn cần source và page >= 1.")
    return {
        (os.path.basename(item["source"]).lower(), int(item["page"]))
        for item in items
    }


def _page_key(chunk):
    return (os.path.basename(chunk["source"]).lower(), int(chunk["page"]))


def validate_questions(questions_df, resources_by_strategy=None):
    """Validate the uploaded CSV without changing it; raise an actionable ValueError."""
    required = {"query_id", "query_type", "query", "ground_truth_pages"}
    missing = required - set(questions_df.columns)
    if missing:
        raise ValueError(f"CSV thiếu cột bắt buộc: {', '.join(sorted(missing))}.")
    if questions_df.empty:
        raise ValueError("Bộ câu hỏi đánh giá rỗng.")
    ids = questions_df["query_id"].fillna("").astype(str).str.strip()
    if ids.eq("").any() or ids.duplicated().any():
        raise ValueError("query_id phải khác rỗng và duy nhất trong bộ câu hỏi.")
    available_by_strategy = {
        name: {_page_key(chunk) for chunk in resources["chunks"]}
        for name, resources in (resources_by_strategy or {}).items()
    }
    for _, row in questions_df.iterrows():
        query_id = str(row["query_id"])
        if pd.isna(row["query"]) or not str(row["query"]).strip():
            raise ValueError(f"{query_id}: câu hỏi không được rỗng.")
        if row["query_type"] not in {"Keyword", "Semantic", "Multi-information"}:
            raise ValueError(f"{query_id}: query_type phải là Keyword, Semantic hoặc Multi-information.")
        try:
            ground_truth = _ground_truth_set(row["ground_truth_pages"])
        except (ValueError, TypeError, KeyError, AttributeError, OverflowError) as exc:
            raise ValueError(f"{query_id}: ground_truth_pages không hợp lệ ({exc}).") from exc
        for name, available in available_by_strategy.items():
            absent = ground_truth - available
            if absent:
                raise ValueError(f"{query_id}: ground truth không có trong chỉ mục {name}: {sorted(absent)}.")


def page_level_metrics(results, chunks, ground_truth, k=3):
    """
    Ground truth được gán theo source + PDF page.
    Chỉ xét đúng k CHUNK đầu mà hệ thống đưa vào context; không lấy thêm
    kết quả để bù trang trùng. Mỗi trang chỉ nhận relevance ở lần xuất hiện
    đầu tiên, nhưng giữ nguyên thứ hạng chunk để không nâng MRR/nDCG.
    Precision là số trang liên quan duy nhất / k (cách tính bảo thủ).
    MRR là alias tương thích giao diện của MRR@k, không phải MRR toàn bảng.
    """
    if k < 1:
        raise ValueError("k phải lớn hơn 0.")
    retrieved_pages = set()
    relevance = []
    first_relevant_rank = None

    for rank, (chunk_index, _score) in enumerate(results[:k], start=1):
        key = _page_key(chunks[chunk_index])
        relevant = key in ground_truth and key not in retrieved_pages
        relevance.append(int(relevant))
        retrieved_pages.add(key)
        if relevant and first_relevant_rank is None:
            first_relevant_rank = rank

    relevant_found = sum(relevance)

    precision = relevant_found / k
    recall = relevant_found / len(ground_truth) if ground_truth else 0.0
    hit = 1.0 if relevant_found else 0.0
    mrr = 1.0 / first_relevant_rank if first_relevant_rank else 0.0

    dcg = 0.0
    for rank, relevant in enumerate(relevance, start=1):
        if relevant:
            dcg += 1.0 / math.log2(rank + 1)

    ideal_relevant = min(k, len(ground_truth))
    idcg = sum(
        1.0 / math.log2(rank + 1)
        for rank in range(1, ideal_relevant + 1)
    )
    ndcg = dcg / idcg if idcg else 0.0

    return {
        f"Precision@{k}": precision,
        f"Recall@{k}": recall,
        f"Hit@{k}": hit,
        "MRR": mrr,
        f"MRR@{k}": mrr,
        f"nDCG@{k}": ndcg,
    }


def run_evaluation(
    resources_by_strategy,
    model,
    questions_df,
    method="Hybrid Search",
    k=3,
    candidate_k=8,
    repeats=1,
    include_details=False,
):
    validate_questions(questions_df, resources_by_strategy)
    if repeats < 1:
        raise ValueError("repeats phải lớn hơn 0.")
    rows = []

    for strategy_name, resources in resources_by_strategy.items():
        chunks = resources["chunks"]

        for _, row in questions_df.iterrows():
            query = str(row["query"])
            ground_truth = _ground_truth_set(row["ground_truth_pages"])

            if not query.strip() or query == "nan":
                raise ValueError("Câu hỏi đánh giá không được rỗng.")
            available_pages = {_page_key(chunk) for chunk in chunks}
            absent = ground_truth - available_pages
            if absent:
                raise ValueError(f"Ground truth không có trong corpus/chỉ mục: {sorted(absent)}.")

            timings = []
            for _ in range(repeats):
                start = time.perf_counter()
                results = search(
                    query, resources, model,
                    method=method, k=k, candidate_k=candidate_k
                )
                timings.append((time.perf_counter() - start) * 1000)
            elapsed_ms = statistics.median(timings)

            metrics = page_level_metrics(
                results, chunks, ground_truth, k=k
            )
            context = build_context(results, resources)

            record = {
                "strategy": strategy_name,
                "method": method,
                "query_id": row.get("query_id", ""),
                "query_type": row.get("query_type", ""),
                "query": query,
                **metrics,
                "retrieval_time_ms": round(elapsed_ms, 2),
                "retrieval_time_min_ms": round(min(timings), 2),
                "timing_repeats": repeats,
                "context_chars": len(context),
                "retrieved_unique_pages": len({_page_key(chunks[idx]) for idx, _ in results}),
                "ground_truth_pages": row["ground_truth_pages"],
                "retrieved_pages": "; ".join(
                    f"{chunks[idx]['source']} p.{chunks[idx]['page']}"
                    for idx, _ in results
                ),
            }
            if include_details:
                record["context"] = context
                record["retrieved_chunks"] = [
                    {"rank": rank, "score": float(score), **chunks[idx]}
                    for rank, (idx, score) in enumerate(results, start=1)
                ]
            rows.append(record)

    return pd.DataFrame(rows)
