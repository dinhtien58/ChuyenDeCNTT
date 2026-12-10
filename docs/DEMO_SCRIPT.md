# Kịch bản demo Project 1, khoảng 7 phút

Demo dùng web cục bộ chạy bằng `.venv/Scripts/python.exe -m streamlit run app.py`.
Đây là kịch bản hỗ trợ quay video, chưa phải video hoặc link web công khai.

| Thời lượng | Thao tác | Nội dung cần giải thích |
|---|---|---|
| 00:00-00:40 | Giới thiệu ứng dụng và bộ tài liệu mẫu | Trợ lý hỏi đáp học phần Chuyên đề CNTT; 6 PDF, 46 trang vật lý, 17 trang OCR. 39 trang đạt ngưỡng 150 ký tự không khoảng trắng; ngưỡng này không xác nhận OCR chính xác. |
| 00:40-01:30 | Chọn ít nhất Fixed-size 500/100 và Recursive 1000/200, bấm Chuẩn bị tài liệu | Mỗi trang giữ source/page; cùng mô hình v2, BM25 và FAISS cùng chunk_id. Nếu muốn demo đủ sáu cấu hình thì chọn trước khi chuẩn bị. |
| 01:30-02:20 | Hỏi K01 từ evaluation/questions.csv | Có chunk_size=500 và overlap=100 nên step=400. Mở Top-3, đọc nội dung thật; không lấy điểm retrieval thay cho việc kiểm tra câu trả lời. |
| 02:20-03:00 | Chọn tab Dữ liệu & cấu hình, tìm Fixed-size, mở Buổi 4 trang 5 và tải nguồn | Phân biệt trang PDF bắt đầu từ 1 với số trang in. Thống kê độ dài dùng ký tự, không phải token. |
| 03:00-04:10 | Dùng câu M02 trong tab So sánh Chunking; tải CSV | Với kết quả thực nghiệm đã lưu, Fixed500 lấy hai chunk cùng Project trang 4 nên chỉ có một trang ground truth; Recursive1000 lấy đủ ba trang tham chiếu. Chứng minh RRF và ảnh hưởng overlap. |
| 04:10-05:10 | Chạy tab Đánh giá Retrieval và xem bảng từng câu | 15 câu, ba nhóm 5/5/5. P@3 đếm trang liên quan duy nhất trong đúng Top-3 chunk rồi chia 3; MRR là MRR@3. CSV và run_metadata lưu điều kiện thực nghiệm. |
| 05:10-06:15 | Hỏi M05, mở context và đối chiếu Project trang 4 | Đây là trường hợp thất bại: Top-3 bị thu hút bởi ví dụ câu hỏi ở phần Project khác, không lấy được trang yêu cầu 15 câu và metrics. Nêu rõ khi hệ thống báo thiếu thông tin hoặc suy diễn quá context; không che lỗi. |
| 06:15-07:00 | Kết luận và chỉ file báo cáo/CSV | Recursive1000 tốt nhất trong nhóm Hybrid ở bộ này. BM25 với Semantic Chunking có Recall cao hơn các Hybrid đã thử. Nêu hạn chế nhãn chọn lọc, OCR, embedding giới hạn 128 token và số câu ít. |

Trước khi quay, kiểm tra Gemini API key ở `.env` và giữ trường key ở trạng thái
che ký tự. Không mở `.env` trong video. Nếu API hết quota, vẫn có thể demo
retrieval và dùng câu trả lời đã lưu trong `evaluation/results/answers.jsonl`,
nhưng phải nói rõ đó là output từ lượt chạy đã ghi nhận.
