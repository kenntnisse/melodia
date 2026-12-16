"""
Tests for DTW-only reranking used after pgvector candidate retrieval.

Run from the backend directory:
    python -m unittest tests.test_rerank -v
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.melody_search import rerank_candidates


class RerankCandidatesTests(unittest.TestCase):

    def setUp(self):
        self.query = [{"pitch": 60, "time": 0}, {"pitch": 62, "time": 4}, {"pitch": 64, "time": 8}]

    def test_exact_match_scores_one(self):
        seqs = [[{"pitch": 60, "time": 0}, {"pitch": 62, "time": 4}, {"pitch": 64, "time": 8}]]
        results = rerank_candidates(self.query, seqs, threshold=0.5)
        self.assertEqual(results[0][0], 0)
        self.assertAlmostEqual(results[0][1], 1.0, places=3)

    def test_transposed_match_scores_one(self):
        # Interval-based DTW ignores absolute pitch
        seqs = [[{"pitch": 48, "time": 0}, {"pitch": 50, "time": 4}, {"pitch": 52, "time": 8}]]
        results = rerank_candidates(self.query, seqs, threshold=0.5)
        self.assertAlmostEqual(results[0][1], 1.0, places=3)

    def test_below_threshold_excluded(self):
        seqs = [[{"pitch": 60, "time": 0}, {"pitch": 40, "time": 4}, {"pitch": 80, "time": 8}]]
        results = rerank_candidates(self.query, seqs, threshold=0.9)
        self.assertEqual(results, [])

    def test_empty_candidates(self):
        self.assertEqual(rerank_candidates(self.query, [], threshold=0.5), [])

    def test_sorted_by_similarity(self):
        close = [{"pitch": 58, "time": 0}, {"pitch": 60, "time": 4}, {"pitch": 62, "time": 8}]
        worse = [{"pitch": 58, "time": 0}, {"pitch": 60, "time": 4}, {"pitch": 65, "time": 8}]
        results = rerank_candidates(self.query, [worse, close], threshold=0.0)
        self.assertEqual(results[0][0], 1)  # 'close' is index 1 and should rank first
        self.assertGreaterEqual(results[0][1], results[1][1])


if __name__ == "__main__":
    unittest.main()
