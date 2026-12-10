# Bộ câu hỏi đánh giá

Bộ mẫu có 15 câu hỏi, đúng cấu trúc yêu cầu của đề bài:

- 05 câu Keyword: truy vấn có từ khóa hoặc thuật ngữ xuất hiện trực tiếp trong tài liệu.
- 05 câu Semantic: diễn đạt lại cùng một ý bằng cách dùng từ/cấu trúc khác.
- 05 câu Multi-information: cần tổng hợp nhiều thông tin, nhiều đoạn hoặc nhiều trang.

## Ground Truth

Cột `ground_truth_pages` là JSON array, mỗi phần tử gồm:
- `source`: tên file PDF.
- `page`: số trang PDF tính từ 1.
- `section`: mục/chủ đề dự kiến.

Bộ câu hỏi mẫu được gán theo các file trong `data/sample_corpus`. Nếu thay tài liệu bằng corpus khác, phải gán lại ground truth; không dùng nguyên bộ nhãn cũ.

## Cách tính metrics

Đánh giá ở mức `source + PDF page` để tránh việc các chunk overlap trên cùng một trang bị tính như nhiều tài liệu độc lập.

- Xét đúng 3 chunk đầu đưa vào context; mỗi trang liên quan chỉ ghi nhận một lần ở vị trí xuất hiện đầu tiên. Chunk trùng trang vẫn chiếm vị trí, không lấy thêm chunk để bù.
- Precision@3 = số trang liên quan duy nhất trong 3 chunk đầu / 3. Đây là phép đo bảo thủ theo trang, không phải precision gán nhãn riêng từng chunk. Câu có một trang ground truth đạt tối đa 1/3.
- Recall@3 = số trang ground-truth duy nhất tìm thấy / tổng số trang ground-truth.
- Hit@3, MRR@3 và nDCG@3 giữ thứ hạng chunk gốc, không nén thứ hạng sau khử trùng trang. Cột `MRR` là alias của `MRR@3` để tương thích giao diện.

Lưu ý: đây là đánh giá Retrieval theo trang. Khi làm báo cáo, cần nêu rõ đơn vị đánh giá này.

Ground truth là tập trang tham chiếu đã rà, chưa liệt kê đầy đủ mọi trang tương đương trong corpus có nội dung lặp. Trang đúng cũng chưa bảo đảm chunk chứa đủ câu trả lời. Xem `GROUND_TRUTH_REVIEW.md` và phân tích context trước khi kết luận.

## Thực nghiệm đã chạy và tái lập

`results/` có 270 dòng (6 cấu hình × 3 phương pháp × 15 câu). Mỗi truy vấn chạy 3 lần, lấy median thời gian, đã warm-up model. Thời gian bao gồm embedding câu hỏi, không gồm OCR, lập chỉ mục hoặc gọi Gemini; tải nền của máy ảnh hưởng số đo. `run_metadata.json` lưu hash PDF/câu hỏi, revision model, phiên bản gói và định nghĩa metrics.

```powershell
.venv/Scripts/python.exe scripts/run_experiments.py --allow-download --repeats 3 --threads 4
.venv/Scripts/python.exe scripts/run_experiments.py --pages-cache evaluation/results/pages.json --repeats 3 --threads 4
```

Nếu model đã có cache thì bỏ `--allow-download`. Script không gọi LLM. Để sinh câu trả lời thật cho ba case phân tích, dùng lệnh dưới với API key trong `.env`. Lệnh gọi Gemini và có thể tiêu thụ quota; không tự gán điểm:

```powershell
.venv/Scripts/python.exe scripts/generate_answers.py --query-ids K01 M02 M05
```

File `answers.jsonl` lưu output cùng context, model, nhiệt độ, hash prompt và thời gian. Điểm do người rà soát đọc câu trả lời, context và trang gốc rồi ghi riêng; không dùng điểm trống từ template làm kết quả.


## Chấm chất lượng câu trả lời RAG

`answer_quality_template.csv` có 90 dòng (15 câu hỏi × 6 phương án: Fixed-size 500/100, Recursive 500/100, Fixed-size 1000/200, Recursive 1000/200, Semantic và Page-based). Sau khi chạy cùng một câu hỏi với từng chiến lược, điền điểm 1–5 cho:

- `correctness_1to5`: tính đúng theo tài liệu.
- `completeness_1to5`: mức độ trả lời đủ yêu cầu.
- `groundedness_1to5`: các khẳng định có căn cứ trong context.
- `citation_accuracy_1to5`: citation có đúng file, trang và mục không.

Điểm 1 = rất kém; 3 = một phần đạt/còn thiếu; 5 = đạt tốt. Ghi ví dụ hoặc lỗi cụ thể trong `unsupported_claims` và `notes`. Đây là đánh giá thủ công; không điền điểm khi chưa đọc câu trả lời và trang PDF gốc.
