# Căn cứ soạn báo cáo Project 1

Ngày kiểm tra: 08/12/2026. Đây là ghi chú phục vụ tác giả báo cáo; không phải kết quả thực nghiệm.

## 1. Phạm vi và cấu trúc phù hợp đề bài

PDF đề bài đã được đối chiếu từ bản Downloads và bản trong dự án, cùng SHA256. Trang 3–4 chứa yêu cầu kỹ thuật chung; trang 5 chứa yêu cầu riêng Project 1; trang 9 liệt kê sản phẩm. Báo cáo PDF khuyến nghị 8–15 trang, slide 8–12 trang, video demo 5–8 phút hoặc web chạy được. Không bắt buộc huấn luyện mô hình từ đầu.

Đề xuất 15 trang toàn tệp, theo cấu trúc tiểu luận trước:

| Trang dự kiến | Nội dung cần có | Bằng chứng cần đưa vào |
|---|---|---|
| 1 | Bìa trường, học phần Chuyên đề CNTT, Project 1, tên đề tài, thông tin người thực hiện | Không tự suy tên GV từ học phần Xử lý ảnh |
| 2 | Tóm tắt, mục lục rút gọn, từ viết tắt | Một đoạn nêu mục tiêu, pipeline, kết quả thực chạy và giới hạn |
| 3 | Chương 1. Bài toán, mục tiêu, phạm vi và yêu cầu nghiệm thu | Ma trận yêu cầu → chức năng/file → chứng cứ |
| 4 | Chương 2. Dữ liệu và tiền xử lý | Danh sách PDF, nguồn, số trang vật lý/sử dụng, OCR, quyền sử dụng |
| 5 | Metadata và cơ sở lý thuyết RAG | Schema chunk, trang PDF tính từ 1, sơ đồ pipeline |
| 6 | Các chiến lược chunking | Fixed/Recursive 500/100, Semantic 80/250/900; bổ sung 1000/200, page-based |
| 7 | Hybrid Search và sinh câu trả lời | BM25, FAISS IndexFlatIP, normalize, RRF k60, Top8→Top3, prompt và citation |
| 8 | Chương 3. Thiết kế và cài đặt ứng dụng | Module map, giao diện thật, luồng sử dụng, cấu hình secrets |
| 9 | Chương 4. Thiết kế thực nghiệm | 15 câu, 5/5/5, nhãn source/page/section, điều kiện kiểm soát, công thức metrics |
| 10 | Kết quả định lượng | Bảng 6 cấu hình, số chunk/độ dài, Precision/Recall/Hit/MRR/nDCG/thời gian/context |
| 11 | Phân tích kết quả theo loại câu hỏi | Biểu đồ hoặc bảng, phân biệt retrieval theo trang với chất lượng chunk |
| 12 | Chương 5. Trường hợp tốt, thất bại, khác biệt rõ giữa chiến lược | Câu hỏi, top3 và bằng chứng context; ít nhất 3 câu nhiều thành phần |
| 13 | Đánh giá câu trả lời và phân tích chunk nhỏ/lớn/overlap | Rubric đúng/đủ/bám nguồn/citation; điểm chỉ khi đã đọc output và nguồn |
| 14 | Kết luận, hạn chế và hướng phát triển | Kết luận trong giới hạn bộ 15 câu, OCR, model truncation, nhãn trang |
| 15 | Hướng dẫn tái lập, sản phẩm, tài liệu tham khảo | Command CLI, đường dẫn CSV/JSON, nguồn học thuật và tài liệu học phần |

## 2. Những nhận định có thể viết từ mã nguồn

