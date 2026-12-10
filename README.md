# Learning Document QA Assistant – Project 1

**Đề tài:** Xây dựng hệ thống trợ lý hỏi đáp tài liệu học tập sử dụng Hybrid Search và đánh giá ảnh hưởng của các chiến lược Chunking trong mô hình RAG.

Ứng dụng được xây dựng dựa trên kiến thức và code thực hành của học phần:
- Buổi 2: Semantic Search, SentenceTransformer, FAISS và RAG.
- Buổi 3: BM25, Semantic Search, Hybrid Search, RRF, Precision/Recall.
- Buổi 4: Fixed-size, Recursive, Semantic Chunking và metadata.

## Bộ sản phẩm nộp bài

Kho mã nguồn: [dinhtien58/ChuyenDeCNTT](https://github.com/dinhtien58/ChuyenDeCNTT).
Trạng thái các tệp hiện có được đối chiếu ngày 11/12/2026; báo cáo chính dùng bộ ba bài giảng SVD.

| STT | Sản phẩm | Vị trí và trạng thái |
|---|---|---|
| 1 | Mã nguồn ứng dụng | `app.py`, `src/`, `requirements.txt`, `tests/`. API key được cấu hình riêng trong `.env` hoặc giao diện; `.env` không đưa lên Git. |
| 2 | Link hoặc video demo 5–8 phút | Đã có [kịch bản demo](docs/DEMO_SCRIPT.md). Chưa có link web công khai hoặc video demo trong bộ tệp hiện tại; cần bổ sung luồng sử dụng, nguồn trích dẫn và ít nhất một trường hợp thất bại. |
| 3 | Notebook/script xử lý dữ liệu | [Notebook](notebooks/experiments.ipynb), [script thực nghiệm](scripts/run_experiments.py), [script cho corpus SVD](scripts/run_svd_experiments.py). Các bước đọc/làm sạch, chunking, embedding, BM25/FAISS, RRF và đánh giá sử dụng các module trong `src/`. |
| 4 | Báo cáo PDF | [Báo cáo SVD](output/report/Bao_cao_Project_1_SVD_Day_du_minh_chung.pdf): phần chính 15 trang và phụ lục minh chứng; có kèm bản Word trong cùng thư mục. |
| 5 | Câu hỏi và kết quả đánh giá CSV | [15 câu hỏi SVD](evaluation/svd/questions.csv), ground truth gồm source/page/section; [metrics chi tiết](evaluation/svd/results/retrieval_results.csv), [bảng tổng hợp](evaluation/svd/results/summary.csv). |
| 6 | Slide trình bày 8–12 slide | Chưa có slide trình bày của đồ án trong bộ tệp hiện tại. PDF bài giảng trong corpus là dữ liệu đầu vào, không thay thế slide bảo vệ. |
| 7 | README | Hướng dẫn cài đặt, cấu hình API key, chạy ứng dụng và tái lập thực nghiệm nằm trong tài liệu này. |

Chỉ sao chép `.env.example` thành `.env` trên máy chạy và tự điền key. Không thêm `.env`, file secrets, môi trường Python, công cụ OCR portable hoặc thư mục tạm vào commit.

## 1. Cấu trúc thư mục

```text
hybrid_rag_learning_assistant/
├── app.py
├── requirements.txt
├── .env.example
├── src/
│   ├── pdf_loader.py
│   ├── chunking.py
│   ├── retrieval.py
│   ├── rag.py
│   └── evaluation.py
├── data/
│   ├── svd_corpus/             # 3 bài giảng SVD, corpus chính của báo cáo
│   └── sample_corpus/          # tài liệu học phần cũ để tham khảo
├── evaluation/
│   ├── questions.csv
│   ├── svd/                    # câu hỏi và kết quả riêng cho SVD
│   ├── answer_quality_template.csv
│   └── README.md
├── notebooks/
│   └── experiments.ipynb
├── source_materials/
└── docs/
    └── REPORT_TEMPLATE.md
```

## 2. Các lựa chọn Chunking – đơn vị là ký tự, không phải token

Ứng dụng giữ nguyên baseline theo code thực hành Buổi 4 và bổ sung hai phương án thử nghiệm theo yêu cầu Project 1:

| Lựa chọn trong ứng dụng | Cấu hình | Vai trò |
|---|---|---|
| Fixed-size (500/100) | 500 ký tự, overlap 100, step 400 | Baseline theo Buổi 4 |
| Recursive (500/100) | 500 ký tự, overlap 100 | Baseline theo Buổi 4, ưu tiên ranh giới tự nhiên |
| Fixed-size (1000/200) | 1000 ký tự, overlap 200, step 800 | Thí nghiệm chunk lớn |
| Recursive (1000/200) | 1000 ký tự, overlap 200 | Thí nghiệm chunk lớn, ưu tiên ranh giới tự nhiên |
| Semantic (80/250/900) | percentile 80, min 250, max 900 ký tự | Baseline Semantic theo Buổi 4 |
| Page-based (1 trang/chunk) | Mỗi trang PDF là một chunk, không overlap | Phương án do đồ án bổ sung để so sánh |

Trong thanh bên, chọn các phương án cần tạo bằng danh sách **Phương án chia đoạn**. Mặc định chỉ tạo Fixed-size và Recursive 500/100 để giảm thời gian và RAM. Semantic hiển thị là **Semantic (tùy chỉnh)**; cấu hình thực tế được lưu ở tab dữ liệu. Để so sánh theo đề 1, chọn ít nhất hai phương án.

### Fixed-size và Recursive

- Với 500/100: Chunk 1 là ký tự 0–499; Chunk 2 là 400–899; Chunk 3 là 800–1299. `step = 500 - 100 = 400`.
- Với 1000/200: bước dịch là `1000 - 200 = 800`; đây là cấu hình thử nghiệm bổ sung, không phải cấu hình gốc của giảng viên.
- Overlap giữ một phần ngữ cảnh giữa hai chunk liền kề, nhưng có thể làm tăng số chunk và nội dung trùng lặp.
- Recursive dùng cùng kích thước/overlap nhưng ưu tiên separator theo thứ tự `\n\n`, `\n`, `. `, khoảng trắng, ký tự.

### Semantic

- `breakpoint_percentile=80`: dùng percentile thứ 80 của semantic distance giữa các câu liên tiếp làm ngưỡng phân đoạn.
- `min_chars=250`: tránh tạo chunk quá ngắn.
- `max_chars=900`: giới hạn độ dài chunk.
- Semantic không dùng overlap cố định như Fixed-size/Recursive.

### Page-based: một trang PDF là một chunk

Page-based là phương án bổ sung, không thay thế ba chiến lược trong notebook Buổi 4. Mỗi trang được giữ nguyên thành một chunk; không cắt trang thành nhiều đoạn và không nối hai trang với nhau. Nếu một trang có nhiều heading được nhận diện, trường `section` lưu các heading trên trang để không bỏ mất thông tin mục.

Ưu điểm: citation theo trang đơn giản, không mất ranh giới trang, phù hợp kiểm tra nội dung theo slide/trang. Hạn chế: độ dài các trang không đồng đều; trang nhiều chữ có thể tạo chunk lớn, trộn nhiều ý. Embedding model có giới hạn độ dài đầu vào, vì vậy vector của trang dài có thể chỉ đại diện một phần đầu văn bản; cần đánh giá bằng BM25/FAISS và Retrieval metrics, không mặc định Page-based tốt hơn.

### Metadata không phụ thuộc chiến lược Chunking

Tất cả các phương án đều lưu tối thiểu `chunk_id`, `text`, `source`, `page`, `section`, `strategy`. Fixed-size, Recursive và Semantic cũng xử lý từng trang độc lập, không nối toàn bộ PDF thành một chuỗi; Page-based giữ toàn bộ trang trong một chunk. BM25 và FAISS được xây dựng từ cùng danh sách chunk của từng phương án để RRF hợp nhất đúng.

## 3. Mô hình Embedding

Mặc định: `distiluse-base-multilingual-cased-v2` (512 chiều, giới hạn đầu vào thực tế 128 token của tokenizer).

Lý do:
- Notebook buổi 3 dùng alias `distiluse-base-multilingual-cased`. Dự án chọn ID v2 rõ ràng vì [model card v2](https://huggingface.co/sentence-transformers/distiluse-base-multilingual-cased-v2) liệt kê tiếng Việt; không suy đoán hỗ trợ ngôn ngữ từ alias cũ.
- Giữ cùng v2 cho toàn bộ cấu hình trong một phép so sánh. Chunk dài hơn giới hạn tokenizer bị cắt ở bước embedding; văn bản đầy đủ vẫn được giữ cho BM25 và context. CSV thống kê ghi số chunk vượt giới hạn.

Lưu ý: code thực hành buổi 2 và buổi 4 cũng minh họa `all-MiniLM-L6-v2`. Nếu toàn bộ corpus và câu hỏi bằng tiếng Anh, có thể thử model này làm một thí nghiệm bổ sung. Không nên đổi model giữa ba chiến lược Chunking trong cùng một lượt so sánh.

## 4. Cấu hình Retrieval

- BM25 Top-8 candidates.
- FAISS Top-8 candidates.
- FAISS dùng `IndexFlatIP` với embedding đã normalize.
- RRF constant: `k=60`.
- Chọn Top-3 chunk làm context ban đầu.
- BM25 và FAISS dùng cùng một danh sách chunk và cùng chỉ số phần tử để RRF hợp nhất đúng.

Công thức:

`RRF(d) = Σ 1 / (k + rank_r(d))`

## 5. Cài đặt và chạy

Yêu cầu Python 3.10–3.12.

### Bước 1 – Tạo môi trường và cài thư viện

Windows PowerShell:

```bash
python -m venv .venv
.venv\\Scripts\\activate
pip install -r requirements.txt
```

macOS/Linux:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Bước 2 – Cài Tesseract OCR (để đọc PDF dạng slide/scan)

Ubuntu:

```bash
sudo apt-get update
sudo apt-get install tesseract-ocr tesseract-ocr-vie tesseract-ocr-eng
```

Windows: cài Tesseract OCR và bảo đảm `tesseract.exe` nằm trong PATH; cần có language data `vie` và `eng`.

Máy hiện tại đã có bản portable tại `.tools/tesseract/`, ứng dụng tự nhận diện. Có thể chuẩn bị lại bằng `powershell -File scripts/setup_ocr.ps1` (cần 7-Zip). Xem [nguồn, hash và hướng dẫn OCR](docs/OCR_SETUP.md). Không cần đưa binary OCR vào kho mã nguồn.

Nếu PDF có text layer sẵn, ứng dụng ưu tiên PyMuPDF và không cần OCR cho trang đó.

### Bước 3 – Cấu hình Gemini API key

```bash
copy .env.example .env
```

Mở `.env`, điền:

```env
GEMINI_API_KEY=YOUR_GEMINI_API_KEY
GEMINI_MODEL=gemini-3.5-flash-lite
EMBEDDING_MODEL=distiluse-base-multilingual-cased-v2
```

Không đưa API key lên GitHub và không hard-code API key trong notebook/source code.

### Bước 4 – Chạy ứng dụng

```bash
streamlit run app.py
```

Mở địa chỉ local do Streamlit hiển thị.

## 6. Cách sử dụng

1. Chọn **Bộ tài liệu mẫu** hoặc upload PDF. Mặc định là **SVD — 3 bài giảng do bạn cung cấp** khi có `data/svd_corpus/`; bộ **Học phần — Hybrid Search và Chunking** vẫn có thể chọn để tham khảo. Ba bản SVD được sao chép từ `output/Bai-giang-1.pdf`, `Bai-giang-2.pdf`, `Bai-giang-3.pdf` và có tổng cộng 139 trang PDF.
2. Chọn các phương án chia đoạn cần so sánh; mặc định là Fixed-size và Recursive 500/100.
3. Nhấn **Chuẩn bị tài liệu →** và theo dõi tiến độ đọc PDF, chia đoạn và embedding.
4. Vào tab **Hỏi đáp**, nhập câu hỏi và chọn một trong các phương án Chunking.
5. Mặc định dùng Hybrid Search: BM25 Top-8 + FAISS Top-8 → RRF → Top-3.
6. Mở từng kết quả để xem text, source, page, section, chunk_id.
7. Vào tab **So sánh Chunking** để chạy cùng một câu hỏi trên tất cả phương án đã tạo.
8. Vào tab **Đánh giá Retrieval** để chạy 15 câu hỏi đi kèm corpus đang nạp. SVD dùng `evaluation/svd/questions.csv`, học phần cũ dùng `evaluation/questions.csv`. Chỉ đổi lựa chọn ở thanh bên chưa thay corpus: cần nhấn **Chuẩn bị tài liệu →** để tạo chỉ mục mới. PDF tự upload cần CSV Ground Truth phù hợp với chính các PDF đó.
9. Vào **Dữ liệu & cấu hình** để chọn PDF, tìm tên chương/mục, xem từng trang đã đọc và tải PDF gốc đối chiếu citation.
10. Sau một câu trả lời, mở **Đánh giá câu trả lời để làm báo cáo**, đọc nguồn rồi chấm bốn tiêu chí và tải CSV. Kết quả lưu trong phiên và được xóa khi nạp corpus mới.

### Chạy lại thực nghiệm và xem báo cáo

Corpus SVD dùng cho báo cáo hiện tại:

```powershell
.venv/Scripts/python.exe -X utf8 scripts/run_svd_experiments.py
```

Lệnh này dùng `data/svd_corpus/`, `evaluation/svd/questions.csv`, lưu vào `evaluation/svd/results/`, đọc lớp văn bản PDF và không gọi LLM API. Có thể dùng lại cache đã kiểm hash bằng `--pages-cache evaluation/svd/results/pages.json`. Nếu chưa có model cục bộ, thêm `--allow-download`.

Corpus học phần cũ:

```powershell
.venv/Scripts/python.exe scripts/run_experiments.py --allow-download --repeats 3 --threads 4
```

Đã có model thì bỏ `--allow-download`; có thể dùng `--pages-cache evaluation/results/pages.json` để dùng lại văn bản/OCR đã kiểm hash. Script lưu toàn bộ kết quả tại `evaluation/results/`, không gọi LLM API. Xem [giải thích đánh giá](evaluation/README.md), [đối chiếu yêu cầu](docs/IMPLEMENTATION_REVIEW.md) và [kịch bản demo](docs/DEMO_SCRIPT.md).

Báo cáo SVD mới: [Word](output/report/Bao_cao_Project_1_SVD_Day_du_minh_chung.docx) và [PDF](output/report/Bao_cao_Project_1_SVD_Day_du_minh_chung.pdf). Phần chính dài 15 trang; phụ lục chép đủ 15 câu và Ground Truth, 270 kết quả truy xuất, 30 câu trả lời thật cùng nhận xét, ba ca phân tích và bằng chứng overlap. Người đọc không cần mở CSV để hiểu kết quả. CSV vẫn được giữ làm dữ liệu nộp kèm và tái lập theo đề. Bản mới giữ thông tin học viên/giảng viên trên bìa hiện có, không ghi đè báo cáo cũ. Mỗi bộ số liệu chỉ mô tả corpus và 15 câu tương ứng, không đại diện cho mọi giáo trình.

## 7. OCR và giới hạn dữ liệu mẫu

Bộ học phần cũ có cả PDF văn bản và PDF slide dạng ảnh. Ba bài giảng SVD có lớp văn bản nhưng công thức toán vẫn có thể mất ký hiệu hoặc thứ tự khi trích xuất. Với slide/scan, cần bật OCR và cài Tesseract. OCR có thể nhận dạng sai công thức, bảng hoặc chữ nhỏ; cần kiểm tra lại trang gốc trước khi dùng làm ground truth.

Các file notebook được xuất thêm thành PDF để có thể đưa vào corpus theo yêu cầu đọc PDF. Đây là bản xuất phục vụ truy xuất, không thay thế notebook gốc.

### Tài liệu lớn

Embedding được tạo theo lô 32 đoạn và thêm trực tiếp vào FAISS. Ứng dụng không giữ thêm ma trận embedding đầy đủ bên ngoài FAISS. Chỉ các phương án được chọn mới được chia đoạn và lập chỉ mục. Kết quả hỏi đáp được giữ trong phiên khi đổi tùy chọn; nạp thành công corpus mới sẽ xóa kết quả hỏi đáp và đánh giá cũ.

Các tối ưu này chưa biến ứng dụng thành pipeline xử lý dữ liệu ngoài RAM: file upload, văn bản trang, chunks và BM25 vẫn nằm trong RAM; chỉ mục mất khi kết thúc phiên. Chưa có benchmark dung lượng tối đa.

Lộ trình mở rộng: lưu PDF trên đĩa/object storage; xử lý theo job nền; cache OCR/chunks/vector theo hash nội dung và cấu hình; lưu FAISS cùng metadata để nạp lại; chỉ cập nhật tài liệu thay đổi. Với corpus lớn hơn, đo Recall và latency trước khi chọn IVF/PQ thay cho Flat. HNSW có thể tăng tốc nhưng thường tốn thêm RAM cho đồ thị.

Streamlit mặc định giới hạn upload 200 MB/file. Có thể cấu hình `server.maxUploadSize` trong `.streamlit/config.toml`, nhưng upload vẫn nằm trong bộ nhớ nên tăng giới hạn không giải quyết được RAM. Xem [Streamlit upload](https://docs.streamlit.io/knowledge-base/using-streamlit/where-file-uploader-store-when-deleted) và [các loại FAISS index](https://github.com/facebookresearch/faiss/wiki/Faiss-indexes).

### Kiểm tra hồi quy offline

```powershell
.venv/Scripts/python.exe -m unittest discover -s tests -v
```

Kiểm tra tính tương đương của FAISS khi nạp theo lô, các trạng thái giao diện và việc giữ câu trả lời qua lần chạy lại. Dùng embedding giả để tránh tải mô hình và gọi API; không thay thế đánh giá Retrieval trên corpus thật.

## 8. Phạm vi đánh giá

Mỗi corpus có bộ câu hỏi riêng gồm 15 câu. Bộ SVD ở `evaluation/svd/questions.csv`, nhãn tham chiếu ở `evaluation/svd/GROUND_TRUTH_REVIEW.md` và kết quả ở `evaluation/svd/results/`. Bộ học phần cũ được giữ tại `evaluation/questions.csv` và `evaluation/results/` để đối chiếu; không dùng kết quả đó làm bằng chứng cho ba PDF SVD. Mỗi bộ gồm:
- 5 Keyword.
- 5 Semantic.
- 5 Multi-information.

Ground truth theo `source + PDF page`. Chỉ số:
- Precision@3, Recall@3.
- Hit@3, MRR, nDCG@3.
- Retrieval time và context characters.

Kết quả học phần cũ đã lưu trong `evaluation/results/` (08/12/2026): 6 cấu hình × 3 phương pháp × 15 câu = 270 dòng. Trong thư mục kết quả tương ứng với mỗi corpus, xem `summary.csv`, `contexts.jsonl`, `run_metadata.json`; báo cáo Word/PDF trình bày các bằng chứng cần đọc trực tiếp. Khi phân tích cần xét:
- Chunk quá nhỏ: có thể mất ngữ cảnh và tạo nhiều đoạn.
- Chunk quá lớn: có thể chứa nhiều chủ đề, làm giảm độ tập trung; embedding có thể không bao quát hết văn bản dài.
- Page-based: giữ nguyên trang và metadata, nhưng độ dài trang không đồng đều và embedding có thể chỉ đại diện một phần trang dài.
- Overlap: giữ ngữ cảnh nhưng làm tăng chunk trùng lặp.
- Một ví dụ tốt, một ví dụ thất bại và một ví dụ ba chiến lược cho kết quả khác nhau.

## 10. An toàn thông tin

- `.env` đã nằm trong `.gitignore`.
- Không lưu API key trong source code.
- Không commit tài liệu học tập có bản quyền nếu chưa được phép chia sẻ.


## 11. Lưu ý về notebook nguồn

Notebook Buổi 2 được đưa vào `source_materials/` và xuất thành PDF sau khi thay API key dạng literal bằng `os.environ.get("GEMINI_API_KEY")`. Không sử dụng lại API key đã từng được ghi trực tiếp trong notebook gốc; nên thu hồi/đổi key đó trong Google AI Studio và tạo key mới lưu trong `.env`.
