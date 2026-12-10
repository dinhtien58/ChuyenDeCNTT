# Đối chiếu Project 1 với tài liệu học phần

Tài liệu đã đối chiếu:
- `chuyendeCNTTbuoi2.ipynb` – Buổi 2: chia chunk cơ bản, SentenceTransformer, FAISS và truy xuất Top-K.
- `semanticsearch.ipynb` – Semantic Search, cosine similarity, FAISS `IndexFlatIP`.
- `Buoi3_hybridsearch.ipynb` – BM25, FAISS, Hybrid Search, RRF và Precision/Recall.
- `Buoi4_ChuyenDeCNTT.pdf` và `Buoi4_Chunking_HybridRAG` – ba chiến lược Chunking và pipeline so sánh.
- `Project_ChuyenDeCNTT.pdf` – yêu cầu nghiệm thu Project 1.

## 1. Phân biệt đơn vị trang và đơn vị chunk

Buổi 4 dùng `extract_pdf_pages()` để đọc từng trang, trả về các phần tử `{page, text}`. Các hàm Fixed-size và Recursive sau đó lặp qua từng phần tử trang và tiếp tục chia `page_item["text"]`. Semantic cũng gom câu và tính ranh giới riêng trong từng trang. Do đó:

- Đọc theo trang: để giữ `source`, `page` và truy vết citation.
- Chunk: đơn vị nhỏ hơn được embedding, index, retrieval và đưa vào LLM.
- Không đồng nhất `1 trang A4 = 1 chunk` trong ba chiến lược gốc của Buổi 4.
- Project có thể bổ sung Page-based như một phương án thực nghiệm riêng: mỗi trang PDF là một chunk, không cắt/ghép qua trang. Phương án này vẫn giữ `source`, `page`, `section`, `strategy`.
- Nếu một trang có nhiều heading, trường `section` của Page-based lưu danh sách heading được nhận diện trên trang.

## 2. Ba chiến lược theo code Buổi 4

### 2.1 Fixed-size Chunking

Code thực hành: `chunk_size=500`, `overlap=100`. Đơn vị là **ký tự**, không phải token. `step = chunk_size - overlap = 400`. Ví dụ các đoạn trong cùng một trang: `[0:500]`, `[400:900]`, `[800:1300]`. Đây là baseline đơn giản, có thể cắt giữa câu hoặc ý.

### 2.2 Recursive Chunking

Code thực hành: `chunk_size=500`, `chunk_overlap=100`, `length_function=len`, `keep_separator=True`, thứ tự separators:

1. `\n\n` – ranh giới đoạn văn.
2. `\n` – ranh giới dòng.
3. `. ` – ranh giới câu theo dấu chấm.
4. dấu cách – ranh giới từ.
5. chuỗi rỗng – cuối cùng mới chia theo ký tự.

Recursive vẫn có giới hạn kích thước như Fixed-size nhưng cố gắng chọn điểm cắt tự nhiên hơn.

### 2.3 Semantic Chunking

Code thực hành Buổi 4:

- Tách văn bản thành câu bằng dấu `.`, `?`, `!`.
- Tạo embedding cho từng câu bằng SentenceTransformer.
- Vì embedding đã chuẩn hóa, dot product giữa hai câu liên tiếp tương đương cosine similarity.
- `distance = 1 - similarity`; distance lớn biểu thị khả năng thay đổi chủ đề cao hơn.
- Ngưỡng breakpoint là percentile 80 của danh sách distance.
- Chỉ ngắt tại semantic breakpoint khi chunk hiện tại đã đạt ít nhất 250 ký tự.
- Nếu thêm câu tiếp theo làm chunk vượt 900 ký tự thì ngắt để giới hạn độ dài.

Semantic không dùng overlap cố định như Fixed-size/Recursive. Các giá trị 80/250/900 là cấu hình của notebook mẫu, không phải hằng số đúng cho mọi corpus.

### 2.4 Các thí nghiệm bổ sung trong Project 1

Ngoài baseline Fixed-size/Recursive 500/100, ứng dụng có thể tạo thêm 1000/200 để kiểm tra ảnh hưởng của chunk lớn. Đây là cấu hình do đồ án đề xuất, không phải thông số gốc trong notebook Buổi 4. Page-based (một trang PDF = một chunk) cũng là phương án bổ sung để đối chiếu tác động của việc giữ nguyên đơn vị trang. Khi phân tích cần nêu cả ưu điểm giữ ngữ cảnh/truy vết và hạn chế trang dài, nhiều chủ đề hoặc embedding đầu vào bị giới hạn độ dài.

