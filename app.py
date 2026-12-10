# -*- coding: utf-8 -*-
"""Learning Document QA Assistant – Project 1."""

import os
import json
import sys
import time
from pathlib import Path
from typing import TypedDict

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from src.pdf_loader import extract_pdf_pages_from_bytes
from src.chunking import (
    fixed_size_chunking,
    recursive_chunking,
    semantic_chunking,
    page_based_chunking,
    chunk_statistics,
)
from src.retrieval import build_search_resources, search, build_context
from src.rag import generate_answer, describe_gemini_error, DEFAULT_GEMINI_MODEL
from src.evaluation import run_evaluation, validate_questions
from src.ui import apply_theme, render_header, render_welcome

load_dotenv()
ROOT = Path(__file__).resolve().parent


class SampleCorpus(TypedDict):
    label: str
    directory: Path
    questions: Path


SAMPLE_CORPORA: dict[str, SampleCorpus] = {
    "svd": {
        "label": "SVD — 3 bài giảng do bạn cung cấp",
        "directory": ROOT / "data" / "svd_corpus",
        "questions": ROOT / "evaluation" / "svd" / "questions.csv",
    },
    "course": {
        "label": "Học phần — Hybrid Search và Chunking",
        "directory": ROOT / "data" / "sample_corpus",
        "questions": ROOT / "evaluation" / "questions.csv",
    },
}
EMBEDDING_MODEL_NAME = os.getenv(
    "EMBEDDING_MODEL", "distiluse-base-multilingual-cased-v2"
)


@st.cache_resource(show_spinner=False)
def load_embedding_model(model_name):
    from sentence_transformers import SentenceTransformer
    try:
        return SentenceTransformer(model_name, local_files_only=True)
    except OSError:
        return SentenceTransformer(model_name)


def sample_files(corpus_dir):
    files = []
    for path in sorted(corpus_dir.glob("*.pdf")):
        files.append((path.name, path.read_bytes()))
    return files


def sample_metadata(corpus_dir):
    manifest = corpus_dir / "MANIFEST.json"
    if not manifest.exists():
        return {}
    return {
        item["file"]: item
        for item in json.loads(manifest.read_text(encoding="utf-8"))
    }


def build_indexes(files, model, selected_strategies, percentile, min_chars, max_chars, ocr_enabled, progress=None, document_metadata=None):
    all_pages = []
    warnings = []
    pdf_summary = []

    if min_chars > max_chars:
        raise ValueError("Độ dài tối thiểu phải nhỏ hơn hoặc bằng độ dài tối đa.")
    for file_number, (name, data) in enumerate(files):
        if progress:
            progress(0.35 * file_number / len(files), f"Đọc tài liệu {file_number + 1}/{len(files)}: {name}")
        pages, page_warnings, total_pages = extract_pdf_pages_from_bytes(
            data, name, ocr_enabled=ocr_enabled,
            document_metadata=(document_metadata or {}).get(name),
        )
        all_pages.extend(pages)
        warnings.extend(page_warnings)
        pdf_summary.append({
            "Tài liệu": name,
            "Số trang PDF": total_pages,
            "Trang trích xuất được": len(pages),
            "Trang đủ văn bản (ước lượng)": sum(
                not page.get("needs_ocr", False) for page in pages
            ),
            "Số trang dùng OCR": sum(
                1 for page in pages if page["extraction_method"] == "OCR"
            ),
        })

    if not all_pages:
        raise ValueError("Không trích xuất được văn bản từ các PDF đã chọn.")

    # Baseline bám sát code thực hành Buổi 4.
    factories = {
        "Fixed-size (500/100)": lambda: fixed_size_chunking(
            all_pages, chunk_size=500, overlap=100
        ),
        "Recursive (500/100)": lambda: recursive_chunking(
            all_pages, chunk_size=500, overlap=100
        ),
        "Semantic (tùy chỉnh)": lambda: semantic_chunking(
            all_pages, model,
            breakpoint_percentile=percentile,
            min_chars=min_chars,
            max_chars=max_chars,
        ),
        "Page-based (1 trang/chunk)": lambda: page_based_chunking(all_pages),
        "Fixed-size (1000/200)": lambda: fixed_size_chunking(all_pages, chunk_size=1000, overlap=200),
        "Recursive (1000/200)": lambda: recursive_chunking(all_pages, chunk_size=1000, overlap=200),
    }

    resources = {}
    stats = []
    for number, name in enumerate(selected_strategies):
        if progress:
            progress(0.35 + 0.65 * number / len(selected_strategies), f"Chia đoạn: {name}")
        chunks = factories[name]()
        def update(done, total):
            if progress:
                progress(0.35 + 0.65 * (number + done / total) / len(selected_strategies), f"{name} · Embedding {done}/{total} đoạn")
        resources[name] = build_search_resources(chunks, model, progress_callback=update)
        stats.append(chunk_statistics(name, chunks))

    return all_pages, resources, pd.DataFrame(pdf_summary), pd.DataFrame(stats), warnings


