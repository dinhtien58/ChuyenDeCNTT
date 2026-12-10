# Kiểm tra ground truth Project 1

Ngày rà soát: 08/12/2026. Nguồn kiểm tra là các PDF gốc trong `data/sample_corpus/`.
Số trang dưới đây là **thứ tự trang PDF bắt đầu từ 1**, không suy diễn từ số trang
in trong văn bản. Các trang slide liên quan đã được render bằng PyMuPDF và đọc
trực quan; các PDF code được đối chiếu thêm text layer.

## Các nhãn đã sửa trước thực nghiệm

| Câu | Điều chỉnh | Bằng chứng tại trang gốc |
|---|---|---|
| K01 | Bổ sung `chunk_size 500 ký tự` vào câu hỏi | Buoi4_ChuyenDeCNTT.pdf, trang 5 ghi `step = chunk_size - overlap = 500 - 100 = 400`. Chỉ có overlap 100 chưa đủ để xác định step. |
| K03 | Thêm Buoi4_Chunking_HybridRAG_Code.pdf, trang 4 | Buoi4_ChuyenDeCNTT.pdf, trang 8 mô tả cosine similarity và threshold, không mô tả percentile. Trang code 4 có `distances = 1.0 - similarities` và `np.percentile(distances, breakpoint_percentile)`. |
| K05 | Đổi nhãn PDF code Buổi 3 từ trang 3 sang trang 2 | Dòng cuối trang 2, Cell 17 có `def reciprocal_rank_fusion(result_lists, rrf_k=60)`. Trang 3 chỉ tiếp tục thân hàm và không chứa giá trị mặc định 60. Slide Buổi 3 trang 5 cũng có ví dụ k=60. |
| M05 | Đổi nhãn PDF code Buổi 3 từ trang 1 sang trang 3 | Trang 1 chỉ giới thiệu chủ đề. Trang 3, Cell 21 chứa định nghĩa `precision_at_k` và `recall_at_k`. Project_ChuyenDeCNTT.pdf, trang 4 quy định 15 câu, ba loại câu và các metrics. |

## Rà soát đủ 15 câu

| Câu | Nguồn và trang đã đối chiếu | Nội dung hỗ trợ |
|---|---|---|
| K01 | Buoi4_ChuyenDeCNTT.pdf, 5 | Fixed-size 500/100 và step 400; biểu đồ overlap. |
| K02 | Buoi4_ChuyenDeCNTT.pdf, 6 | Ưu tiên paragraph, line, sentence, space, character. |
| K03 | Buoi4_ChuyenDeCNTT.pdf, 8; Buoi4_Chunking_HybridRAG_Code.pdf, 4 | Thay đổi ngữ nghĩa giữa câu; cosine distance và percentile. |
| K04 | Buoi3_ChuyenDeCNTT.pdf, 5 | BM25, FAISS, Fusion/RRF và kết quả Top-K. |
| K05 | Buoi3_ChuyenDeCNTT.pdf, 5; Buoi3_HybridSearch_Lab.pdf, 2 | Ví dụ hằng số RRF k=60. |
| S01 | Buoi4_ChuyenDeCNTT.pdf, 3 | Chunk là đơn vị embedding/index/retrieval; chunk quá lớn pha nhiều chủ đề. |
| S02 | Buoi4_ChuyenDeCNTT.pdf, 6 | Chia đệ quy khi vượt chunk_size và dùng separator thấp hơn. |
| S03 | Buoi3_ChuyenDeCNTT.pdf, 3 và 5 | Diễn đạt khác từ khóa vẫn gần nghĩa; ví dụ học phí/chi phí đào tạo. |
| S04 | Buoi4_ChuyenDeCNTT.pdf, 9 | BM25 và FAISS cùng tập chunk, cùng chunk_id để RRF hợp nhất chính xác. |
| S05 | Project_ChuyenDeCNTT.pdf, 2; Buoi4_ChuyenDeCNTT.pdf, 10 | Pipeline chung và kế hoạch đọc PDF, chunks, chỉ mục, truy xuất, context, LLM. |
| M01 | Buoi4_ChuyenDeCNTT.pdf, 5 và 6 | So sánh cách cắt cố định và ranh giới tự nhiên; overlap, mất ngữ cảnh. |
| M02 | Buoi3_ChuyenDeCNTT.pdf, 5; Project_ChuyenDeCNTT.pdf, 4; Buoi4_ChuyenDeCNTT.pdf, 9 | Nhánh keyword/semantic, RRF, Top-K, context và cùng chunk_id. |
| M03 | Buoi4_ChuyenDeCNTT.pdf, 8; Buoi4_Chunking_HybridRAG_Code.pdf, 3 và 4 | Tách câu, embedding, normalize, cosine distance, percentile và giới hạn độ dài. |
| M04 | Project_ChuyenDeCNTT.pdf, 3 và 4; Buoi4_ChuyenDeCNTT.pdf, 10 | Đọc theo trang, làm sạch, metadata, chỉ mục, truy xuất và sinh câu trả lời có nguồn. |
| M05 | Project_ChuyenDeCNTT.pdf, 4; Buoi3_HybridSearch_Lab.pdf, 3 | Cấu trúc tập đánh giá, yêu cầu metrics và mã tính Precision/Recall. |

## Phạm vi và hạn chế của nhãn

Các nhãn này chỉ định những trang tham chiếu đã kiểm tra, không phải tập trang liên
quan được chú giải đầy đủ trên toàn corpus. Nội dung giảng dạy được lặp lại giữa
slide, code và đề bài, nên một trang chưa được gán nhãn vẫn có thể chứa lời giải
đúng. Precision/Recall theo source-page vì thế cần được đọc cùng phân tích các
đoạn truy xuất thực tế. Một trang đúng nguồn cũng có thể gồm nhiều chunk, trong
đó không phải chunk nào cũng chứa đủ bằng chứng trả lời. Ground truth ở mức trang
không tự chứng minh độ đúng, độ đầy đủ hoặc citation của câu trả lời LLM.

Metadata `section` trong CSV là nhãn mô tả do người rà soát đặt theo mục/chức năng
trên trang; không bảo đảm trùng từng ký tự với heading do bộ trích xuất tự nhận
diện. Đánh giá truy xuất hiện đối chiếu source và page.
