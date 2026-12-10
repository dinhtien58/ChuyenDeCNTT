# Thực nghiệm Retrieval trên ba bài giảng SVD

Đây là lượt chạy mới trên `data/svd_corpus/`, gồm 139 trang PDF vật lý (35 + 33 + 71) của ba bài giảng SVD do Nguyễn Thế Vinh biên soạn. Không tái sử dụng điểm của corpus mẫu. Kết quả cũ tại `evaluation/results/` được giữ nguyên. Báo cáo Word/PDF là tài liệu đọc chính; các tệp tại đây là bằng chứng tái lập.

## Tái lập

```powershell
.venv\Scripts\python.exe -X utf8 scripts\run_svd_experiments.py --extract-only
.venv\Scripts\python.exe -X utf8 scripts\run_svd_experiments.py --pages-cache evaluation\svd\results\pages.json
.venv\Scripts\python.exe -X utf8 scripts\audit_svd_results.py
```

Wrapper đặt corpus `data/svd_corpus`, câu hỏi `evaluation/svd/questions.csv`, thư mục kết quả `evaluation/svd/results`, không OCR, CPU 4 luồng và 3 lần tìm kiếm/câu. Không gọi LLM trong lượt đánh giá Retrieval. Model cache là `sentence-transformers/distiluse-base-multilingual-cased-v2`, revision `bfe45d0732ca50787611c0fe107ba278c7f3f889`, vector 512 chiều, giới hạn 128 token đầu vào. BM25 và FAISS IndexFlatIP dùng cùng chunk; Hybrid dùng RRF k=60, lấy ứng viên 8 mỗi nhánh rồi chọn 3 chunk cuối.

15 câu hỏi đã được chốt trước benchmark: 5 Keyword, 5 Semantic, 5 Multi-information. Mỗi câu Multi-information có ba trang chuẩn chứa các thành phần cần thiết. `questions_sha256` là `a98892f129253c406f7661cbcb186bf04276f03b5082b5b6cc51f3a898d5fbf9`. Hash PDF, mã chạy, phiên bản gói và câu lệnh đầy đủ có trong `run_metadata.json`; hash wrapper, manifest và các tệp bằng chứng bổ sung có trong `retrieval_audit.json`.

## Kết quả Hybrid Search

| Cấu hình | Số chunk | Precision@3 | Recall@3 | Hit@3 | MRR@3 | nDCG@3 |
|---|---:|---:|---:|---:|---:|---:|
| Fixed-size 500/100 | 148 | 0,1778 | 0,4444 | 0,5333 | 0,4222 | 0,3931 |
| Recursive 500/100 | 149 | 0,1778 | 0,4444 | 0,5333 | 0,4222 | 0,3931 |
| Fixed-size 1000/200 | 139 | 0,2000 | 0,4667 | 0,6000 | 0,4444 | 0,4087 |
| Recursive 1000/200 | 139 | 0,2000 | 0,4667 | 0,6000 | 0,4444 | 0,4087 |
| Semantic 80/250/900 | 198 | 0,2000 | 0,4222 | 0,6000 | 0,3889 | 0,3536 |
| Theo trang | 139 | 0,2000 | 0,4667 | 0,6000 | 0,4444 | 0,4087 |

Đủ 270 dòng: 6 cấu hình × 3 phương pháp × 15 câu. `summary.csv` chứa cả Hybrid, Semantic Search và Keyword Search; `summary_by_query_type.csv` chứa kết quả theo từng nhóm. Đây là điểm macro trung bình trên 15 câu, không phải 270 mẫu độc lập và không có kiểm định ý nghĩa thống kê.

## Cách đọc đúng các chỉ số

Chấm đúng 3 chunk đầu mà hệ thống đưa vào context, không lấy thêm kết quả để bù trang trùng. Mỗi trang chuẩn được ghi nhận một lần tại thứ hạng chunk ban đầu. Precision@3 = số trang chuẩn duy nhất được tìm thấy / 3; Recall@3 = số trang chuẩn tìm thấy / số trang chuẩn của câu hỏi; MRR bị cắt tại 3. Vì 9 câu chỉ có một trang chuẩn, Precision@3 tối đa của các câu đó là 1/3 dù Recall@3 bằng 1; riêng S04 có hai trang chuẩn. Không nên dùng Precision thấp để suy ra mọi chunk còn lại đều sai nội dung.

Ground truth ở đây là các trang tham chiếu đã chọn để bao phủ đáp án, không phải tập nhãn relevance đầy đủ sau khi gộp và chấm mọi kết quả của mọi hệ thống. Các slide khác có thể hỗ trợ cùng ý hoặc hỗ trợ một phần. Trang tương đương và phạm vi hỗ trợ được ghi tại `evaluation/svd/answer_keys.json`; cần đánh giá câu trả lời và citation riêng, không suy trực tiếp từ điểm trang chuẩn sang độ đúng câu trả lời.

## Những điều quan sát được về chunking