st.set_page_config(
    page_title="Learning Document QA Assistant",
    page_icon="📚",
    layout="wide",
)

apply_theme()
render_header()

with st.sidebar:
    st.markdown('<div class="brand">◈ LearnLens</div>', unsafe_allow_html=True)
    st.caption("Trợ lý học tập từ tài liệu của bạn")
    st.divider()
    st.subheader("Thư viện tài liệu")
    uploaded_files = st.file_uploader(
        "Upload tài liệu PDF",
        type=["pdf"],
        accept_multiple_files=True,
        help="Có thể upload nhiều PDF. Ứng dụng giữ metadata theo từng trang."
    )
    use_sample = st.checkbox(
        "Sử dụng bộ tài liệu mẫu",
        value=not bool(uploaded_files),
    )
    available_corpora = [
        corpus_id for corpus_id, corpus in SAMPLE_CORPORA.items()
        if any(corpus["directory"].glob("*.pdf"))
    ]
    selected_corpus_id = st.selectbox(
        "Bộ tài liệu mẫu",
        available_corpora,
        format_func=lambda corpus_id: SAMPLE_CORPORA[corpus_id]["label"],
        disabled=not use_sample or bool(uploaded_files),
        key="sample_corpus_choice",
    )
    selected_corpus = SAMPLE_CORPORA.get(selected_corpus_id)
    if selected_corpus and use_sample and not uploaded_files:
        metadata = sample_metadata(selected_corpus["directory"])
        pdf_count = len(list(selected_corpus["directory"].glob("*.pdf")))
        page_count = sum(item.get("pages", 0) for item in metadata.values())
        st.caption(
            f"{pdf_count} PDF" + (f" · {page_count} trang PDF" if page_count else "")
            + ". Bộ câu hỏi đánh giá sẽ đi theo corpus được chuẩn bị."
        )
    ocr_enabled = st.checkbox(
        "Bật OCR cho PDF scan/slide",
        value=True,
        help="Cần cài Tesseract OCR và language data vie + eng."
    )

    st.divider()
    st.subheader("Chuẩn bị kiến thức")
    selected_strategies = st.multiselect(
        "Phương án chia đoạn",
        ["Fixed-size (500/100)", "Recursive (500/100)", "Semantic (tùy chỉnh)",
         "Page-based (1 trang/chunk)", "Fixed-size (1000/200)", "Recursive (1000/200)"],
        default=["Fixed-size (500/100)", "Recursive (500/100)"],
        help="Chọn ít nhất hai phương án để so sánh theo đề 1. Ít chỉ mục hơn giúp giảm RAM và thời gian chuẩn bị."
    )
    include_1000 = any("1000/200" in name for name in selected_strategies)

    with st.expander("Tinh chỉnh Semantic Chunking"):
      percentile = st.slider(
        "Breakpoint percentile", min_value=50, max_value=99, value=80
    )
      min_chars = st.number_input(
        "Minimum length", min_value=50, max_value=1000,
        value=250, step=50
    )
      max_chars = st.number_input(
        "Maximum length", min_value=250, max_value=2000,
        value=900, step=50
    )

    st.divider()
    st.subheader("Kết nối mô hình")
    st.text_input(
        "Embedding model",
        value=EMBEDDING_MODEL_NAME,
        disabled=True,
        help="Phiên bản v2 hỗ trợ tiếng Việt. Giữ nguyên mô hình giữa các cấu hình chunking trong cùng phép so sánh."
    )
    gemini_key = st.text_input(
        "Gemini API Key",
        value=os.getenv("GEMINI_API_KEY", ""),
        type="password",
        help="Không lưu API key vào source code."
    )
    gemini_model = st.text_input(
        "Gemini model",
        value=os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL),
    )

    build_button = st.button(
        "Chuẩn bị tài liệu →",
        type="primary",
        width="stretch",
        key="build_documents",
    )

