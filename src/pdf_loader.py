# -*- coding: utf-8 -*-
"""Đọc PDF theo từng trang, làm sạch text và OCR khi PDF là slide/scan."""

import os
import re
import unicodedata
from pathlib import Path
from typing import List, Dict, Tuple, Optional

import pymupdf as fitz


def clean_text(text: str) -> str:
    """Làm sạch khoảng trắng, dòng trống và từ bị ngắt dòng bằng dấu gạch nối."""
    if not text:
        return ""
    text = text.replace("\x00", "").replace("\r\n", "\n").replace("\r", "\n")
    # Some mathematical PDFs map bracket glyphs to C0 controls. These are not
    # readable text and cannot be represented in Word/XML evidence exports.
    text = re.sub(r"[\x01-\x08\x0b\x0c\x0e-\x1f\x7f]", "", text)
    # Nối lại từ bị ngắt ở cuối dòng, ví dụ: informa-\ntion -> information.
    text = re.sub(r"(?<=\w)-\s*\n\s*(?=\w)", "", text)
    lines = []
    previous_blank = False
    for raw_line in text.split("\n"):
        line = re.sub(r"[ \t]+", " ", raw_line).strip()
        if not line:
            if not previous_blank:
                lines.append("")
            previous_blank = True
        else:
            lines.append(line)
            previous_blank = False
    return "\n".join(lines).strip()


def _is_heading(line: str) -> bool:
    line = line.strip()
    if len(line) < 3 or len(line) > 120:
        return False
    if sum(character.isalpha() for character in line) < 3:
        return False
    if re.match(r"^(CHƯƠNG|CHUONG|CHAPTER)\s+\w+", line, flags=re.I):
        return True
    if re.match(r"^\d+(?:\.\d+)*\.?\s+[^\W\d_]", line, flags=re.UNICODE):
        return True
    letters = [c for c in line if c.isalpha()]
    if len(letters) >= 5:
        upper_ratio = sum(c.isupper() for c in letters) / len(letters)
        if upper_ratio >= 0.72:
            return True
    return False


def _accentfold(text: str) -> str:
    return "".join(character for character in unicodedata.normalize("NFD", text)
                   if unicodedata.category(character) != "Mn").casefold().replace("đ", "d")


def _course_slide_title(text: str):
    """Return the early slide title, or empty when it cannot be identified.

    Course slides repeat a header that OCR may partly corrupt. Once recognized,
    the slide has its own section; inheriting a prior slide's body heading would
    create a false citation. Keep the title's OCR text rather than rewriting it.
    """
    lines = text.splitlines()
    header_indices = []
    for index, line in enumerate(lines[:8]):
        folded = _accentfold(line)
        if ("chuyen de" in folded and
                any(word in folded for word in ("phan", "cong", "nghe", "thong"))):
            header_indices.append(index)
    # OCR can omit the entire banner; then only inspect the first four lines,
    # rather than selecting an arbitrary numbered example deep in the slide.
    first = header_indices[-1] + 1 if header_indices else 0
    last = first + 6 if header_indices else 4
    for line in lines[first:last]:
        candidate = line.strip().strip("'\"_—–- ")
        letters = [character for character in candidate if character.isalpha()]
        words = re.findall(r"[^\W\d_]+", candidate, flags=re.UNICODE)
        if (not candidate or len(candidate) > 120 or len(letters) < 8
                or len([word for word in words if len(word) >= 2]) < 2
                or len(letters) / max(1, len(candidate)) < 0.55):
            continue
        if candidate.startswith(("*", "•", "¢", "©", "@", "|")):
            continue
        if not letters[0].isupper():
            continue
        if any(word in _accentfold(candidate) for word in (
                "giang vien", "thanks for listening", "truong dai hoc")):
            continue
        if _accentfold(candidate).startswith("chu de buoi"):
            continue
        # OCR may concatenate a right-hand numbered panel with the main title.
        candidate = re.split(r"\s+\d+\.\s+", candidate, maxsplit=1)[0].strip()
        return candidate
    return ""


def _section_markers(text: str, inherited_section: str = "", is_slide: bool = False):
    if is_slide:
        title = _course_slide_title(text)
        section = title or "Không xác định"
        return [{"start_char": 0, "section": section}], section
    markers = []
    offset = 0
    current = inherited_section
    for line in text.splitlines():
        stripped = line.strip()
        if stripped and _is_heading(stripped):
            current = stripped
            markers.append({"start_char": offset, "section": current})
        offset += len(line) + 1
    if not markers and text and inherited_section in ("", "Không xác định"):
        # Với slide không có heading dạng số, lấy dòng tiêu đề đầu tiên đủ ý nghĩa.
        for line in text.splitlines():
            candidate = line.strip()
            if (
                candidate and len(candidate) <= 100
                and "học phần chuyên đề" not in candidate.lower()
                and "giảng viên" not in candidate.lower()
                and "thanks for listening" not in candidate.lower()
            ):
                markers.append({"start_char": 0, "section": candidate})
                current = candidate
                break
    return markers, current


