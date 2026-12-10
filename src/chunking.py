# -*- coding: utf-8 -*-
"""Ba chiến lược Chunking theo nội dung thực hành buổi 4."""

import re
from typing import List, Dict

import numpy as np
from langchain_text_splitters import RecursiveCharacterTextSplitter

from .pdf_loader import section_for_position


def _make_chunk(chunk_id, text, page_item, strategy, start_char=None, end_char=None):
    chunk = {
        "chunk_id": int(chunk_id),
        "text": text.strip(),
        "source": page_item["source"],
        "page": int(page_item["page"]),
        "section": page_item.get("section", "Không xác định"),
        "strategy": strategy,
        "extraction_method": page_item.get("extraction_method", "text"),
    }
    for key in ("document_title", "course", "author", "year", "source_url"):
        if key in page_item:
            chunk[key] = page_item[key]
    if start_char is not None:
        chunk["start_char"] = int(start_char)
    if end_char is not None:
        chunk["end_char"] = int(end_char)
    return chunk


def fixed_size_chunking(
    pages: List[Dict],
    chunk_size: int = 500,
    overlap: int = 100,
) -> List[Dict]:
    """
    Fixed-size: cắt theo số ký tự.
    Công thức step = chunk_size - overlap.
    Cấu hình gốc trong code giảng viên: 500 ký tự, overlap 100, step 400.
    """
    if chunk_size <= 0:
        raise ValueError("chunk_size phải lớn hơn 0.")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap phải >= 0 và nhỏ hơn chunk_size.")

    chunks = []
    step = chunk_size - overlap

    for page_item in pages:
        text = page_item["text"]
        start = 0
        while start < len(text):
            end = min(start + chunk_size, len(text))
            chunk_text = text[start:end].strip()
            if chunk_text:
                section = section_for_position(page_item, start)
                item = dict(page_item)
                item["section"] = section
                chunks.append(
                    _make_chunk(
                        len(chunks), chunk_text, item, "fixed-size",
                        start_char=start, end_char=end
                    )
                )
            if end >= len(text):
                break
            start += step

    return chunks


def recursive_chunking(
    pages: List[Dict],
    chunk_size: int = 500,
    overlap: int = 100,
) -> List[Dict]:
    """
    Recursive: ưu tiên ranh giới tự nhiên theo thứ tự:
    đoạn -> dòng -> câu -> khoảng trắng -> ký tự.
    """
    if chunk_size <= 0:
        raise ValueError("chunk_size phải lớn hơn 0.")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap phải >= 0 và nhỏ hơn chunk_size.")

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=overlap,
        length_function=len,
        separators=["\n\n", "\n", ". ", " ", ""],
        keep_separator=True,
    )

    chunks = []
    for page_item in pages:
        text = page_item["text"]
        page_chunks = splitter.split_text(text)
        search_from = 0

        for chunk_text in page_chunks:
            chunk_text = chunk_text.strip()
            if not chunk_text:
                continue

            position = text.find(chunk_text, max(0, search_from))
            if position < 0:
                position = text.find(chunk_text)
            if position < 0:
                position = search_from

            section = section_for_position(page_item, position)
            item = dict(page_item)
            item["section"] = section
            chunks.append(
                _make_chunk(
                    len(chunks), chunk_text, item, "recursive",
                    start_char=position,
                    end_char=position + len(chunk_text)
                )
            )
            search_from = max(position + len(chunk_text) - overlap, position + 1)

    return chunks


def split_sentences(text: str) -> List[str]:
    """Tách câu cơ bản theo dấu chấm, hỏi, cảm thán như notebook buổi 4."""
    text = re.sub(r"\s+", " ", text).strip()
    sentences = re.split(r"(?<=[.!?])\s+", text)
    return [s.strip() for s in sentences if s.strip()]


def _sentence_spans(text: str, max_chars: int, splitter):
    """Normalize sentence text while retaining offsets into the original page."""
    words = list(re.finditer(r"\S+", text))
    normalized_parts = []
    offsets = []
    for word in words:
        if normalized_parts:
            normalized_parts.append(" ")
            offsets.append(word.start())
        value = word.group()
        normalized_parts.append(value)
        offsets.extend(range(word.start(), word.end()))
    normalized = "".join(normalized_parts)
    spans = []
    for sentence_match in re.finditer(r".+?(?:(?<=[.!?])\s+|$)", normalized):
        sentence = sentence_match.group().strip()
        if not sentence:
            continue
        parts = splitter.split_text(sentence) if len(sentence) > max_chars else [sentence]
        search_from = 0
        for part in parts:
            part = part.strip()
            if not part:
                continue
            local_start = sentence.find(part, search_from)
            if local_start < 0:
                raise ValueError("Không xác định được vị trí câu sau khi chia đoạn.")
            start = sentence_match.start() + local_start
            end = start + len(part)
            spans.append((part, offsets[start], offsets[end - 1] + 1))
            search_from = local_start + len(part)
    return spans