if build_button:
    sample_mode = False
    input_metadata = {}
    input_corpus_id = None
    input_questions_path = None
    input_corpus_name = "PDF tự upload"
    if uploaded_files:
        input_files = [(f.name, f.getvalue()) for f in uploaded_files]
    elif use_sample and selected_corpus:
        input_files = sample_files(selected_corpus["directory"])
        sample_mode = True
        input_metadata = sample_metadata(selected_corpus["directory"])
        input_corpus_id = selected_corpus_id
        input_questions_path = selected_corpus["questions"]
        input_corpus_name = selected_corpus["label"]
    else:
        input_files = []

    if not selected_strategies:
        st.warning("Hãy chọn ít nhất một phương án chia đoạn.")
    elif len({name for name, _ in input_files}) != len(input_files):
        st.warning("Các PDF cần có tên khác nhau để phân biệt nguồn trích dẫn.")
    elif not input_files:
        st.warning("Hãy upload PDF hoặc chọn bộ tài liệu mẫu.")
    else:
        try:
            method_count = len(selected_strategies)
            progress_bar = st.progress(0.0, text="Đang tải mô hình embedding…")
            with st.spinner(f"Đang tải embedding model và xây dựng {method_count} bộ chỉ mục..."):
                model = load_embedding_model(EMBEDDING_MODEL_NAME)
                pages, resources, pdf_summary, stats, warnings = build_indexes(
                    input_files, model, selected_strategies,
                    int(percentile), int(min_chars), int(max_chars),
                    ocr_enabled, progress=lambda value, text: progress_bar.progress(value, text=text),
                    document_metadata=input_metadata,
                )
            st.session_state["model"] = model
            st.session_state["pages"] = pages
            st.session_state["resources"] = resources
            st.session_state["pdf_summary"] = pdf_summary
            st.session_state["chunk_stats"] = stats
            st.session_state["warnings"] = warnings
            st.session_state["is_sample_corpus"] = sample_mode
            st.session_state["sample_corpus_id"] = input_corpus_id
            st.session_state["sample_questions_path"] = (
                str(input_questions_path) if input_questions_path else None
            )
            st.session_state["corpus_name"] = input_corpus_name
            st.session_state["source_pdfs"] = dict(input_files)
            st.session_state.pop("qa_result", None)
            st.session_state.pop("evaluation_result", None)
            st.session_state.pop("answer_reviews", None)
            st.session_state.pop("comparison_result", None)
            st.session_state["config"] = {
                "corpus": st.session_state["corpus_name"],
                "sample_corpus_id": st.session_state["sample_corpus_id"],
                "evaluation_questions": str(input_questions_path.relative_to(ROOT))
                if input_questions_path else "CSV Ground Truth do người dùng cung cấp",
                "baseline_fixed_recursive": "500 chars / overlap 100 / step 400 (if selected)",
                "additional_fixed_recursive": (
                    "1000 chars / overlap 200 / step 800" if include_1000 else "Disabled"
                ),
                "page_based": "1 PDF page = 1 chunk; no cross-page merge (if selected)",
                "semantic": {
                    "breakpoint_percentile": int(percentile),
                    "min_chars": int(min_chars),
                    "max_chars": int(max_chars),
                },
                "embedding_model": EMBEDDING_MODEL_NAME,
                "embedding_max_input_tokens": model.max_seq_length,
                "embedding_dimension": model.get_sentence_embedding_dimension(),
                "selected_strategies": selected_strategies,
            }
            progress_bar.empty()
            st.success(f"Đã xây dựng xong {len(resources)} bộ chỉ mục Chunking.")
        except Exception as exc:
            st.exception(exc)

