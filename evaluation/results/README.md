# Bằng chứng thực nghiệm Project 1

Kết quả được chạy trên corpus thật với model `sentence-transformers/distiluse-base-multilingual-cased-v2`, không dùng embedding giả và không gọi LLM trong lượt đánh giá Retrieval. Có 270 dòng: 6 cấu hình chunking × 3 phương pháp × 15 câu hỏi. Cấu hình chung là BM25 Top-8, FAISS `IndexFlatIP` trên vector chuẩn hóa, RRF k=60, context Top-3 chunk. Xem `run_metadata.json` về Python, phiên bản thư viện, CPU, số luồng, hash PDF, hash tập câu hỏi và revision model.

## Các file chính

| File | Nội dung |
|---|---|
| `retrieval_results.csv` | Metrics và latency từng query/chiến lược/phương pháp; có ground truth và các trang truy xuất |
| `summary.csv` | Trung bình theo chiến lược/phương pháp |
| `summary_by_query_type.csv` | Trung bình theo từng nhóm Keyword, Semantic, Multi-information |
| `contexts.jsonl` | Bằng chứng đầy đủ: câu hỏi, nhãn, Top-3 có thứ hạng/điểm/chunk_id/text/metadata và chuỗi context thực tế |
| `chunk_statistics.csv` | Số chunk, min/mean/median/max ký tự, độ dài token và số chunk vượt giới hạn embedding |
| `build_times.csv` | Thời gian chunking và xây chỉ mục; tách khỏi latency Retrieval |
| `corpus_summary.csv` | Số trang vật lý, trang trích xuất, trang OCR, ký tự và hash theo PDF |
| `pages.json` | Cache văn bản/OCR theo trang, cảnh báo, hash và cấu hình OCR |
| `chunks_*.json` | Các chunk thực tế của sáu cấu hình trước khi lập chỉ mục |
| `run_metadata.json` | Điều kiện chạy, định nghĩa metrics và ghi nhận lượt đo lại latency |

Metadata danh mục tài liệu được bổ sung theo source từ `data/sample_corpus/MANIFEST.json`; tác giả chưa rõ được để trống. Sau khi phát hiện heading OCR chỉ gồm số và nhãn slide bị kế thừa sai, metadata section đã được làm mới bằng bộ nhận diện đã sửa. SHA-256 của payload gồm chunk_id, source, page, rank, score và text trùng tuyệt đối trước/sau cho toàn bộ 270 bản ghi; không chạy lại embedding hoặc retrieval. Chỉ section, header context và độ dài context có thay đổi. Metrics và latency của 270 hàng được xác nhận giữ nguyên. `section_metadata_fix` trong metadata lưu bằng chứng, và `*_before_section_fix.*` giữ các file trước sửa.

Lượt sửa metadata cuối bổ sung `initial_section` vào Page-based khi phần đầu trang tiếp tục mục cũ trước heading đầu tiên. Đã xử lý đúng 45 context Page-based (36 header thay đổi), giữ nguyên 225 context còn lại; text, source/page, chunk_id, rank, score, metrics và latency đều giữ nguyên. Project PDF trang 4 vì thế thể hiện cả mục 3.3 về Retrieval/RAG và mục 3.4 về đánh giá. Bằng chứng hash nằm trong `page_initial_section_metadata_fix`; các bản trước sửa mang hậu tố `before_page_initial_section_fix`.

## Cách đọc số liệu

Nhãn là `source + trang PDF vật lý` (bắt đầu từ 1), không chấm độ giống tên section. Mọi metric chỉ xét đúng 3 chunk ban đầu; mỗi trang chỉ nhận relevance ở lần xuất hiện đầu tiên và giữ nguyên rank chunk. Precision@3 là số trang liên quan duy nhất chia 3, nên câu một trang nhãn có mức tối đa 1/3. `MRR@3` bị cắt tại hạng 3; cột `MRR` là alias. Xem `../README.md` cho đầy đủ công thức.

Ground truth chỉ gồm các trang tham chiếu đã kiểm tra, chưa phải tập trang liên quan được chú giải đầy đủ trên toàn corpus. Các slide, code và đề bài có nội dung lặp lại, nên một trang không được gán nhãn vẫn có thể trả lời đúng. Đánh giá theo trang cũng không bảo đảm rằng chunk được chọn chứa đúng phần bằng chứng. Cần đọc context và đánh giá câu trả lời cùng các metrics này.

Model chỉ mã hóa tối đa 128 token đầu vào (kể cả token đặc biệt). `chunks_exceeding_model_limit` đo từ tokenizer thật trước truncation. Đây là hạn chế của cấu hình thực nghiệm; chunk lớn và Page-based có thể bị mất phần cuối trong vector dù BM25 và context vẫn chứa đủ văn bản. Không đổi giới hạn giữa các cấu hình.

Corpus có 46 trang vật lý ở 6 PDF, trong đó 17 trang dùng OCR và 39 trang có ít nhất 150 ký tự không khoảng trắng sau trích xuất. Ngưỡng ký tự chỉ giúp phát hiện trang ít chữ; không chứng minh OCR chính xác. Bảy cảnh báo trang ít chữ còn được giữ lại trong `pages.json`/metadata. Lỗi OCR hình vẽ, công thức và heading là giới hạn thực tế của lượt chạy.

## Điều kiện thời gian và bằng chứng ban đầu

Latency là median ba lần tìm kiếm mỗi query, gồm embedding câu hỏi, không gồm khởi động model, lập chỉ mục hoặc LLM. Bảng summary lấy trung bình các median. Model được warm-up trước khi đo; không cache query embedding. Thời gian là số đo tham khảo trên CPU máy cục bộ, chưa phải benchmark phần cứng được cô lập hoặc cam kết dịch vụ.

Trong lượt đầu, ứng dụng Streamlit xây model đồng thời với hai cấu hình 500/100. Sau khi dừng ứng dụng, hai cấu hình này được chạy lại tại `baseline_clean/` với cùng model, câu hỏi, chunking và ba lần đo. Đã xác nhận toàn bộ 90 hàng có metrics, độ dài context và số trang duy nhất giống hệt; chỉ các cột latency/repeats được thay vào bảng chính. `*_initial.*` giữ bằng chứng lượt đầu và `baseline_clean/` giữ toàn bộ lượt bổ sung. `run_metadata.json` mô tả phép ghép này. Không dùng chênh lệch latency nhỏ để kết luận cấu hình tốt hơn.

## Tái lập

```powershell
.venv\Scripts\python.exe -X utf8 scripts\run_experiments.py --pages-cache evaluation\results\pages.json --repeats 3 --threads 4
```

Để tái trích PDF/OCR, bỏ `--pages-cache`; model phải có cache hoặc truyền `--allow-download`. Để tái hiện lượt bổ sung, thêm `--strategies fixed500 recursive500 --output evaluation/results/baseline_clean`. Chạy khi không có ứng dụng khác đang xây mô hình. Kết quả metric có thể tái lập trên cùng dữ liệu/model/config; latency có thể biến động theo tải máy.