def semantic_chunking(
    pages: List[Dict],
    model,
    breakpoint_percentile: int = 80,
    min_chars: int = 250,
    max_chars: int = 900,
) -> List[Dict]:
    """
    Semantic: embedding từng câu, tính cosine distance giữa hai câu liên tiếp.
    Khi distance vượt percentile threshold thì mở chunk mới nếu đạt điều kiện.
    Giữ metadata page bằng cách xử lý riêng từng trang.
    """
    if not 1 <= breakpoint_percentile <= 99:
        raise ValueError("breakpoint_percentile phải nằm trong khoảng 1–99.")
    if min_chars <= 0 or max_chars < min_chars:
        raise ValueError("Cần min_chars > 0 và max_chars >= min_chars.")

    chunks = []
    long_splitter = RecursiveCharacterTextSplitter(
        chunk_size=max_chars,
        chunk_overlap=0,
        length_function=len,
        separators=["\n\n", "\n", ". ", " ", ""],
        keep_separator=True,
    )

    for page_item in pages:
        spans = _sentence_spans(page_item["text"], max_chars, long_splitter)
        if not spans:
            continue
        sentences = [span[0] for span in spans]

        def append_span(first, last):
            start_char, end_char = spans[first][1], spans[last][2]
            item = dict(page_item)
            item["section"] = section_for_position(page_item, start_char)
            chunks.append(_make_chunk(
                len(chunks), " ".join(sentences[first:last + 1]), item, "semantic",
                start_char=start_char, end_char=end_char,
            ))

        if len(sentences) == 1:
            append_span(0, 0)
            continue

        embeddings = model.encode(
            sentences,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        ).astype("float32")

        # Embedding đã normalize nên dot product tương đương cosine similarity.
        similarities = np.sum(embeddings[:-1] * embeddings[1:], axis=1)
        distances = 1.0 - similarities
        threshold = float(np.percentile(distances, breakpoint_percentile))

        current_sentences = [sentences[0]]
        first_sentence = 0

        for i, next_sentence in enumerate(sentences[1:]):
            current_text = " ".join(current_sentences)
            candidate_text = current_text + " " + next_sentence

            topic_changed = (
                float(distances[i]) > threshold
                and len(current_text) >= min_chars
            )
            chunk_too_long = len(candidate_text) > max_chars

            if topic_changed or chunk_too_long:
                if current_text.strip():
                    append_span(first_sentence, i)
                current_sentences = [next_sentence]
                first_sentence = i + 1
            else:
                current_sentences.append(next_sentence)

        final_text = " ".join(current_sentences).strip()
        if final_text:
            append_span(first_sentence, len(sentences) - 1)

    return chunks



def page_based_chunking(pages: List[Dict]) -> List[Dict]:
    """Page-based: mỗi trang PDF là một chunk, không chia nhỏ và không ghép trang.

    Giữ source/page; nếu một trang có nhiều heading thì lưu tất cả trong section.
    Đây là phương án thực nghiệm bổ sung, không thay thế ba cách trong notebook Buổi 4.
    """
    chunks = []

    for page_item in pages:
        text = (page_item.get("text") or "").strip()
        if not text:
            continue

        section_names = []
        markers = page_item.get("section_markers", [])
        initial_section = str(page_item.get("initial_section", "")).strip()
        # A page can continue the preceding section before its first new heading.
        # Slides have their own title at offset zero and must not inherit titles.
        if (not page_item.get("is_slide", False) and markers
                and markers[0]["start_char"] > 0
                and initial_section and initial_section != "Không xác định"):
            section_names.append(initial_section)
        for marker in markers:
            name = str(marker.get("section", "")).strip()
            if name and name not in section_names:
                section_names.append(name)

        if not section_names:
            fallback = str(page_item.get("section", "Không xác định")).strip()
            section_names = [fallback or "Không xác định"]

        item = dict(page_item)
        item["section"] = " | ".join(section_names)
        chunks.append(
            _make_chunk(
                len(chunks), text, item, "page-based",
                start_char=0, end_char=len(text)
            )
        )

    return chunks

def chunk_statistics(strategy_name: str, chunks: List[Dict]) -> Dict:
    lengths = [len(chunk["text"]) for chunk in chunks]
    if not lengths:
        return {
            "Strategy": strategy_name, "Number of chunks": 0,
            "Minimum length": 0, "Average length": 0,
            "Median length": 0, "Maximum length": 0,
        }
    return {
        "Strategy": strategy_name,
        "Number of chunks": len(chunks),
        "Minimum length": int(np.min(lengths)),
        "Average length": round(float(np.mean(lengths)), 2),
        "Median length": round(float(np.median(lengths)), 2),
        "Maximum length": int(np.max(lengths)),
    }
