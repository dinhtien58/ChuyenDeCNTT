"""Offline regression checks; no downloads or paid model calls."""
import unittest
import json
from unittest.mock import patch
from pathlib import Path
import numpy as np
import pandas as pd
import faiss
import pymupdf
from streamlit.testing.v1 import AppTest
from src.retrieval import build_search_resources, semantic_search


class FakeModel:
    max_seq_length = 128

    def __init__(self):
        self.batch_lengths = []

    def get_sentence_embedding_dimension(self):
        return 3

    def encode(self, texts, **kwargs):
        self.batch_lengths.append(len(texts))
        vectors = np.array([[len(t), t.count('a') + 1, t.count('b') + 1] for t in texts], dtype='float32')
        return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)


class WorkspaceTests(unittest.TestCase):
    @unittest.skipUnless(
        any((Path(__file__).resolve().parents[1] / 'data' / 'svd_corpus').glob('*.pdf')),
        'SVD sample PDFs are not installed',
    )
    def test_sample_selection_keeps_questions_with_indexed_corpus(self):
        """Changing the next corpus must not relabel the index already in memory."""
        root = Path(__file__).resolve().parents[1]
        reads = []
        extracted = []

        def extract_pdf(data, source, *, ocr_enabled, document_metadata):
            extracted.append((source, document_metadata))
            page = dict(source=source, page=1, section='Sample section',
                        text=('Sample learning material alpha beta. ' * 20),
                        needs_ocr=False, extraction_method='PyMuPDF')
            return [page], [], 1

        def read_questions(path):
            path = Path(path)
            reads.append(path)
            corpus_dir = root / 'data' / ('svd_corpus' if path.parent.name == 'svd' else 'sample_corpus')
            source = sorted(corpus_dir.glob('*.pdf'))[0].name
            return pd.DataFrame([dict(query_id='test1', query_type='Keyword',
                                      query=f'Question about {source}',
                                      ground_truth_pages=json.dumps([{'source': source, 'page': 1}]))])

        with patch('sentence_transformers.SentenceTransformer', return_value=FakeModel()), \
             patch('src.pdf_loader.extract_pdf_pages_from_bytes', side_effect=extract_pdf), \
             patch('pandas.read_csv', side_effect=read_questions):
            app = AppTest.from_file(str(root / 'app.py'), default_timeout=60).run()
            self.assertEqual(app.selectbox(key='sample_corpus_choice').value, 'svd')
            app.button(key='build_documents').click().run()
            self.assertEqual(len(app.exception), 0)
            self.assertEqual(app.session_state['sample_corpus_id'], 'svd')
            self.assertEqual(reads[-1], root / 'evaluation' / 'svd' / 'questions.csv')
            self.assertEqual(set(app.session_state['source_pdfs']),
                             {path.name for path in (root / 'data' / 'svd_corpus').glob('*.pdf')})
            svd_manifest = root / 'data' / 'svd_corpus' / 'MANIFEST.json'
            if svd_manifest.exists():
                metadata = {item['file']: item for item in json.loads(svd_manifest.read_text(encoding='utf-8'))}
                self.assertTrue(all(item == metadata[source] for source, item in extracted))

            app.selectbox(key='sample_corpus_choice').set_value('course').run()
            self.assertEqual(len(app.exception), 0)
            self.assertEqual(app.session_state['sample_corpus_id'], 'svd')
            self.assertEqual(reads[-1], root / 'evaluation' / 'svd' / 'questions.csv')
            app.button(key='build_documents').click().run()
            self.assertEqual(len(app.exception), 0)
            self.assertEqual(app.session_state['sample_corpus_id'], 'course')
            self.assertEqual(reads[-1], root / 'evaluation' / 'questions.csv')
            self.assertEqual(set(app.session_state['source_pdfs']),
                             {path.name for path in (root / 'data' / 'sample_corpus').glob('*.pdf')})

    def test_batched_index_matches_full_index(self):
        chunks = [dict(text=t, source='a.pdf', page=1, section='Test', chunk_id=i)
                  for i, t in enumerate(['alpha', 'beta', 'gamma', 'delta', 'book'])]
        model = FakeModel()
        progress = []
        resources = build_search_resources(chunks, model, batch_size=2,
                                          progress_callback=lambda n, total: progress.append((n, total)))
        self.assertEqual(model.batch_lengths, [2, 2, 1])
        self.assertEqual(progress, [(2, 5), (4, 5), (5, 5)])
        self.assertNotIn('embeddings', resources)
        baseline = faiss.IndexFlatIP(3)
        baseline.add(model.encode([c['text'] for c in chunks]))
        scores, ids = baseline.search(model.encode(['alpha']), 5)
        actual = semantic_search('alpha', resources, model, k=5)
        self.assertEqual([i for i, _ in actual], ids[0].tolist())
        np.testing.assert_allclose([s for _, s in actual], scores[0], atol=1e-6)

    def test_workspace_empty_loaded_and_saved_answer(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / 'app.py'), default_timeout=60).run()
        self.assertEqual(len(app.exception), 0)
        self.assertTrue(any('Bắt đầu' in s.value for s in app.subheader))
        chunks = [dict(text='alpha', source='a.pdf', page=1, section='Test', chunk_id=0)]
        app.session_state['resources'] = {'Fixed-size (500/100)': build_search_resources(chunks, FakeModel())}
        app.session_state['model'] = FakeModel()
        app.session_state['pdf_summary'] = pd.DataFrame([{'Tài liệu':'a.pdf', 'Số trang PDF':1, 'Trang trích xuất được':1}])
        app.session_state['chunk_stats'] = pd.DataFrame()
        app.session_state['config'] = {}
        app.session_state['qa_result'] = dict(question='Câu hỏi đã lưu', answer='Câu trả lời đã lưu',
            error='', strategy='Fixed-size (500/100)', method='Hybrid Search', results=[(0, .5)], retrieval_ms=1)
        app.run()
        self.assertEqual(len(app.exception), 0)
        self.assertEqual(len(app.tabs), 4)
        app.slider[0].set_value(81).run()
        self.assertEqual(len(app.exception), 0)
        self.assertTrue(any('Câu trả lời đã lưu' in m.value for m in app.markdown))

    def test_browse_sources_pages_review_and_invalid_csv(self):
        """Exercise the report workflow with actual PDF bytes and no API call."""
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / 'app.py'), default_timeout=60).run()
        pages = [
            dict(source='a.pdf', page=1, section='Chapter one', text='alpha first page'),
            dict(source='a.pdf', page=2, section='Chapter two', text='beta second page'),
            dict(source='b.pdf', page=1, section='Other chapter', text='gamma other source'),
        ]
        pdf_bytes = {}
        for source in ('a.pdf', 'b.pdf'):
            with pymupdf.open() as document:
                for item in (page for page in pages if page['source'] == source):
                    document.new_page().insert_text((72, 72), item['text'])
                pdf_bytes[source] = document.tobytes()
        chunks = [dict(**page, chunk_id=i, strategy='fixed-size') for i, page in enumerate(pages)]
        app.session_state['resources'] = {'Fixed-size (500/100)': build_search_resources(chunks, FakeModel())}
        app.session_state['model'] = FakeModel()
        app.session_state['pages'] = pages
        app.session_state['source_pdfs'] = pdf_bytes
        app.session_state['pdf_summary'] = pd.DataFrame([
            {'Tài liệu': source, 'Số trang PDF': count, 'Trang trích xuất được': count}
            for source, count in [('a.pdf', 2), ('b.pdf', 1)]
        ])
        app.session_state['chunk_stats'] = pd.DataFrame()
        app.session_state['config'] = {}
        app.session_state['is_sample_corpus'] = False
        app.session_state['qa_result'] = dict(question='Saved query', answer='Grounded sample answer',
            error='', strategy='Fixed-size (500/100)', method='Hybrid Search', results=[(0, .5)], retrieval_ms=1)
        app.run()
        self.assertEqual(len(app.exception), 0)
        self.assertTrue(any('Bạn đang dùng PDF tự upload' in item.value for item in app.warning))
        def visible_page_text():
            return next(item.value for item in app.text_area
                        if item.label == 'Văn bản trang đã trích xuất')
        self.assertEqual(visible_page_text(), 'alpha first page')
        self.assertTrue(any(item.proto.label == 'Mở lại nguồn: tải PDF gốc'
                            for item in app.get('download_button')))
        app.selectbox(key='browse_page').set_value(2).run()
        self.assertEqual(len(app.exception), 0)
        self.assertEqual(visible_page_text(), 'beta second page')
        app.text_input(key='browse_section_query').set_value('Chapter two').run()
        self.assertEqual(app.selectbox(key='browse_page').value, 2)
        app.text_input(key='browse_section_query').set_value('').run()
        app.selectbox(key='browse_source').set_value('b.pdf').run()
        self.assertEqual(visible_page_text(), 'gamma other source')
        app.number_input(key='review_correctness_1to5').set_value(4)
        app.text_area(key='answer_review_note').set_value('Checked against page 1.')
        app.button(key='save_answer_review').click().run()
        review = app.session_state['answer_reviews'][0]
        self.assertEqual(review['query'], 'Saved query')
        self.assertEqual(review['correctness_1to5'], 4)
        self.assertEqual(review['notes'], 'Checked against page 1.')
        self.assertTrue(any(item.proto.label == 'Tải điểm chất lượng câu trả lời CSV'
                            for item in app.get('download_button')))
        app.session_state['is_sample_corpus'] = True
        with patch('pandas.read_csv', return_value=pd.DataFrame({'wrong_column': [1]})):
            app.run()
        self.assertEqual(len(app.exception), 0)
        self.assertTrue(any('CSV thiếu cột bắt buộc' in item.value for item in app.error))


if __name__ == '__main__':
    unittest.main()
