# Đối chiếu triển khai với yêu cầu Project 1

Mốc rà soát: 08/12/2026. Căn cứ: `Project_ChuyenDeCNTT.pdf` trang 3, 4, 5 và 9;
bản Downloads trùng SHA256 với bản đề bài trong dự án. Đây là bản đối chiếu
chức năng và giới hạn bằng chứng, không thay kết quả thực nghiệm.

| Yêu cầu của đề | Triển khai/bằng chứng | Kiểm tra và giới hạn |
|---|---|---|
| Trang 3: ít nhất 2 PDF, khoảng 30 trang nội dung, nguồn rõ ràng | `data/sample_corpus/MANIFEST.json` liệt kê 6 PDF, 46 trang vật lý. `app.py:build_indexes` thống kê riêng trang vật lý, trang trích xuất, trang đủ ngưỡng văn bản và OCR. | Cần OCR cho phần lớn slide Buổi 3/4. Ngưỡng 150 ký tự không khoảng trắng là heuristic phát hiện trang thiếu text, không xác minh đủ nội dung. Quyền phân phối lại tài liệu chưa được xác nhận độc lập. |
| Trang 3: đọc riêng từng trang, làm sạch khoảng trắng/dòng trống/từ ngắt dòng | `src/pdf_loader.py:extract_pdf_pages_from_bytes`, `clean_text` | `tests/test_ingestion.py` kiểm tra làm sạch, tiếp nối chương qua trang và cờ trang ít text. Không ghép toàn PDF thành một chuỗi. |
| Trang 3: metadata source/page/section/chunk_id/strategy | `src/chunking.py:_make_chunk`; mọi chiến lược giữ source, page bắt đầu từ 1, section, strategy, text và chunk_id. Loader có `document_metadata` tùy chọn cho document_title/course/author/year/source_url. | Không tự suy đoán tác giả/năm. Heading là nhận diện heuristic, có thể sai với OCR/code. Các test kiểm tra provenance và ID liên tục trong từng cấu hình; chunk_id không phải khóa xuyên mọi cấu hình. |
| Trang 3-4: embedding SentenceTransformer, FAISS và cùng chunk_id với BM25 | `src/retrieval.py:build_search_resources` dùng cùng danh sách chunks để tạo BM25 và FAISS `IndexFlatIP`; normalize cả câu hỏi và chunk. | `tests/test_workspace.py` đối chiếu FAISS nạp theo lô với nạp toàn bộ bằng vector giả. Test này kiểm tra tính đúng pipeline, không đo chất lượng embedding thật. Tên/dimension/max_seq_length của model thật cần lấy từ metadata lần chạy. |
| Trang 4: Hybrid Search, RRF, tham số rõ ràng | `src/retrieval.py:hybrid_search`, `reciprocal_rank_fusion`; BM25 Top-8 + FAISS Top-8, RRF k=60, context baseline Top-3. | RRF dùng thứ hạng, không cộng raw score. `tests/test_evaluation.py` và `scripts/run_experiments.py` là kiểm tra/luồng thực nghiệm được bổ sung trong đợt rà soát. Không gọi IndexFlatIP là tìm kiếm ANN. |
| Trang 4: prompt bám context, báo thiếu thông tin và citation | `src/rag.py:build_rag_prompt`, `generate_answer`; yêu cầu tiếng Việt, trích tên file/trang PDF/mục cho từng ý quan trọng. | Prompt là hướng dẫn cho LLM, chưa bảo đảm không hallucination. `tests/test_rag.py` kiểm tra lỗi mạng, thông báo không lộ key và đóng client; đánh giá nội dung phải đọc output thật. |
| Trang 4: ít nhất 15 câu, 5 keyword/5 semantic/5 tổng hợp, gán ground truth | `evaluation/questions.csv` có đủ 15 câu, 5/5/5. `evaluation/GROUND_TRUTH_REVIEW.md` ghi bằng chứng rà trang gốc và 4 nhãn/câu đã sửa. | Nhãn source-page là các trang tham chiếu chọn lọc, chưa exhaustive trên các nội dung lặp giữa slide/code/đề. `section` trong CSV là nhãn mô tả, có thể khác chuỗi heading tự trích. |
| Trang 4: Precision@3, Recall@3, khuyến khích Hit/MRR/nDCG/thời gian/context | `src/evaluation.py:page_level_metrics`, `run_evaluation`; `scripts/run_experiments.py` lưu cấu hình và kết quả CSV/JSON. | Xét đúng 3 chunk đầu, mỗi trang chỉ nhận liên quan một lần; chunk lặp trang vẫn chiếm vị trí. Context hiện đếm ký tự, không gọi đó là token của Gemini. MRR của danh sách cắt tại Top-3 nên được diễn giải trong phạm vi Top-3. |
| Trang 4: đánh giá đúng/đủ/bám nguồn/citation, ba trường hợp tốt/thất bại/khác biệt | `evaluation/answer_quality_template.csv`; `app.py` có luồng chấm thủ công, xuất CSV; CLI có thể lưu câu trả lời thật khi bật sinh answer. | Chỉ điền điểm sau khi đọc câu trả lời, context và trang gốc. Cần dẫn kết quả thực chạy cho ba trường hợp; không xem sự tồn tại của form là hoàn thành đánh giá khoa học. |
| Trang 5: hỏi khái niệm/giải thích/ví dụ/so sánh/tìm chương-trang; xem Top-K/citation | Tab Hỏi đáp hiển thị answer và đoạn gốc, source/page/section/chunk_id. Tab dữ liệu có tra cứu tài liệu/mục/trang và tải PDF nguồn. | Các dạng câu hỏi được xử lý bằng retrieval + prompt chung, không có bộ phân loại riêng. Cần demo thật để xác nhận với tập câu hỏi và LLM cụ thể. |
| Trang 5: ít nhất hai chunking và thống kê | `src/chunking.py` có Fixed-size, Recursive, Semantic và Page-based; ứng dụng cho chọn 500/100, 1000/200, Semantic 80/250/900 và page-based. `chunk_statistics` tính số/độ dài. | `tests/test_ingestion.py` kiểm tra không lẫn trang và giới hạn độ dài. Đơn vị là ký tự, không phải token. Recursive overlap là mức cấu hình, không bảo đảm mọi cặp lặp đúng số ký tự đó. |
| Trang 5: ba câu nhiều thành phần, phân tích nhỏ/lớn/overlap, kết luận dựa metrics và answer | M01-M05 là nhóm câu tổng hợp; chạy cùng câu hỏi/corpus/model/Top-K cho các chiến lược. Semantic nay gán section theo vị trí gốc của từng chunk. | Phải kiểm tra nội dung Top-3 thực sự chứa nhiều thành phần. Nhiều nhãn trang có thể là nguồn thay thế nhau, không nhất thiết mọi trang đều bắt buộc để trả lời. Kết luận chỉ có giá trị trong corpus và 15 câu thử. |