- Dự án là ứng dụng Streamlit; các tab hỏi đáp, so sánh chunking, đánh giá retrieval, dữ liệu/chunk; không gọi là web triển khai công khai nếu chưa có link.
- PDF được đọc riêng từng trang. Có làm sạch khoảng trắng, dòng trống, nối từ ngắt dòng bằng gạch nối và fallback Tesseract cho trang ít text.
- Các chiến lược có cùng schema tối thiểu: chunk_id, text, source, page, section, strategy. BM25 và FAISS dùng cùng danh sách chunk theo từng cấu hình. chunk_id liên tục theo cấu hình, không phải khóa toàn cục xuyên cấu hình.
- Kích thước chunk dùng ký tự Python, không phải token. Fixed 500/100 có bước dịch 400; 1000/200 có bước dịch 800.
- Recursive ưu tiên ranh giới đoạn, dòng, câu, khoảng trắng rồi ký tự. Overlap là mức cấu hình tối đa của splitter, không bảo đảm mọi cặp chunk đều trùng chính xác 100/200 ký tự.
- Semantic xét khoảng cách cosine giữa các câu liền kề, ngưỡng percentile 80 và min/max ký tự 250/900; không có overlap cố định.
- Page-based là đối chứng mở rộng riêng, một trang một chunk. Không mô tả mọi cách đọc PDF theo trang như page-based chunking.
- IndexFlatIP là tìm kiếm vector chính xác; với vector normalize cả tài liệu và câu hỏi, inner product tương đương cosine. Không gọi là ANN cho cấu hình Flat.
- RRF hợp nhất thứ hạng, không cộng trực tiếp điểm BM25 với cosine. BM25 top8 và FAISS top8, k RRF60, context baseline top3.
- Sinh câu trả lời gọi Gemini qua google-genai. Tên model cấu hình không chứng minh API đã chạy thành công; phải lưu output nếu nêu đánh giá câu trả lời.
- Prompt yêu cầu chỉ dựa context, báo thiếu thông tin và gắn citation theo ý. Đây là quy tắc hướng dẫn, không phải bảo đảm loại hết hallucination.
- Chưa có benchmark RAM tối đa, lưu index lâu dài hoặc đánh giá trên corpus ngoài tài liệu học phần. Không dùng các cụm “độ chính xác cao”, “tối ưu”, “sẵn sàng triển khai” nếu chỉ có kiểm tra chức năng.

## 3. Dữ liệu và câu hỏi hiện có

MANIFEST hiện có 6 PDF, tổng 46 trang vật lý: Buoi2_SemanticSearch_Lab 2; Buoi3_ChuyenDeCNTT 7; Buoi3_HybridSearch_Lab 4; Buoi4_Chunking_HybridRAG_Code 13; Buoi4_ChuyenDeCNTT 11; Project_ChuyenDeCNTT 9. Phải phân biệt tổng trang vật lý với trang nội dung thực lấy được; cần OCR cho slide ảnh. Các PDF lab là bản xuất từ notebook; không gọi là tài liệu nguồn độc lập với notebook gốc. Đề bài cũng nằm trong corpus, nên có câu hỏi về chính tiêu chí nghiệm thu; cần công khai điều này, không suy rộng bộ câu hỏi sang các môn khác.

Bộ câu hỏi đủ 15 câu chia 5 Keyword, 5 Semantic, 5 Multi-information. Sau rà soát nhãn trực quan: M01 cần Buổi4 trang5+6; M02 cần Buổi3 trang5 + Project trang4 + Buổi4 trang9; M03 cần slide trang8 + code trang3+4; M04 cần Project trang3+4 + Buổi4 trang10; M05 cần Project trang4 + Lab buổi3 trang3 (Cell21 Precision/Recall), không phải trang1 trong nhãn cũ. K05 hằng số rrf_k60 ở lab trang2; K03 thêm code trang4 chứa np.percentile; K01 câu hỏi được ghi rõ chunk_size500 để xác định step. Bằng chứng rà soát ở `evaluation/GROUND_TRUTH_REVIEW.md`. Các câu multi-information là ứng viên chứng minh yêu cầu ≥3 câu cần nhiều chunk; phải kiểm tra top3 thực tế có đủ thông tin, không chỉ đếm nhãn.