if "resources" not in st.session_state:
    render_welcome()
    st.stop()

resources = st.session_state["resources"]
model = st.session_state["model"]
loaded_corpus_id = st.session_state.get("sample_corpus_id")
if st.session_state.get("corpus_name"):
    st.caption(f"Corpus đang nạp: {st.session_state['corpus_name']}")

summary = st.session_state["pdf_summary"]
cols = st.columns(4)
cols[0].metric("Tài liệu", len(summary))
cols[1].metric("Trang đã đọc", int(summary["Trang trích xuất được"].sum()))
cols[2].metric("Phương án chia đoạn", len(resources))
cols[3].metric("Tổng đoạn đã lập chỉ mục", sum(len(r["chunks"]) for r in resources.values()))
st.write("")
content_pages = int(summary.get("Trang đủ văn bản (ước lượng)", summary["Trang trích xuất được"]).sum())
if len(summary) < 2 or content_pages < 30:
    st.info(
        f"Bộ hiện tại có {len(summary)} PDF và {content_pages} trang đạt ngưỡng văn bản. "
        "Đề 1 yêu cầu ít nhất 2 PDF, tổng nội dung khoảng 30 trang trở lên. "
        "Ngưỡng 150 ký tự không khoảng trắng chỉ giúp phát hiện trang cần kiểm tra OCR; "
        "hãy xác minh trang gốc để xác nhận số trang nội dung."
    )
if len(resources) < 2:
    st.info("Chọn ít nhất hai phương án chia đoạn khi chuẩn bị tài liệu để thực hiện phần so sánh của đề 1.")

tab_qa, tab_compare, tab_eval, tab_data = st.tabs([
    "💬 Hỏi đáp",
    "🧩 So sánh Chunking",
    "📊 Đánh giá Retrieval",
    "📁 Dữ liệu & cấu hình",
])

