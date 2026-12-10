# -*- coding: utf-8 -*-
"""BM25, FAISS Semantic Search và Hybrid Search bằng RRF."""

import re
import numpy as np
import faiss
from rank_bm25 import BM25Okapi


def tokenize(text: str):
    """Tách từ đơn giản theo Unicode, giữ nguyên dấu tiếng Việt."""
    return re.findall(r"\w+", text.lower(), flags=re.UNICODE)


def build_search_resources(chunks, model, batch_size=32, progress_callback=None):
    """
    BM25 và FAISS dùng đúng cùng một danh sách chunks.
    Vị trí phần tử trong danh sách là document index chung cho cả hai bộ tìm kiếm.
    """
    if not chunks:
        raise ValueError("Không có chunk để tạo chỉ mục.")
    chunk_ids = [chunk["chunk_id"] for chunk in chunks]
    if len(set(chunk_ids)) != len(chunk_ids):
        raise ValueError("chunk_id phải duy nhất trong mỗi phương án chia đoạn.")

    texts = [chunk["text"] for chunk in chunks]
    tokenized_corpus = [tokenize(text) for text in texts]
    if not any(tokenized_corpus):
        raise ValueError("Các chunk không chứa từ để xây dựng BM25.")
    bm25 = BM25Okapi(tokenized_corpus)

    if batch_size < 1:
        raise ValueError("batch_size phải lớn hơn 0.")
    faiss_index = None
    for start in range(0, len(texts), batch_size):
        embeddings = model.encode(
            texts[start:start + batch_size],
            batch_size=batch_size,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        ).astype("float32", copy=False)
        if faiss_index is None:
            faiss_index = faiss.IndexFlatIP(embeddings.shape[1])
        faiss_index.add(embeddings)
        if progress_callback:
            progress_callback(min(start + batch_size, len(texts)), len(texts))

    return {
        "chunks": chunks,
        "bm25": bm25,
        "faiss_index": faiss_index,
    }


def keyword_search(query, resources, k=8):
    if k < 1:
        raise ValueError("k phải lớn hơn 0.")
    query_tokens = tokenize(query)
    if not query_tokens:
        return []
    bm25 = resources["bm25"]
    scores = bm25.get_scores(query_tokens)
    # Không đưa các đoạn hoàn toàn không khớp từ khóa vào RRF với thứ hạng tùy ý.
    # BM25 có thể âm khi từ rất phổ biến, vì vậy không lọc đơn giản score > 0.
    candidates = [
        idx for idx, terms in enumerate(bm25.doc_freqs)
        if any(token in terms for token in query_tokens)
    ]
    indices = sorted(candidates, key=lambda idx: (-scores[idx], idx))[:k]
    return [(int(idx), float(scores[idx])) for idx in indices]


def semantic_search(query, resources, model, k=8):
    if k < 1:
        raise ValueError("k phải lớn hơn 0.")
    query_embedding = model.encode(
        [query],
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False,
    ).astype("float32")

    k = min(k, resources["faiss_index"].ntotal)
    scores, indices = resources["faiss_index"].search(query_embedding, k)
    return [
        (int(idx), float(score))
        for idx, score in zip(indices[0], scores[0])
        if idx >= 0
    ]


def reciprocal_rank_fusion(result_lists, rrf_k=60):
    """RRF(d) = tổng 1 / (k + rank(d)) trên các danh sách kết quả."""
    fused_scores = {}
    if rrf_k < 0:
        raise ValueError("rrf_k phải không âm.")
    for results in result_lists:
        seen = set()
        for rank, (chunk_index, _original_score) in enumerate(results, start=1):
            if chunk_index in seen:
                continue
            seen.add(chunk_index)
            fused_scores[chunk_index] = fused_scores.get(chunk_index, 0.0) + (
                1.0 / (rrf_k + rank)
            )
    return sorted(
        fused_scores.items(),
        key=lambda item: (-item[1], item[0]),
    )


def hybrid_search(query, resources, model, k=3, candidate_k=8, rrf_k=60):
    keyword_results = keyword_search(query, resources, k=candidate_k)
    semantic_results = semantic_search(
        query, resources, model, k=candidate_k
    )
    fused_results = reciprocal_rank_fusion(
        [keyword_results, semantic_results],
        rrf_k=rrf_k,
    )
    return fused_results[:k]


def search(query, resources, model, method="Hybrid Search", k=3, candidate_k=8):
    method = method.lower()
    if method in ("hybrid search", "hybrid"):
        return hybrid_search(
            query, resources, model, k=k, candidate_k=candidate_k
        )
    if method in ("semantic search", "semantic"):
        return semantic_search(query, resources, model, k=k)
    if method in ("keyword search", "keyword", "bm25"):
        return keyword_search(query, resources, k=k)
    raise ValueError(f"Phương pháp tìm kiếm không hỗ trợ: {method}")


def build_context(results, resources):
    """Tạo context có source, page, section và chunk_id để LLM trích dẫn."""
    context_parts = []
    chunks = resources["chunks"]

    for rank, (chunk_index, score) in enumerate(results, start=1):
        chunk = chunks[chunk_index]
        context_parts.append(
            f"[Rank: {rank} | Source: {chunk['source']} | "
            f"Page: {chunk['page']} | Section: {chunk.get('section', 'Không xác định')} | "
            f"Chunk ID: {chunk['chunk_id']} | Score: {score:.6f}]\n"
            f"{chunk['text']}"
        )

    return "\n\n".join(context_parts)
