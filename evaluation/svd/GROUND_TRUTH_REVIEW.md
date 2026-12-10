# Kiểm tra bộ câu hỏi và đáp án chuẩn SVD

Ngày chốt nhãn: **10/12/2026**. Đây là bộ câu hỏi mới cho ba PDF SVD, tách khỏi dữ liệu đánh giá corpus cũ. Không sử dụng ngày chạy kết quả cũ 08/12 làm ngày thực nghiệm SVD.

## Nguồn và quy ước

Nguồn gốc là ba bài giảng của **Nguyễn Thế Vinh, Trường Đại học Giao thông Vận tải (UTC), 2026**: `Bai-giang-1.pdf` (35 trang), `Bai-giang-2.pdf` (33 trang), `Bai-giang-3.pdf` (71 trang), tổng cộng 139 trang. Trang là thứ tự PDF vật lý, bắt đầu từ 1, trùng số trang trên slide đã kiểm tra. Bài 1 và 2 ghi ngày 31/01/2026; Bài 3 ghi ngày 01/02/2026.

`questions.csv` chứa nguyên văn 15 câu hỏi và nhãn source/page/section được chốt trước benchmark. `answer_keys.json` chứa từng ý bắt buộc dùng để chấm đúng, đủ, cùng những trang tương đương/đóng góp một phần đã nhận diện. Không dùng đáp án được sinh ra để sửa nhãn cho thuận lợi.

**Nhãn retrieval là bộ trang tham chiếu chọn trước, không phải chú giải tất cả các trang có liên quan.** Vì các bài giảng nhắc lại nhiều định nghĩa, một trang ngoài bộ nhãn vẫn có thể trả lời đúng. Precision@3/Recall@3 theo bộ trang này đo mức trùng/bao phủ trang tham chiếu. Cần đọc đồng thời phần chấm câu trả lời và citation; không kết luận câu trả lời sai chỉ vì retrieval không trúng đúng trang tham chiếu. Các trang thay thế được liệt kê riêng, có `support_scope` để phân biệt hỗ trợ đầy đủ với hỗ trợ một phần, và không được tự động cộng vào mẫu số Recall sau khi đã chạy. Độ đầy đủ của đáp án chấm theo các ý bắt buộc, không theo số trang citation.

## Đối chiếu 15 câu hỏi

| ID | Nhóm | Trang chuẩn và mục | Nội dung phải xuất hiện |
|---|---|---|---|
| K01 | Khớp từ khóa | Bài 1, tr.30 — Định nghĩa ma trận trực giao | Q vuông; QᵀQ=I, tương đương QQᵀ=I; Q⁻¹=Qᵀ. |
| K02 | Khớp từ khóa | Bài 1, tr.26 — Gram–Schmidt: Bước k | Trừ tổng hình chiếu ⟨v_k,u_j⟩/⟨u_j,u_j⟩; hệ trực giao và giữ nguyên span. |
| K03 | Khớp từ khóa | Bài 3, tr.63 — Phân tích giá trị kỳ dị | U m×m, V n×n trực giao; Sigma m×n chéo chữ nhật, sigma_i≥0; A=U Sigma Vᵀ. |
| K04 | Khớp từ khóa | Bài 3, tr.51 — Vectơ kỳ dị phải | AᵀA v_i=sigma_i² v_i; v_i là vectơ riêng, sigma_i² là trị riêng; các v_i là cột V. |
| K05 | Khớp từ khóa | Bài 3, tr.70 — Xấp xỉ ma trận hạng thấp | A_k là tổng k thành phần sigma_i u_i v_iᵀ lớn nhất; tốt nhất theo chuẩn Frobenius. |
| S01 | Diễn đạt ngữ nghĩa | Bài 1, tr.23 — Bài toán xây dựng hệ trực giao | Gram–Schmidt; hệ ban đầu độc lập; hệ mới trực giao, sinh cùng không gian con. |
| S02 | Diễn đạt ngữ nghĩa | Bài 2, tr.12 — Chứng minh bảo toàn chuẩn | ||Qx||²=xᵀQᵀQx=xᵀx; dùng QᵀQ=I. |
| S03 | Diễn đạt ngữ nghĩa | Bài 3, tr.60 — Ý nghĩa hình học của sigma_i=0 | A v_i=0; hướng v_i bị triệt tiêu; mất chiều theo hướng đó. |
| S04 | Diễn đạt ngữ nghĩa | Bài 3, tr.49 — Liên hệ với trị riêng; tr.50 — Vì sao gọi là giá trị kỳ dị? | A chữ nhật; AᵀA vuông, đối xứng, nửa xác định dương; lambda_i≥0 và sigma_i=sqrt(lambda_i). |
| S05 | Diễn đạt ngữ nghĩa | Bài 3, tr.71 — Ý nghĩa của giá trị kỳ dị | Sigma sắp giảm dần; thành phần nhỏ đóng góp ít; giữ thành phần lớn để bảo toàn cấu trúc chính khi nén. |
| M01 | Tổng hợp | Bài 1, tr.20 — Hệ trực chuẩn; tr.26 — Bước k; tr.27 — Hệ trực chuẩn thu được | Hai điều kiện trực chuẩn + công thức GS + e_i=u_i/||u_i||. |
| M02 | Tổng hợp | Bài 2, tr.13 — Ma trận quay; tr.24 — Phản xạ qua Ox; tr.25 — Chứng minh trực giao | Hai ma trận quay/phản xạ; hai tác động lên (x,y); cả hai thỏa QᵀQ=I₂. |
| M03 | Tổng hợp | Bài 3, tr.28 — Trị riêng; tr.29 — v1; tr.30 — v2 | Lambda=(3,1); sigma=(sqrt(3),1); v1=(1,1)/sqrt(2), v2=(-1,1)/sqrt(2); quan hệ sigma=sqrt(lambda). |
| M04 | Tổng hợp | Bài 3, tr.53 — Diễn giải hình học; tr.60 — Sigma bằng 0; tr.70 — Xấp xỉ hạng thấp | Ba giai đoạn Vᵀ→Sigma→U + mất hướng khi sigma_i=0 + công thức A_k. |
| M05 | Tổng hợp | Bài 3, tr.23 — Bước 1; tr.24 — Bước 2–3; tr.25 — Bước 4 | Trị riêng/vectơ riêng AᵀA → sigma_i → u_i khi sigma_i>0 → mở rộng cơ sở → lập U,V,Sigma và kiểm tra đẳng thức. |