- Trang nguồn dài 133–740 ký tự, trung bình 335,63. Chỉ 9 trang dài hơn 500 ký tự; không trang nào dài hơn 900. Do các thuật toán giữ ranh giới trang, Fixed1000, Recursive1000 và theo trang có cùng danh sách `(source, page, text)` và cùng ranking/metrics. Chúng là ba cấu hình tham số nhưng chỉ một cấu trúc đầu vào thực tế trên corpus này. Audit đã kiểm tra cả 45 truy vấn/phương pháp tương ứng.
- Semantic có 198 chunk, trong đó 53 chunk ngắn hơn 150 ký tự; chunk nhỏ nhất 82 ký tự chỉ gồm footer tên tác giả, ngày và số trang. `min_chars=250` là điều kiện để mở một ranh giới chủ đề, không phải ràng buộc cứng cho phần đuôi. Tách câu cơ bản có thể gặp dấu chấm trong ký hiệu toán học; corpus này không có bộ phân tích công thức chuyên dụng.
- Số chunk vượt 128 token: Fixed500 69/148; Recursive500 68/149; mỗi cấu hình 139 chunk là 68/139; Semantic 34/198. Đây là số token theo tokenizer embedding trước truncation, không phải token prompt Gemini. Đếm token không truncation có thể phát cảnh báo; model encode thực tế dùng giới hạn 128. Semantic giảm nguy cơ mất đuôi khi embedding nhưng không cải thiện Recall/nDCG Hybrid toàn bộ tập.
- Fixed500 có 900 vị trí ký tự nguồn bị lặp qua overlap; Recursive500 có 600. Có 10/270 kết quả Top-3 lặp trang nguồn. Lặp trang cũng xảy ra với Semantic không overlap, vì hai chunk khác nhau có thể cùng thuộc một trang; không nên đồng nhất hai hiện tượng này.
- Ở M01, Fixed500 lấy hai chunk Bài 2 trang 27, vị trí `[0,500)` và `[400,729)`, lặp đúng 100 ký tự `[400,500)`. Fixed1000 dùng một chunk đầy đủ và thêm Bài 1 trang 23 vào Top-3. Đây là ví dụ cụ thể về việc hai ô context dành cho cùng một trang. Kết quả này chưa đủ để khẳng định dedup luôn tốt hơn: các thành phần khác trên cùng trang vẫn có thể cần thiết.

## Trường hợp chính để đối chiếu với câu trả lời

1. **Tốt – K05:** cả Fixed500 và Fixed1000 lấy Bài 3 trang 70 ở hạng 1, có công thức xấp xỉ hạng k và chuẩn Frobenius; Recall@3=1, MRR@3=1.
2. **Thất bại – S02:** cả hai lấy Bài 1 trang 8 và Bài 3 trang 14, 44; không có chứng minh bảo toàn chuẩn `||Qx||²=xᵀQᵀQx=xᵀx` ở Bài 2 trang 12. Các trang đã lấy không trực tiếp giải đáp yêu cầu.
3. **Khác biệt – M03:** Fixed500 lấy Bài 1 trang 22 ở hạng 3; Fixed1000 thay bằng Bài 3 trang 30, có giá trị riêng λ₂=1 và vectơ chuẩn hóa v₂=(1,−1)ᵀ/√2. Recall tăng từ 0 lên 1/3 nhưng vẫn thiếu hai trang chuẩn còn lại cho giá trị kỳ dị và v₁. Bài 3 trang 30 ngắn hơn 500 và có cùng văn bản ở cả hai cấu hình, vì vậy không thể giải thích chênh lệch bằng việc Fixed500 cắt mất trang đó. Đổi tập chunk làm ranking thay đổi; nguyên nhân cụ thể chưa được cô lập.

Đây cũng là câu duy nhất có chênh Recall giữa Fixed500 và Fixed1000 Hybrid. Mức tăng macro Recall 0,02222 là `(1/3)/15`, nên cần kết hợp điểm chất lượng của 30 câu trả lời mới trước khi kết luận chiến lược. Chi tiết nguồn/chunk/offset được lưu ở `tmp/report/svd_case_notes.json`.

## Trích xuất, thời gian và kiểm chứng

139/139 trang có text layer. 135 trang có ít nhất 150 ký tự không khoảng trắng; bốn trang ngắn được render kiểm tra (Bài 2 trang 14/23: sơ đồ; Bài 3 trang 8: chứng minh ngắn; trang 27: ma trận). Vì chúng có text layer và nội dung ít chữ hợp lệ, không chạy OCR chỉ để tăng số ký tự. Văn bản còn mất khoảng cách tiếng Việt và có giới hạn thứ tự ký hiệu/ma trận khi trích xuất; giữ nguyên để phản ánh pipeline hiện tại. Các ký tự điều khiển C0 đã được loại bằng sửa lỗi ingestion trước khi benchmark; không sửa văn bản sau khi xem điểm.

Thời gian truy xuất mỗi câu là trung vị 3 lần search, gồm embedding query khi phương pháp cần, không gồm xây context, tải model, lập chỉ mục hay API sinh câu trả lời. Bảng summary lấy trung bình các trung vị đó. `total_elapsed_seconds=196,5656` được đo từ đầu `main()` sau import Python; model load 3,1002 giây. Lượt khởi động trước đó thất bại tại lúc nạp model vì Windows paging file không đủ (os error 1455), chưa sinh điểm Retrieval. Sau khi tạm dừng hai phiên Streamlit của workspace, lượt chạy thành công hoàn chỉnh một lần. Không ghép latency từ nhiều lượt. Chênh lệch latency giữa các đầu vào giống hệt cho thấy tải máy ảnh hưởng số đo; không dùng chênh lệch nhỏ để kết luận tốc độ chunking.

`audit_svd_results.py` đã kiểm chứng độc lập từ 270 danh sách chunk lưu lại: tự tính Precision/Recall/Hit/MRR/nDCG, đối chiếu CSV và JSONL, đối chiếu hai bảng tổng hợp, kiểm tra 5/5/5 nhãn và trang nguồn, độ dài context và trang lặp. Trạng thái `passed` ở `retrieval_audit.json` chứng minh tính nhất quán số học; không thay thế review ngữ nghĩa ground truth, chất lượng câu trả lời hoặc citation.
