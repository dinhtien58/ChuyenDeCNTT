# Kiểm định nội dung câu trả lời SVD

Ngày 10/12/2026. Đây là kiểm định một lượt bằng tác nhân AI, không phải đánh giá của giảng viên hoặc nghiên cứu liên giám khảo. Hai tác nhân đọc các phần khác nhau của bộ câu hỏi, không phải hai người chấm độc lập cùng một mẫu.

Phạm vi: 15 câu x hai cấu hình Hybrid F500 và F1000, 30 output thành công. Chọn F1000 theo Recall@3 rồi nDCG@3 và độ dài context trên cùng bộ thử; không có tập kiểm thử độc lập. Không chấm lỗi dịch vụ như answer sai. Mỗi nhận xét gắn hash request thật.

Đúng/đủ/bám nguồn/citation dùng thang 1-5 như phần hướng dẫn phụ lục trong báo cáo. Output thuần từ chối nhận đúng/đủ=1 nếu không đáp ứng nhiệm vụ; bám nguồn có thể=5 khi context thiếu bằng chứng; citation để trống N/A. Nguồn tương đương ngoài GT vẫn có thể hỗ trợ một answer đúng; retrieval đo reference-page coverage chưa exhaustive.

Lưu ý K04: F500 tìm Bài3 trang9, trả lời được dù Recall theo trang51=0; F1000 từ chối. M03: F1000 tăng Recall từ0 lên1/3 nhưng cả hai vẫn từ chối vì thiếu phần còn lại. M05: các trang/text context tương đương nhưng output khác, không quy khác biệt này trực tiếp cho chunking. Bài3 trang51 có lỗi gọi v_i là trị riêng; phương trình và trang66 xác định đúng vectơ riêng.