## Câu hỏi cần phối hợp nhiều chunk

Năm câu M01–M05 đều có ba trang tham chiếu. Trong cấu hình chia theo trang, mỗi trang là chunk riêng. M01 kết hợp định nghĩa, công thức trực giao hóa và chuẩn hóa; M02 so sánh phép quay với phép phản xạ và chứng minh; M04 kết hợp hình học, suy biến và nén ảnh; M05 gồm giải thuật bốn bước trên ba slide. Bốn câu này có các ý bắt buộc phân tán rõ, nên vượt yêu cầu tối thiểu ba câu nhiều thành phần. M03 là trường hợp tính toán cần nối ba bước tìm trị riêng và hai vectơ riêng; câu hỏi đã cung cấp ma trận A để đủ dữ kiện. Không đánh đồng “có ba nhãn” với “mọi chiến lược đều phải lấy đúng ba chunk”: chunk lớn hoặc nội dung lặp có thể cung cấp nhiều ý trong một chunk.

## Kiểm tra công thức và quy tắc chấm

Đã đối chiếu text layer của cả 139 trang và đọc đầy đủ các trang chuẩn được chọn. Đã render và quan sát trực tiếp 11 trang có công thức/matrix quan trọng: Bài 1 tr.26; Bài 2 tr.13,24; Bài 3 tr.23–25,28–30,63,70. Các ảnh kiểm tra nằm trong `tmp/report/svd_ground_truth_render/`. Chưa tuyên bố kiểm định hình ảnh toàn bộ 139 trang. Text trích xuất giữ chữ nhưng làm mất bố cục hai chiều của một số ma trận; hình PDF là căn cứ khi dấu hoặc vị trí phần tử không rõ.

- Bài 3 tr.51 có lỗi câu chữ “các vectơ v_i là trị riêng”; phương trình trên slide và giải thích tr.66 cho thấy phải là **vectơ riêng** của AᵀA, với **trị riêng** sigma_i². Đáp án chuẩn dùng thuật ngữ đúng, không sao chép lỗi này.
- Vectơ riêng có thể đổi dấu. Với M03, v2=(1,-1)/sqrt(2) cũng đúng; nếu trình bày cả U và V thì cần đổi dấu cột tương ứng để giữ A=U Sigma Vᵀ.
- Công thức u_i=A v_i/sigma_i chỉ dùng khi sigma_i>0. Không chấp nhận phép chia cho 0 trong M05.
- “Quay hệ trục” là cách diễn đạt trực giác trên slide. “Biến đổi trực giao/đổi cơ sở trực chuẩn” chính xác hơn, vì ma trận trực giao cũng có thể biểu diễn phản xạ; không ép đáp án phải gọi mọi U,V là phép quay thuần túy.
- Nén ảnh trong bộ câu hỏi chỉ dựa trên cấu trúc ma trận và trị kỳ dị. Không tự bổ sung khẳng định về phương sai/PCA nếu context không có dữ liệu đã được trung tâm hóa.
- Citation đúng khi source/page tồn tại và nội dung trang/chunk thực sự hỗ trợ mệnh đề được gắn. Một citation hợp lệ về cú pháp nhưng không chứa ý được khẳng định không được chấm chính xác.

## Giới hạn phương pháp

Bộ nhãn hiện do một lượt người/agent chú giải, chưa có đánh giá độc lập hoặc thống kê đồng thuận. Bộ 15 câu là kiểm thử có chủ đích theo yêu cầu học phần, không đủ để suy rộng cho mọi câu hỏi đại số tuyến tính. Những trang lặp và việc dùng bộ trang tham chiếu hữu hạn có thể làm metrics trang thấp hơn khả năng trả lời thực tế; báo cáo phải nêu hạn chế này, giữ nguyên nhãn đã chốt và trình bày chất lượng câu trả lời cùng retrieval metrics.