Lưu ý phương pháp: ground truth theo trang có thể đánh dấu một chunk là liên quan dù chính chunk đó không chứa ý cần trả lời. Nhãn nhiều trang có thể là các nguồn thay thế hoặc các bằng chứng cùng bắt buộc; không được mặc định tất cả đều bắt buộc nếu câu hỏi chỉ cần một nguồn. Không dùng Recall trang để kết luận câu trả lời đầy đủ mà chưa đọc nội dung.

## 4. Nguồn học thuật đã xác minh

1. Patrick Lewis et al. “Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks.” NeurIPS 2020. https://papers.neurips.cc/paper/2020/hash/6b493230205f780e1bc26945df7481e5-Abstract.html — căn cứ khái niệm kết hợp bộ nhớ tham số với truy xuất ngoài; không dùng kết quả bài báo làm thành tích của dự án.
2. Nils Reimers and Iryna Gurevych. “Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks.” EMNLP-IJCNLP 2019. https://arxiv.org/abs/1908.10084 — căn cứ sentence embedding và cosine; không sao chép con số tốc độ trong paper sang máy dự án.
3. Gordon V. Cormack, Charles L. A. Clarke, Stefan Büttcher. “Reciprocal Rank Fusion outperforms Condorcet and individual Rank Learning Methods.” SIGIR 2009, 758–759. DOI 10.1145/1571941.1572114. Bản tác giả: https://cormack.uwaterloo.ca/cormack/cormacksigir09-rrf.pdf — công thức RRF và tham số k60 là lựa chọn tham khảo.
4. FAISS chính thức. “MetricType and distances.” https://github.com/facebookresearch/faiss/wiki/MetricType-and-distances — phải normalize query lẫn database để dùng inner product như cosine.
5. FAISS chính thức. “Faiss indexes.” https://github.com/facebookresearch/faiss/wiki/Faiss-indexes — IndexFlatIP exact, khoảng 4*d bytes/vector, chưa tính metadata/BM25.
6. Sentence Transformers. “Pretrained Models.” https://sbert.net/docs/sentence_transformer/pretrained_models.html — bảng ngôn ngữ; v1 chỉ 15 ngôn ngữ và không có tiếng Việt, v2 hỗ trợ 50+. Cần xác minh alias distiluse-base-multilingual-cased đang resolve đến model nào; không mặc định alias hỗ trợ tiếng Việt.
7. Model cards v1/v2: https://huggingface.co/sentence-transformers/distiluse-base-multilingual-cased-v1 và https://huggingface.co/sentence-transformers/distiluse-base-multilingual-cased-v2. Phải lấy dimension/max_seq_length từ instance thực tế trong run metadata.

Ngày truy cập nguồn web: 08/12/2026. Trong báo cáo chính có thể dùng hệ thống trích dẫn số [1]… và danh mục đầy đủ như reference XLA; hoặc footnote nếu tác giả chọn định dạng formal mặc định của kỹ năng Documents.

## 5. Reference hình thức từ báo cáo nhận dạng biển số

Đã tìm đúng dự án cũ: `C:/Users/ACER/Documents/ths_xu_ly_anh/-Thac_Si-Xu_Ly_Anh/output/`.

