# Đối chiếu 18 câu trả lời RAG thực tế

Ngày: 08/12/2026. `answers_final.jsonl` chứa 18 output thành công, khớp hash
của câu hỏi, context cuối, tên model và temperature=0. Các lượt lỗi Gemini 503
và output trước khi sửa metadata vẫn được giữ trong `answers.jsonl` để truy vết;
không đưa chúng vào mẫu chấm cuối. Không có thay đổi thứ hạng hoặc văn bản chunk
trong các lần sửa section; bằng chứng ở `run_metadata.json`.

## Phạm vi và cách chấm

Mẫu gồm K01, M02, M05 trên sáu cấu hình Hybrid Search. Đây là ba trường hợp được
chọn sau khi xem retrieval để phân tích thành công, thất bại và khác biệt, không
phải mẫu ngẫu nhiên hoặc toàn bộ 15 câu hỏi. Mỗi output được tác nhân AI đọc và
đối chiếu với context và các trang PDF tham chiếu trong một lượt kiểm định nội
dung. Không có khảo sát người dùng, hai giám khảo độc lập hoặc điểm đồng thuận.
Học viên cần đọc lại các nhận xét khi nghiệm thu.

`answer_quality_review.csv` lưu từng điểm, evidence, notes, request hash và hash
câu trả lời; `answer_quality_summary.csv` tính trung bình theo cấu hình, n=3.
Không gán điểm tự động bằng từ khóa hoặc suy điểm answer từ retrieval metrics.

| Tiêu chí | 1 điểm | 3 điểm | 5 điểm |
|---|---|---|---|
| Đúng | Không giải quyết được đáp án chính hoặc trả lời sai | Có ý đúng nhưng còn sai/thiếu quan trọng | Các mệnh đề trả lời chính phù hợp tài liệu gốc |
| Đủ | Thiếu hầu hết thành phần được hỏi | Bao phủ một phần | Bao phủ đủ các bước/thông tin được yêu cầu |
| Bám nguồn | Khẳng định chính không có căn cứ trong context | Có pha trộn suy đoán | Các ý trả lời có căn cứ trong context; từ chối phù hợp khi thiếu bằng chứng |
| Citation chính xác | Sai nguồn/trang hoặc nguồn không hỗ trợ claim | Đúng file/trang nhưng sai mục hay gắn chưa đúng claim | File, trang và mục hỗ trợ claim được trích |

Điểm 2 và 4 là mức trung gian. Với output chỉ từ chối, không đưa ra mệnh đề trả
lời hoặc citation, độ chính xác citation là N/A, không thay bằng 1 hoặc 5. Có
16 output được chấm citation và 2 output N/A: K01 Recursive500 và M05 Fixed1000.
Mẫu số trung bình citation của từng cấu hình được ghi ở cột `citation_scored`.

Một câu trả lời từ chối có thể bám nguồn 5 nhưng đúng/đủ 1, vì câu hỏi có đáp án
trong corpus mà retrieval chưa cung cấp đủ. Những câu nói “tài liệu không nêu”
trong output M05 chỉ đúng khi giới hạn ở context; trang 4 của PDF đề bài thực tế
có đủ yêu cầu. Không được sử dụng output đó để kết luận toàn tài liệu thiếu ý.

## Ba trường hợp phân tích

**K01, công thức step:** Với chunk_size=500, overlap=100, đáp án là
step=500-100=400. Fixed1000, Recursive1000 và Semantic lấy được code Buổi4 trang
2 chứa công thức nên output tính đúng. Recursive500 từ chối vì các đoạn dừng
trước công thức, dù retrieval có đúng trang slide 5 và Recall trang bằng 1.
Fixed500 có các vị trí trong sơ đồ nhưng không hoàn thành phép suy ra bước
dịch. Page-based có công thức và phép thay số 500-100 nhưng không ghi kết quả
cuối 400; điểm đầy đủ giảm một bậc. Chọn Recursive1000 làm ví dụ thành công,
không mô tả mọi cấu hình K01 đều thành công về câu trả lời.

**M05, bộ câu hỏi và metrics:** Tất cả sáu cấu hình bỏ lỡ trang 4 mục 3.4 của
đề bài, nơi ghi ít nhất 15 câu, ba nhóm 5/5/5 và Precision@3, Recall@3. Context
bị hút sang trang 5, trang 7 hoặc slide kế hoạch thực hành. Một số output chỉ
từ chối; số khác nói đúng yêu cầu ba câu nhiều thành phần và ví dụ kiểm thử
nhưng không trả lời tổng số, phân loại và chỉ số. Đây là thất bại về tính hữu
ích/đầy đủ dù các citation cho thông tin phụ có thể đúng.

**M02, khác biệt chunking:** Fixed500 lấy hai chunk cùng Project trang 4 và
một trang chưa gán nhãn nên Recall trang=1/3. Recursive500 lấy thêm slide Buổi4
trang 9, Recall=2/3; bốn cấu hình còn lại lấy đủ ba trang tham chiếu, Recall=1.
Các output Fixed500/Recursive500 vẫn trình bày được phần lớn pipeline từ những
chunk cùng trang; thiếu giải thích RRF theo thứ hạng. Recursive1000 bổ sung
công thức RRF và k=60 từ slide Buổi3 trang 5, gắn nguồn cho từng nhóm ý. Điều
này cho thấy Recall trang là bằng chứng bổ trợ, không thay việc đọc output.

## Kết luận trong phạm vi mẫu

Recursive1000, Semantic và Page-based cùng đạt trung bình tính đúng 4/5 trong
ba case; Recursive1000 và Semantic đạt đầy đủ 3,67/5. Không xếp hạng khái quát
từ n=3 chọn sau thực nghiệm. Mọi cấu hình vẫn thất bại M05; citation chính xác
cho các ý đã nói không chứng minh câu trả lời đã đủ. Kết luận thực hành phải
kết hợp retrieval 15 câu, chi phí context, giới hạn embedding 128 token và
đối chiếu nội dung, thay vì chọn theo một chỉ số duy nhất.
