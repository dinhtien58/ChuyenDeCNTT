# BÁO CÁO PROJECT 1
## Xây dựng trợ lý hỏi đáp tài liệu học tập sử dụng Hybrid Search và Chunking

> Đây là khung báo cáo. Chỉ điền kết quả định lượng sau khi chạy thực nghiệm thật; không tự đặt số liệu.

## 1. Giới thiệu bài toán
- Bối cảnh và nhu cầu tra cứu tài liệu học tập.
- Mục tiêu hệ thống.
- Phạm vi chức năng.

## 2. Dữ liệu
- Danh sách PDF, nguồn, số trang, ngôn ngữ.
- Quy trình đọc PDF theo từng trang.
- Làm sạch và OCR (nếu có).
- Metadata: `chunk_id`, `text`, `source`, `page`, `section`, `strategy`.
- Phân biệt: đọc PDF theo trang là cách giữ metadata cho mọi chiến lược; ngoài ra có Page-based là phương án riêng, trong đó một trang PDF là một chunk.

## 3. Phương pháp
### 3.1. Pipeline RAG
PDF → preprocessing → chunking → embedding → BM25/FAISS → RRF → context → LLM.

### 3.2. Các chiến lược Chunking
- Fixed-size baseline: 500 ký tự, overlap 100, step 400.
- Recursive baseline: 500 ký tự, overlap 100, separator theo thứ tự tự nhiên.
- Semantic: percentile 80, min 250, max 900 ký tự.
- Thí nghiệm bổ sung: Fixed-size/Recursive 1000 ký tự, overlap 200.
- Page-based: mỗi trang PDF là một chunk, không cắt hoặc ghép qua trang.

### 3.3. Retrieval
- Embedding model.
- BM25 Top-8.
- FAISS Top-8.
- RRF k=60.
- Final Top-3.

### 3.4. Prompt và citation
- Chỉ trả lời từ context.
- Báo thiếu thông tin khi context không đủ.
- Citation source/page/section.

## 4. Thiết kế ứng dụng
- Giao diện upload.
- Hỏi đáp.
- Hiển thị Top-K.
- So sánh chunking.
- Đánh giá retrieval.

## 5. Thiết kế thực nghiệm
- Tập 15 câu hỏi: 5 keyword, 5 semantic, 5 multi-information.
- Ground truth source/page/section.
- Định nghĩa Precision@3, Recall@3 và các metric bổ sung.
- Điều kiện so sánh giữ cố định model, candidate_k, RRF k, final Top-K.

## 6. Kết quả
| Strategy | Precision@3 | Recall@3 | Hit@3 | MRR | nDCG@3 | Thời gian (ms) |
|---|---:|---:|---:|---:|---:|---:|
| Fixed-size (500/100) | Chạy thực nghiệm | Chạy thực nghiệm | | | | |
| Recursive (500/100) | Chạy thực nghiệm | Chạy thực nghiệm | | | | |
| Fixed-size (1000/200) | Chạy thực nghiệm | Chạy thực nghiệm | | | | |
| Recursive (1000/200) | Chạy thực nghiệm | Chạy thực nghiệm | | | | |
| Semantic (80/250/900) | Chạy thực nghiệm | Chạy thực nghiệm | | | | |
| Page-based (1 trang/chunk) | Chạy thực nghiệm | Chạy thực nghiệm | | | | |

## 7. Phân tích trường hợp
1. Trường hợp retrieval tốt.
2. Trường hợp retrieval thất bại.
3. Trường hợp các chiến lược cho kết quả khác nhau.
4. Chunk quá nhỏ, quá lớn và overlap gây trùng lặp.

## 8. Đánh giá chất lượng câu trả lời
- Chấm Correctness, Completeness, Groundedness và Citation accuracy cho cùng tập câu hỏi ở cả các phương án Chunking.
- Dùng `evaluation/answer_quality_template.csv`; phân tích ít nhất một câu trả lời tốt, một trường hợp thất bại và một trường hợp chiến lược cho kết quả khác nhau.

## 9. Hạn chế
- Chất lượng text extraction/OCR.
- Embedding model.
- Chất lượng ground truth.
- Khả năng nhận diện bảng, công thức và bố cục phức tạp.
- Phụ thuộc LLM/API.

## 10. Kết luận và hướng phát triển
Kết luận dựa trên metrics và chất lượng citation/answer thực tế, không mặc định Semantic luôn tốt nhất.