def section_for_position(page_item: Dict, position: int = 0) -> str:
    markers = page_item.get("section_markers", [])
    # A heading later on a page must not label the preceding continuation text.
    section = page_item.get(
        "initial_section", page_item.get("section", "Không xác định")
    )
    for marker in markers:
        if marker["start_char"] <= position:
            section = marker["section"]
        else:
            break
    return section or "Không xác định"


def _tesseract_command() -> str:
    """Prefer an explicit command, then the task-local portable installation."""
    configured = os.getenv("TESSERACT_CMD", "").strip().strip('"')
    if configured:
        return configured
    portable = Path(__file__).resolve().parents[1] / ".tools" / "tesseract" / "tesseract.exe"
    return str(portable) if portable.is_file() else "tesseract"


def _ocr_page(page, lang: str = "vie+eng", zoom: float = 2.0) -> str:
    """OCR trang scan/slide; cần cài Tesseract và language data vie, eng."""
    import pytesseract
    from PIL import Image

    # pytesseract exposes this configurable path, but its inferred stub is literal.
    pytesseract.pytesseract.tesseract_cmd = _tesseract_command()  # ty: ignore[invalid-assignment]
    pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
    image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    return pytesseract.image_to_string(image, lang=lang, config="--psm 6")


def extract_pdf_pages_from_bytes(
    pdf_bytes: bytes,
    source_name: str,
    ocr_enabled: bool = True,
    ocr_lang: str = "vie+eng",
    ocr_min_chars: int = 150,
    document_metadata: Optional[Dict] = None,
) -> Tuple[List[Dict], List[str], int]:
    """Trả về danh sách trang có text, cảnh báo và tổng số trang vật lý trong PDF."""
    pages = []
    warnings = []
    current_section = "Không xác định"
    metadata = {
        key: value for key, value in (document_metadata or {}).items()
        if key in {"document_title", "course", "author", "year", "source_url"}
        and value is not None
    }

    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    total_pages = len(doc)

    for page_index in range(total_pages):
        page_number = page_index + 1
        page = doc.load_page(page_index)
        raw_text = page.get_text("text") or ""
        method = "text"
        visible_chars = len(re.sub(r"\s+", "", raw_text))

        needs_ocr = visible_chars < ocr_min_chars
        if ocr_enabled and needs_ocr:
            try:
                ocr_text = _ocr_page(page, lang=ocr_lang)
                if len(re.sub(r"\s+", "", ocr_text)) > visible_chars:
                    raw_text = ocr_text
                    method = "OCR"
            except Exception as exc:
                warnings.append(
                    f"{source_name} – trang {page_number}: không OCR được ({exc})."
                )

        text = clean_text(raw_text)
        text_chars = len(re.sub(r"\s+", "", text))
        if text_chars < ocr_min_chars:
            warnings.append(
                f"{source_name} – trang {page_number}: chỉ có {text_chars} ký tự "
                "không khoảng trắng; cần kiểm tra trang gốc/OCR trước khi coi là "
                "trang nội dung đã đọc đầy đủ."
            )
        if not text:
            warnings.append(
                f"{source_name} – trang {page_number}: không trích xuất được văn bản."
            )
            continue

        initial_section = current_section
        is_slide = page.rect.width > 1.2 * page.rect.height
        markers, current_section = _section_markers(text, current_section, is_slide=is_slide)
        if markers and markers[0]["start_char"] == 0:
            initial_section = markers[0]["section"]
        page_section = (
            markers[0]["section"] if markers
            else current_section
        )

        pages.append({
            **metadata,
            "source": Path(source_name).name,
            "page": page_number,
            "text": text,
            "section": page_section,
            "initial_section": initial_section,
            "section_markers": markers,
            "extraction_method": method,
            "is_slide": is_slide,
            "text_chars": text_chars,
            "needs_ocr": text_chars < ocr_min_chars,
        })

    doc.close()
    return pages, warnings, total_pages


def extract_pdf_pages(
    pdf_path: str,
    ocr_enabled: bool = True,
    ocr_lang: str = "vie+eng",
    document_metadata: Optional[Dict] = None,
):
    path = Path(pdf_path)
    return extract_pdf_pages_from_bytes(
        path.read_bytes(),
        path.name,
        ocr_enabled=ocr_enabled,
        ocr_lang=ocr_lang,
        document_metadata=document_metadata,
    )