with tab_qa:
    st.subheader("Đặt câu hỏi trên tài liệu")
    col1, col2, col3 = st.columns([2, 1, 1])
    with col1:
        question = st.text_input(
            "Câu hỏi",
            placeholder="Ví dụ: Phân tích SVD biểu diễn ma trận A như thế nào?"
            if loaded_corpus_id == "svd"
            else "Ví dụ: Hybrid Search kết hợp BM25 và FAISS như thế nào?"
        )
    with col2:
        strategy = st.selectbox(
            "Chunking strategy",
            list(resources.keys())
        )
    with col3:
        method = st.selectbox(
            "Retrieval method",
            ["Hybrid Search", "Semantic Search", "Keyword Search"]
        )

    top_k = st.slider("Số chunk đưa vào context (Top-K)", 1, 8, 3)

    if st.button("Tìm kiếm và tạo câu trả lời", type="primary", key="ask_button"):
        if not question.strip():
            st.warning("Hãy nhập câu hỏi.")
        else:
            selected_resources = resources[strategy]
            start = time.perf_counter()
            results = search(
                question, selected_resources, model,
                method=method, k=top_k, candidate_k=8
            )
            retrieval_ms = (time.perf_counter() - start) * 1000
            context = build_context(results, selected_resources)

            answer = ""
            answer_error = ""
            if gemini_key:
                try:
                    with st.spinner("Gemini đang tạo câu trả lời từ context..."):
                        answer = generate_answer(
                            question, context,
                            api_key=gemini_key,
                            model_name=gemini_model,
                        )
                except Exception as exc:
                    answer_error = describe_gemini_error(exc)
            else:
                answer_error = "Chưa nhập Gemini API Key. Bạn có thể kiểm tra các đoạn truy xuất bên dưới."
            st.session_state["qa_result"] = {
                "question": question, "answer": answer, "error": answer_error,
                "strategy": strategy, "method": method, "results": results,
                "retrieval_ms": retrieval_ms,
            }

    if "qa_result" in st.session_state:
        saved = st.session_state["qa_result"]
        st.markdown("### Kết quả trả lời")
        st.write(f"**Câu hỏi:** {saved['question']}")
        if saved["answer"]:
            st.markdown(saved["answer"])
        if saved["error"]:
            st.info(saved["error"])
        st.caption(f"Truy xuất: {saved['retrieval_ms']:.2f} ms · {saved['strategy']} · {saved['method']}")
        st.markdown("### Các đoạn tài liệu liên quan")
        for rank, (chunk_index, score) in enumerate(saved["results"], start=1):
            chunk = resources[saved["strategy"]]["chunks"][chunk_index]
            with st.expander(f"{rank:02d} · {chunk['source']} · Trang {chunk['page']} · Điểm {score:.5f}"):
                st.write(f"**Chương / mục:** {chunk.get('section', 'Không xác định')}")
                st.caption(f"Chunk {chunk['chunk_id']} · {len(chunk['text'])} ký tự")
                st.write(chunk["text"])
        if saved["answer"]:
            with st.expander("Đánh giá câu trả lời để làm báo cáo"):
                st.caption("Đọc câu trả lời, context và trang PDF gốc trước khi chấm. Điểm 1: rất kém; 3: đạt một phần; 5: đạt tốt.")
                review_columns = st.columns(4)
                review_values = {}
                for review_col, field, label in zip(
                    review_columns,
                    ["correctness_1to5", "completeness_1to5", "groundedness_1to5", "citation_accuracy_1to5"],
                    ["Tính đúng", "Đầy đủ", "Bám nguồn", "Citation chính xác"],
                ):
                    review_values[field] = review_col.number_input(label, 1, 5, 3, key="review_" + field)
                review_note = st.text_area("Nhận xét và bằng chứng", key="answer_review_note")
                if st.button("Lưu điểm đánh giá trong phiên", key="save_answer_review"):
                    review = {
                        "query": saved["question"], "strategy": saved["strategy"],
                        "method": saved["method"], "answer": saved["answer"],
                        **review_values, "notes": review_note,
                    }
                    st.session_state.setdefault("answer_reviews", []).append(review)
                    st.success("Đã lưu đánh giá.")
                if st.session_state.get("answer_reviews"):
                    st.download_button(
                        "Tải điểm chất lượng câu trả lời CSV",
                        pd.DataFrame(st.session_state["answer_reviews"]).to_csv(index=False).encode("utf-8-sig"),
                        "answer_quality_reviews.csv", "text/csv", key="download_answer_reviews",
                    )

with tab_compare:
    st.subheader("So sánh các phương án Chunking trên cùng một câu hỏi")
    compare_question = st.text_input(
        "Câu hỏi dùng để so sánh",
        placeholder="Ví dụ: Ma trận trực giao liên quan đến hệ trực chuẩn như thế nào?"
        if loaded_corpus_id == "svd"
        else "Ví dụ: Vì sao cần Chunking trong hệ thống RAG?",
        key="compare_question"
    )
    compare_k = st.slider("Top-K để so sánh", 1, 5, 3, key="compare_k")

    if st.button("Chạy tất cả phương án", key="compare_button"):
        if not compare_question.strip():
            st.warning("Hãy nhập câu hỏi.")
        else:
            comparison_rows = []
            for strategy_name, strategy_resources in resources.items():
                start = time.perf_counter()
                results = search(
                    compare_question, strategy_resources, model,
                    method="Hybrid Search", k=compare_k, candidate_k=8
                )
                elapsed = (time.perf_counter() - start) * 1000
                for rank, (idx, score) in enumerate(results, start=1):
                    chunk = strategy_resources["chunks"][idx]
                    comparison_rows.append({
                        "Strategy": strategy_name,
                        "Rank": rank,
                        "Chunk ID": chunk["chunk_id"],
                        "Source": chunk["source"],
                        "Page": chunk["page"],
                        "Section": chunk.get("section", ""),
                        "RRF score": round(score, 6),
                        "Length (chars)": len(chunk["text"]),
                        "Retrieval time (ms)": round(elapsed, 2),
                        "Text preview": chunk["text"][:300].replace("\n", " "),
                    })
            st.session_state["comparison_result"] = pd.DataFrame(comparison_rows)
    if "comparison_result" in st.session_state:
            st.dataframe(
                st.session_state["comparison_result"],
                width="stretch",
                hide_index=True
            )
            st.caption(
                "So sánh trên cùng câu hỏi, cùng embedding model, cùng BM25/FAISS Top-8, "
                "RRF k=60 và cùng Top-K."
            )
            st.download_button(
                "Tải bảng so sánh CSV",
                st.session_state["comparison_result"].to_csv(index=False).encode("utf-8-sig"),
                "chunking_comparison.csv", "text/csv", key="download_comparison",
            )

