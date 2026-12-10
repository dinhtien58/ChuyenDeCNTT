"""Regression checks for page labels, overlap and rank fusion (no model download)."""
import math
import unittest

import numpy as np
import pandas as pd

from src.evaluation import page_level_metrics, run_evaluation, validate_questions
from src.retrieval import build_search_resources, keyword_search, reciprocal_rank_fusion


class FakeModel:
    def encode(self, texts, **kwargs):
        vectors = np.array([[len(text) + 1, text.count("a") + 1] for text in texts], dtype="float32")
        return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.chunks = [
            dict(chunk_id=i, text=text, source="a.pdf", page=page, section="Test")
            for i, (text, page) in enumerate([
                ("alpha alpha", 1), ("alpha overlap", 1), ("beta", 2), ("gamma", 3)
            ])
        ]

    def test_overlap_does_not_compress_ranks_or_credit_page_twice(self):
        metrics = page_level_metrics([(0, 1), (1, .9), (2, .8)], self.chunks, {("a.pdf", 2)})
        self.assertEqual(metrics["Precision@3"], 1 / 3)
        self.assertEqual(metrics["Recall@3"], 1)
        self.assertEqual(metrics["MRR@3"], 1 / 3)
        self.assertEqual(metrics["nDCG@3"], 1 / math.log2(4))
        metrics = page_level_metrics([(0, 1), (1, .9), (2, .8)], self.chunks, {("a.pdf", 1)})
        self.assertEqual(metrics["Precision@3"], 1 / 3)
        self.assertEqual(metrics["nDCG@3"], 1)

    def test_cutoff_applies_to_all_metrics(self):
        metrics = page_level_metrics([(0, 1), (1, .9), (2, .8), (3, .7)], self.chunks, {("a.pdf", 3)})
        self.assertTrue(all(value == 0 for value in metrics.values()))
        metrics = page_level_metrics([(0, 1)], self.chunks, {("a.pdf", 1)}, k=5)
        self.assertEqual(metrics["Precision@5"], .2)
        self.assertIn("nDCG@5", metrics)

    def test_zero_overlap_bm25_returns_no_candidates(self):
        resources = build_search_resources(self.chunks, FakeModel())
        self.assertEqual(keyword_search("unseenword", resources), [])
        self.assertEqual(keyword_search("!?!", resources), [])
        self.assertEqual([idx for idx, _ in keyword_search("beta", resources)], [2])

    def test_duplicate_chunk_ids_rejected_and_rrf_votes_once_per_list(self):
        bad = [dict(chunk, chunk_id=0) for chunk in self.chunks]
        with self.assertRaises(ValueError):
            build_search_resources(bad, FakeModel())
        fused = reciprocal_rank_fusion([[(0, .8), (0, .7)], [(1, 2)]])
        self.assertEqual(dict(fused), {0: 1 / 61, 1: 1 / 61})

    def test_absent_ground_truth_and_missing_columns_rejected(self):
        resources = {"fixed": build_search_resources(self.chunks, FakeModel())}
        with self.assertRaises(ValueError):
            run_evaluation(resources, FakeModel(), pd.DataFrame([{"query": "x"}]))
        questions = pd.DataFrame([dict(query_id="X", query_type="Keyword", query="x", ground_truth_pages='[{"source":"missing.pdf","page":1}]')])
        with self.assertRaises(ValueError):
            run_evaluation(resources, FakeModel(), questions)

    def test_uploaded_questions_validation(self):
        valid = dict(query_id="X", query_type="Keyword", query="x", ground_truth_pages='[{"source":"a.pdf","page":1}]')
        validate_questions(pd.DataFrame([valid]))
        for change in [dict(query=" "), dict(query_type="Other"), dict(ground_truth_pages='[{"source":"a.pdf","page":1.5}]'), dict(ground_truth_pages="[]")]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_questions(pd.DataFrame([{**valid, **change}]))
        with self.assertRaises(ValueError):
            validate_questions(pd.DataFrame([valid, valid]))


if __name__ == "__main__":
    unittest.main()