## 3. Embedding và Retrieval theo các buổi học

- Buổi 2: notebook minh họa `split_text(..., chunk_size=500)` không overlap; dùng `all-MiniLM-L6-v2`, chuẩn hóa vector và FAISS `IndexFlatIP`, truy xuất Top-3.
- Buổi 3: notebook dùng `distiluse-base-multilingual-cased` (ghi chú hỗ trợ tiếng Việt), BM25Okapi và FAISS `IndexFlatIP`; kết hợp bằng RRF.
- Buổi 4: notebook minh họa `all-MiniLM-L6-v2` trên tài liệu tiếng Anh, tạo BM25/FAISS riêng cho từng chiến lược Chunking rồi chạy Hybrid Search.

Trong đồ án này, mặc định được ghi rõ là `distiluse-base-multilingual-cased-v2`. Model card v2 liệt kê tiếng Việt; alias không phiên bản trong notebook gốc không đủ để khẳng định danh sách ngôn ngữ. Đây là điều chỉnh của dự án cho corpus Việt/Anh, không thay mô hình trong notebook nguồn. Giữ **cùng một embedding model** cho toàn bộ chiến lược trong một lần so sánh; không đổi model giữa Fixed-size, Recursive và Semantic. Instance thực chạy có 512 chiều và giới hạn đầu vào 128 token của tokenizer; thống kê chunk vượt giới hạn được lưu để phân tích khả năng cắt ngắn.

## 4. Hybrid Search theo Buổi 3/Buổi 4 và đề cương Project

- BM25: Keyword Search trên token đã chuẩn hóa chữ thường.
- FAISS: Semantic Search trên embedding đã normalize; `IndexFlatIP` dùng inner product để xếp hạng.
- RRF: hợp nhất theo thứ hạng, không cộng trực tiếp raw BM25 score với cosine score.
- Cấu hình tham khảo trong đề cương: BM25 Top-8 + FAISS Top-8 → RRF (`rrf_k=60`) → Top-3 hoặc Top-5. Project này dùng Top-3 làm baseline.
- BM25 và FAISS phải xây dựng từ cùng một danh sách chunk và cùng định danh chunk; trong code, index trong danh sách tương ứng với `chunk_id`.

## 5. Yêu cầu Project 1 cần chứng minh

1. Có tối thiểu 2 PDF và khoảng 30 trang nội dung trở lên.
2. Đọc PDF theo từng trang; làm sạch khoảng trắng, dòng trống, từ bị ngắt dòng.
3. Mỗi chunk lưu ít nhất `chunk_id`, `text`, `source`, `page`, `section`, `strategy`.
4. Có ít nhất hai chiến lược Chunking; đồ án triển khai cả ba chiến lược theo Buổi 4.
5. Hiển thị Top-K chunk, citation tài liệu/chương/mục/trang, số chunk, độ dài trung bình và thời gian truy vấn.
6. Có ít nhất 15 câu hỏi: 5 keyword, 5 semantic, 5 multi-information; gán ground truth source/page/section.
7. Báo cáo Precision@3, Recall@3; có thể bổ sung Hit@3, MRR, nDCG, thời gian và kích thước context.
8. Có ít nhất 3 câu hỏi nhiều thành phần cần nhiều chunk; phân tích chunk quá nhỏ, quá lớn, overlap trùng lặp; kết luận dựa trên metrics và chất lượng câu trả lời.

## 6. Cấu hình baseline đề xuất cho lần chạy đầu

| Chiến lược | Cấu hình baseline |
|---|---|
| Fixed-size | 500 ký tự, overlap 100, step 400 (baseline Buổi 4) |
| Recursive | 500 ký tự, overlap 100, separators như Buổi 4 (baseline Buổi 4) |
| Semantic | percentile 80, min 250, max 900 ký tự (baseline Buổi 4) |
| Fixed-size / Recursive | 1000 ký tự, overlap 200 (thí nghiệm bổ sung) |
| Page-based | 1 trang PDF = 1 chunk (thí nghiệm bổ sung) |
| Retrieval | BM25 Top-8 + FAISS Top-8 → RRF k=60 → Top-3 |
| Embedding | `distiluse-base-multilingual-cased-v2` cho corpus Việt/Anh |

Sau khi có baseline, so sánh thêm 1000/200 và Page-based. Các cấu hình phụ không thay thế baseline của notebook Buổi 4.