with tab_eval:
    st.subheader("Đánh giá Retrieval bằng Ground Truth")
    st.write(
        "Bộ câu hỏi mẫu có 15 câu: 5 Keyword, 5 Semantic và 5 Multi-information. "
        "Ground Truth được gán theo tên tài liệu và số trang PDF. Mọi phương án Chunking "
        "đều được đánh giá trên cùng bộ câu hỏi và cùng cách tính metrics theo source/page."
    )

    if st.session_state.get("is_sample_corpus", False):
        questions_path = Path(st.session_state.get("sample_questions_path")
                              or SAMPLE_CORPORA["course"]["questions"])
        st.caption(f"Bộ câu hỏi đi kèm corpus đang nạp: {questions_path.relative_to(ROOT)}")
        eval_file = st.file_uploader(
            "Tùy chọn: thay bộ câu hỏi bằng CSV khác",
            type=["csv"],
            key=f"eval_upload_{loaded_corpus_id or 'course'}"
        )
        if eval_file:
            try:
                questions_df = pd.read_csv(eval_file)
            except (ValueError, pd.errors.ParserError, UnicodeError) as exc:
                st.error(f"Không đọc được CSV: {exc}")
                questions_df = None
        else:
            try:
                questions_df = pd.read_csv(questions_path)
            except (OSError, ValueError, pd.errors.ParserError, UnicodeError) as exc:
                st.error(f"Không đọc được bộ câu hỏi của corpus đang nạp: {exc}")
                questions_df = None
    else:
        eval_file = st.file_uploader(
            "Upload evaluation/questions.csv của bộ tài liệu hiện tại",
            type=["csv"],
            key="custom_eval_upload"
        )
        if not eval_file:
            st.warning(
                "Bạn đang dùng PDF tự upload. Ground Truth mẫu chỉ phù hợp với bộ tài liệu mẫu. "
                "Hãy upload CSV đã gán source/page cho corpus hiện tại."
            )
            questions_df = None
        else:
            try:
                questions_df = pd.read_csv(eval_file)
            except (ValueError, pd.errors.ParserError, UnicodeError) as exc:
                st.error(f"Không đọc được CSV: {exc}")
                questions_df = None

    if questions_df is not None:
        try:
            validate_questions(questions_df, resources)
        except ValueError as exc:
            st.error(f"Bộ câu hỏi chưa hợp lệ: {exc}")
            questions_df = None

    if questions_df is not None:
        st.dataframe(
            questions_df[["query_id", "query_type", "query"]],
            width="stretch",
            hide_index=True
        )
        eval_method = st.selectbox(
            "Phương pháp Retrieval để đánh giá",
            ["Hybrid Search", "Semantic Search", "Keyword Search"],
            key="eval_method"
        )
        if st.button("Chạy đánh giá Precision@3 / Recall@3", type="primary"):
            try:
                with st.spinner("Đang chạy toàn bộ câu hỏi trên các phương án Chunking..."):
                    result_df = run_evaluation(
                        resources, model, questions_df,
                        method=eval_method, k=3, candidate_k=8
                    )
                st.session_state["evaluation_result"] = result_df
                st.success("Đã hoàn thành đánh giá.")
            except Exception as exc:
                st.exception(exc)

    if "evaluation_result" in st.session_state:
        result_df = st.session_state["evaluation_result"]
        st.caption(
            "Metrics xét đúng 3 chunk đầu, đối chiếu nhãn source + trang PDF. "
            "Mỗi trang chỉ được ghi nhận liên quan một lần; chunk trùng trang vẫn chiếm vị trí. "
            "MRR trong bảng là MRR@3. Precision@3 chia cho 3 kể cả khi tìm được ít hơn 3 chunk."
        )
        summary = (
            result_df.groupby("strategy")[
                ["Precision@3", "Recall@3", "Hit@3", "MRR", "nDCG@3", "retrieval_time_ms"]
            ]
            .mean()
            .reset_index()
        )
        st.markdown("### Kết quả trung bình theo chiến lược")
        st.dataframe(summary, width="stretch", hide_index=True)
        st.bar_chart(
            summary.set_index("strategy")[["Precision@3", "Recall@3"]]
        )
        st.markdown("### Kết quả từng câu hỏi")
        st.dataframe(result_df, width="stretch", hide_index=True)
        st.download_button(
            "Tải kết quả đánh giá CSV",
            data=result_df.to_csv(index=False).encode("utf-8-sig"),
            file_name="retrieval_evaluation_results.csv",
            mime="text/csv",
        )