## Sửa đổi ingestion đã kiểm chứng

1. Semantic Chunking giữ `start_char/end_char` trên văn bản trang gốc và xác định
   section của từng chunk; trước sửa mọi chunk Semantic lấy section đầu trang.
2. Văn bản tiếp nối trước heading ở giữa trang giữ section trước đó; trang không
   có heading không tự lấy câu văn đầu trang làm tên mục mới khi đã có mục kế thừa.
3. Loader ghi `text_chars/needs_ocr`, cảnh báo text quá ít; hỗ trợ `TESSERACT_CMD`
   và fallback portable `.tools/tesseract/tesseract.exe` không gắn đường dẫn máy.
4. Metadata bổ sung chỉ nhận các trường cho phép, không được ghi đè source/page.

Kiểm tra ingestion: 7 test đạt, không tải model hoặc gọi API. Trước khi bàn giao
cuối cùng cần dùng kết quả test toàn bộ mới nhất do nhóm chạy sau các chỉnh sửa UI
và đánh giá đang diễn ra. OCR portable đã chạy thật trên slide Buổi 4 trang 5,
nhận phương thức OCR và 713 ký tự không khoảng trắng; ảnh nhiều cột vẫn gây sai
chữ/thứ tự đọc. Số ký tự đủ lớn không tự chứng minh OCR chính xác.

## Sản phẩm và nội dung chưa được chứng minh tại mốc rà soát

Theo trang 9, bộ sản phẩm gồm mã nguồn, web/video demo, script/notebook, PDF báo
cáo, CSV/XLSX câu hỏi và metrics, slide, README. Bản báo cáo, kết quả benchmark
và sản phẩm trình bày cần được xác nhận theo các tệp cuối, không đánh dấu đã hoàn
thành từ kế hoạch. Chưa có bằng chứng về độ chính xác OCR toàn bộ corpus, độ đúng
heading hoàn toàn, benchmark RAM tối đa, triển khai web công khai hoặc khả năng
khái quát sang giáo trình khác. API key phải giữ trong môi trường/`.env` đã ignore,
không đưa vào tệp xuất hoặc ảnh chụp.
