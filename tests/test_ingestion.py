"""Page extraction and chunk provenance checks without OCR/model downloads."""

import unittest
from unittest.mock import patch
import numpy as np
import pymupdf

from src.pdf_loader import (
    clean_text, extract_pdf_pages_from_bytes, section_for_position,
    _tesseract_command,
    _is_heading, _section_markers,
)
from src.chunking import (
    fixed_size_chunking, recursive_chunking, semantic_chunking,
    page_based_chunking,
)


class ConstantModel:
    def encode(self, texts, **kwargs):
        return np.tile(np.array([[1.0, 0.0]], dtype="float32"), (len(texts), 1))


class IngestionTests(unittest.TestCase):
    def test_numeric_diagram_labels_are_not_headings(self):
        self.assertFalse(_is_heading('0 500 1000 1500'))
        self.assertFalse(_is_heading('56. 20> > + 4 >'))
        self.assertFalse(_is_heading('1 1 Classification là bài toán học có giám sat.'))

    def test_course_slide_title_replaces_prior_slide_section(self):
        examples = [
            ('‘A nA ‘aA na A na e S Z `\nHọc phần Chuyên đề Công nghệ thông tin\n_— LS\n'
             'Metadata va Hybrid RAG trén cung tap Chunk\n* BM25 và FAISS cần dùng cùng một tập chunk.',
             'Metadata va Hybrid RAG trén cung tap Chunk'),
            ('Hoc phan Chuyên đề Công nghệ théngtin {© ))\nKé hoạch thực hành trong notebook\n'
             '| [a 2 3 4 5 6', 'Ké hoạch thực hành trong notebook'),
            ('H hần Chuyên đề Cô hệ thông tỉ (© ))\noc phân Chuyên đề Công nghệ théng tin (@))\n'
             'Hybrid Search an\nấ y , RRF(d) = ` —_+__', 'Hybrid Search an'),
            ('í inh h ive Chunki\nVí dụ minh họa Recursive Chunking\n. z 5\n'
             '* Chia theo thứ ty wu ERGs', 'Ví dụ minh họa Recursive Chunking'),
            ('HỌC PHẦN CHUYÊN ĐỀ CÔNG NGHỆ THÔNG TIN\nSemantic Search 1. Vector Embedding',
             'Semantic Search'),
        ]
        for text, title in examples:
            markers, section = _section_markers(text, 'Incorrect previous slide', is_slide=True)
            self.assertEqual(section, title)
            self.assertEqual(markers, [{'start_char': 0, 'section': title}])
        markers, section = _section_markers('Học phần Chuyên đề Công nghệ thông tin\n| 1 2 3',
                                            'Incorrect previous slide', is_slide=True)
        self.assertEqual(section, 'Không xác định')

    def test_page_based_retains_continued_section_before_new_heading(self):
        text = 'Continued retrieval paragraph.\n3.4. Evaluation\nNew material.'
        page = dict(source='project.pdf', page=4, text=text,
                    section='3.4. Evaluation', initial_section='3.3. Retrieval',
                    section_markers=[dict(start_char=text.index('3.4.'),
                                          section='3.4. Evaluation')])
        chunk = page_based_chunking([page])[0]
        self.assertEqual(chunk['section'], '3.3. Retrieval | 3.4. Evaluation')
        self.assertEqual(chunk['text'], text)
        page['is_slide'] = True
        self.assertEqual(page_based_chunking([page])[0]['section'], '3.4. Evaluation')

    def test_explicit_ocr_command_takes_precedence(self):
        with patch.dict("os.environ", {"TESSERACT_CMD": '"D:/OCR/tesseract.exe"'}):
            self.assertEqual(_tesseract_command(), "D:/OCR/tesseract.exe")

    def test_clean_text_repairs_hyphenation_and_preserves_paragraphs(self):
        self.assertEqual(clean_text("  informa-\n tion \t  here\n\n\nnext\r\n"),
                         "information here\n\nnext")

    def test_clean_text_removes_pdf_control_glyphs_but_keeps_math(self):
        self.assertEqual(clean_text("A = \x02σ₁ 0\x03\n\tλ ≥ 0\x0b"), "A = σ₁ 0\nλ ≥ 0")

    def test_sparse_page_is_flagged_when_ocr_disabled(self):
        with pymupdf.open() as document:
            page = document.new_page()
            page.insert_text((72, 72), "footer only")
            pdf_bytes = document.tobytes()
        pages, warnings, total = extract_pdf_pages_from_bytes(
            pdf_bytes, "scan.pdf", ocr_enabled=False,
            document_metadata={"document_title": "Source title", "year": 2026,
                               "source": "must-not-replace.pdf"},
        )
        self.assertEqual(total, 1)
        self.assertTrue(pages[0]["needs_ocr"])
        self.assertEqual(pages[0]["text_chars"], 10)
        self.assertTrue(any("chỉ có 10 ký tự" in warning for warning in warnings))
        self.assertEqual(pages[0]["source"], "scan.pdf")
        chunk = page_based_chunking(pages)[0]
        self.assertEqual(chunk["document_title"], "Source title")
        self.assertEqual(chunk["year"], 2026)

    def test_section_before_later_heading_uses_previous_page(self):
        page = dict(section="2. New section", initial_section="1. Previous",
                    section_markers=[dict(start_char=25, section="2. New section")])
        self.assertEqual(section_for_position(page, 10), "1. Previous")
        self.assertEqual(section_for_position(page, 25), "2. New section")

    def test_continuation_page_keeps_prior_heading(self):
        with pymupdf.open() as document:
            document.new_page().insert_text((72, 72), "CHAPTER 1\nOpening material.")
            document.new_page().insert_text((72, 72), "continuation of the same chapter.")
            pdf_bytes = document.tobytes()
        pages, _, _ = extract_pdf_pages_from_bytes(
            pdf_bytes, "book.pdf", ocr_enabled=False,
        )
        self.assertEqual(pages[1]["section"], "CHAPTER 1")

    def test_semantic_chunks_follow_section_and_original_offsets(self):
        text = "ALPHA\nOne sentence about alpha.\nBETA\nSecond sentence about beta."
        beta_start = text.index("BETA")
        page = dict(source="a.pdf", page=4, text=text, section="ALPHA",
                    initial_section="ALPHA", section_markers=[
                        dict(start_char=0, section="ALPHA"),
                        dict(start_char=beta_start, section="BETA"),
                    ])
        chunks = semantic_chunking([page], ConstantModel(), min_chars=1, max_chars=36)
        self.assertEqual([c["section"] for c in chunks], ["ALPHA", "BETA"])
        for chunk in chunks:
            original = text[chunk["start_char"]:chunk["end_char"]]
            self.assertEqual(" ".join(original.split()), chunk["text"])
        self.assertEqual(chunks[1]["start_char"], beta_start)

    def test_all_strategies_keep_page_provenance_and_unique_ids(self):
        pages = [dict(source="a.pdf", page=i + 1, text=("Some text. " * 12),
                      section="Test") for i in range(2)]
        strategies = [
            fixed_size_chunking(pages, 50, 10),
            recursive_chunking(pages, 50, 10),
            semantic_chunking(pages, ConstantModel(), min_chars=10, max_chars=50),
            page_based_chunking(pages),
        ]
        for chunks in strategies:
            self.assertEqual([c["chunk_id"] for c in chunks], list(range(len(chunks))))
            self.assertEqual({c["page"] for c in chunks}, {1, 2})
            for chunk in chunks:
                self.assertTrue({"source", "page", "section", "strategy", "text", "chunk_id"}
                                .issubset(chunk))
        for chunks in strategies[:3]:
            self.assertTrue(all(len(chunk["text"]) <= 50 for chunk in chunks))
        self.assertEqual(len(strategies[3]), 2)


if __name__ == "__main__":
    unittest.main()