with tab_data:
    st.subheader("Tài liệu đã nạp")
    st.dataframe(
        st.session_state["pdf_summary"],
        width="stretch",
        hide_index=True
    )
    st.subheader("Thống kê Chunking")
    st.dataframe(
        st.session_state["chunk_stats"],
        width="stretch",
        hide_index=True
    )
    st.subheader("Cấu hình thực nghiệm")
    st.json(st.session_state["config"])
    st.caption(
        "Chunk size/overlap tính theo ký tự (characters), không phải token. "
        "Tất cả chiến lược xử lý từng trang độc lập để giữ source/page metadata; "
        "Page-based giữ nguyên toàn bộ nội dung của mỗi trang thành một chunk."
    )

    loaded_pages = st.session_state.get("pages", [])
    if loaded_pages:
        st.subheader("Tra cứu theo tài liệu, chương/mục và trang")
        sources = sorted({page["source"] for page in loaded_pages})
        browse_source = st.selectbox("Tài liệu cần kiểm tra", sources, key="browse_source")
        document_pages = [page for page in loaded_pages if page["source"] == browse_source]
        section_query = st.text_input("Tìm tên chương/mục hoặc nội dung trong tài liệu", key="browse_section_query")
        matching_pages = [
            page for page in document_pages
            if not section_query.strip() or section_query.casefold() in page["text"].casefold()
            or section_query.casefold() in page.get("section", "").casefold()
        ]
        if matching_pages:
            page_numbers = [page["page"] for page in matching_pages]
            browse_page = st.selectbox("Trang PDF (đánh số từ 1)", page_numbers, key="browse_page")
            page_item = next(page for page in matching_pages if page["page"] == browse_page)
            st.write(f"**Chương/mục:** {page_item.get('section', 'Không xác định')}")
            st.caption(f"Trích xuất: {page_item.get('extraction_method', 'text')} · {len(page_item['text'])} ký tự. Số trang PDF có thể khác số trang in trong tài liệu.")
            st.text_area("Văn bản trang đã trích xuất", page_item["text"], height=300, disabled=True,
                         key=f"browse_page_text_{browse_source}_{browse_page}")
        else:
            st.info("Không tìm thấy trang phù hợp với nội dung nhập.")
        original_pdf = st.session_state.get("source_pdfs", {}).get(browse_source)
        if original_pdf:
            st.download_button(
                "Mở lại nguồn: tải PDF gốc", original_pdf, Path(browse_source).name,
                "application/pdf", key="download_source_pdf",
            )

    warnings = st.session_state.get("warnings", [])
    if warnings:
        st.warning("Một số trang có cảnh báo khi trích xuất/OCR.")
        for warning in warnings[:30]:
            st.write(f"- {warning}")
