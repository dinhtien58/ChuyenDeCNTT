# Tesseract OCR portable cho Windows

PDF bài giảng Buổi 3 và Buổi 4 có các trang dạng ảnh. Ứng dụng dùng Tesseract để đọc những trang có ít văn bản trong text layer. Công cụ được đặt cục bộ tại `.tools/tesseract/`; không cài vào Program Files, không chỉnh PATH và không chạy trình gỡ cài đặt.

## Chuẩn bị và kiểm tra

Máy cần 7-Zip (`7z.exe`). Script tự tìm trong Program Files, Program Files (x86) và PATH, hoặc nhận đường dẫn chỉ định. Chạy từ PowerShell tại thư mục dự án:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/setup_ocr.ps1 -WhatIf
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/setup_ocr.ps1
```

`-WhatIf` chỉ in kế hoạch, không tải và không thay đổi tệp. Có thể chỉ định bản 7-Zip có sẵn:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/setup_ocr.ps1 -SevenZipPath 'C:\Program Files (x86)\7-Zip\7z.exe'
```

Script lưu installer tại `tmp/tools/`, kiểm SHA256 trước khi giải nén bằng 7-Zip và kiểm hash `tesseract.exe` sau giải nén. Language models chỉ được chép vào `tessdata` sau khi hash khớp. Tệp đã có đúng hash được dùng lại. Script dừng nếu nguồn tải thay đổi hash, không tự bỏ qua kiểm tra. Mỗi URL language model trỏ nhánh main nhưng nội dung được khóa bằng SHA256 đã kiểm ngày 08/12/2026; nếu upstream thay đổi nội dung, cần cập nhật có chủ đích sau kiểm tra.

Các DLL được giải nén cùng Tesseract phải được giữ trong thư mục. Không chạy `tesseract-uninstall.exe` có trong bản giải nén. Để dùng Tesseract đặt nơi khác, cấu hình biến môi trường `TESSERACT_CMD` tới tesseract.exe; xem `.env.example` và cơ chế nhận diện trong `src/pdf_loader.py`.

## Nguồn và giấy phép

- Binary Windows: [Tesseract 5.5.3, official release](https://github.com/tesseract-ocr/tesseract/releases/tag/5.5.3), tệp `tesseract-ocr-w64-setup-5.5.3.20260724.exe`, được liên kết từ [UB Mannheim wiki](https://github.com/UB-Mannheim/tesseract/wiki). Tesseract dùng [Apache License 2.0](https://github.com/tesseract-ocr/tesseract/blob/main/LICENSE).
- Language models: [tesseract-ocr/tessdata_fast](https://github.com/tesseract-ocr/tessdata_fast), `eng.traineddata` và `vie.traineddata`, dùng [Apache License 2.0](https://github.com/tesseract-ocr/tessdata_fast/blob/main/LICENSE).
- DLL đi kèm bản Windows gồm nhiều thư viện với giấy phép riêng; nguồn gói và thông tin phân phối thuộc bản dựng UB Mannheim. Script tải và giải nén bản gốc để dùng cục bộ. Không coi giấy phép Apache của Tesseract là giấy phép duy nhất cho toàn bộ DLL.
- 7-Zip là công cụ có sẵn trên máy, không được script tải hoặc phân phối lại. [Thông tin giấy phép 7-Zip](https://www.7-zip.org/license.txt).

## Dấu vết phiên bản đã kiểm

| Thành phần | SHA256 |
|---|---|
| Installer 5.5.3.20260724 | `bee9e3434bd94fd65387d9be28cd467a41f61b1275383b55b0f59a1331270ae4` |
| tesseract.exe | `c66f0f12ed76f6aa455dac97684bbc86756d6a732380bbee09122454cfda3f420` |
| eng.traineddata | `7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2` |
| vie.traineddata | `79df64caf7bcfb2a27df5042ecb6121e196eada34da774956995747636d5bfa1` |

Đã thực hiện thủ công đúng luồng tải, kiểm hash, giải nén và gọi binary trước khi viết script. Binary trả `tesseract v5.5.3.20260724`, `--list-langs` có eng và vie; OCR thử Buoi4_ChuyenDeCNTT.pdf trang 5, zoom 2, `vie+eng`, `--psm 6` trả exit 0. Đã kiểm chế độ `-WhatIf` của script sau khi viết.

Kết quả này xác nhận công cụ hoạt động, không xác nhận độ chính xác OCR. Slide chứa sơ đồ, nhiều cột và công thức có thể bị sai thứ tự đọc hoặc nhận nhầm ký tự. Cần đối chiếu trang gốc khi gán ground truth và chấm citation. Không đưa thư mục binary `.tools/` và installer `tmp/` vào kho mã nguồn.