- `Tieu_luan_XLA_2026_da_bien_tap.docx`: reference biên tập bám mã/bằng chứng, bố cục 5 chương + phụ lục + tài liệu tham khảo. Bìa: Trường Đại học Giao thông Vận tải; Khoa CNTT; Bộ môn Kỹ thuật phần mềm và Hệ thống số; tiểu luận kết thúc học phần; lớp Cao học CNTT năm học 2026. Họ tên/MHV còn để trống ở reference, không có dữ kiện để tự điền. GV TS Nguyễn Hiếu Cường là của môn Xử lý ảnh, chưa được xác nhận là GV Chuyên đề CNTT.
- `Tieu_luan_XLA_2026_muc_luc_tu_dong.docx`: có native TOC; nội dung cũ gồm cả kết quả chưa xác minh, chỉ dùng tham khảo style/cấu trúc, không dùng sao chép tuyên bố.
- Khổ A4 11906×16838 twips. Lề trái1417 (~2,5cm); trên/phải/dưới1134 (~2cm). Font Times New Roman13pt; thân căn đều; after5pt. Heading1 đen bold14pt, centered ở bản mục lục; Heading2 bold13pt, left. Header/footer cách mép1,27cm; bìa khác trang đầu.

## 6. Runtime tạo và render tài liệu

- Python bundled: `C:/Users/ACER/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe` (3.12.14). Đã xác nhận có python-docx, pypdf, pdf2image, reportlab, PIL; không có matplotlib.
- Runtime metadata: `C:/Users/ACER/.cache/codex-runtimes/codex-primary-runtime/runtime.json`, libreOfficeVersion=null trên Windows.
- Poppler bundled: `C:/Users/ACER/.cache/codex-runtimes/codex-primary-runtime/dependencies/native/poppler/Library/bin/` gồm pdftoppm.exe, pdfinfo.exe.
- Renderer: `C:/Users/ACER/.codex/plugins/cache/openai-primary-runtime/documents/26.1205.12249/skills/documents/render_docx.py`.
- Prior project có fallback đã dùng: `tmp/review/export_word.ps1` tạo Word.Application COM ẩn, mở read-only, Repaginate, ExportAsFixedFormat PDF; `tmp/review/render_word_pdf.py` dùng packaged renderer.rasterize sau khi thay riêng convert_to_pdf bằng PDF đã xuất. Đã có script mới tương tự ở `tmp/print_samples/render_final.py` dùng đúng skill version hiện tại. Không có bundled LibreOffice, không cần cài GUI/admin.
- Có `C:/Program Files (x86)/7-Zip/7z.exe` phục vụ extract Tesseract portable.

## 7. OCR portable đã chuẩn bị và kiểm tra

Đã tải bản Windows từ liên kết chính thức được UB Mannheim trỏ tới: https://github.com/tesseract-ocr/tesseract/releases/download/5.5.3/tesseract-ocr-w64-setup-5.5.3.20260724.exe. Chỉ giải nén NSIS bằng 7-Zip, không chạy installer và không sửa cấu hình toàn máy. Bản giải nén nằm ở `.tools/tesseract/`, cần giữ các DLL đi kèm. Binary chạy `--version` trả v5.5.3.20260724; `--list-langs` trả eng và vie.

Language models tải từ https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/vie.traineddata và https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/eng.traineddata. Installer có sẵn eng và có thể ghi đè bản đã tải trong thao tác giải nén; hash bên dưới là dữ liệu cuối thực dùng.

| File | SHA256 |
|---|---|
| tesseract.exe | c66f0f12ed76f6aa455dac97684bbc86756d6a732380bbee09122454cfda3f420 |
| tessdata/eng.traineddata | 7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2 |
| tessdata/vie.traineddata | 79df64caf7bcfb2a27df5042ecb6121e196eada34da774956995747636d5bfa1 |
| installer trong tmp/tools | bee9e3434bd94fd65387d9be28cd467a41f61b1275383b55b0f59a1331270ae4 |

Kiểm tra Buoi4_ChuyenDeCNTT.pdf trang5 ở zoom2, vie+eng, psm6: exit0, nhận được tiêu đề Fixed-size và nội dung overlap; sơ đồ nhiều cột làm lẫn thứ tự chữ và một số từ bị nhận sai. Đây chỉ là kiểm tra công cụ, chưa phải đánh giá accuracy OCR. Không sửa văn bản OCR bằng suy đoán khi lập ground truth.
