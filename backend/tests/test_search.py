"""
Tests for melody search embeddings and two-stage search.

Run from the backend directory:
    python -m unittest tests.test_search -v
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.melody_search import (
    embed_note_sequence,
    cosine_similarity,
    search_melodies_with_embedding,
    extract_intervals,
    calculate_similarity,
)


class EmbeddingTests(unittest.TestCase):

    def test_empty_sequence_returns_zeros(self):
        vec = embed_note_sequence([])
        self.assertEqual(len(vec), 30)
        self.assertAlmostEqual(sum(abs(v) for v in vec), 0.0, places=10)

    def test_single_note_has_valid_embedding(self):
        notes = [{"pitch": 60, "time": 0}]
        vec = embed_note_sequence(notes)
        self.assertEqual(len(vec), 30)
        # L2 norm should be ~1.0 after normalisation
        norm = sum(v * v for v in vec) ** 0.5
        self.assertAlmostEqual(norm, 1.0, places=5)

    def test_same_melody_has_identical_embedding(self):
        notes = [
            {"pitch": 60, "time": 0},
            {"pitch": 62, "time": 4},
            {"pitch": 64, "time": 8},
        ]
        v1 = embed_note_sequence(notes)
        v2 = embed_note_sequence(notes)
        self.assertAlmostEqual(cosine_similarity(v1, v2), 1.0, places=10)

    def test_transposed_melody_has_similar_embedding(self):
        """Melodies transposed by an octave should have similar embeddings."""
        notes = [
            {"pitch": 60, "time": 0},
            {"pitch": 62, "time": 4},
            {"pitch": 64, "time": 8},
        ]
        notes_octave = [{"pitch": p + 12, "time": t} for p, t in [(60, 0), (62, 4), (64, 8)]]
        v1 = embed_note_sequence(notes)
        v2 = embed_note_sequence(notes_octave)
        sim = cosine_similarity(v1, v2)
        self.assertGreater(sim, 0.9, f"Transposed melodies should be similar, got {sim}")

    def test_different_melodies_have_lower_similarity(self):
        """Unrelated melodies should have lower cosine similarity."""
        notes1 = [{"pitch": 60 + i * 2, "time": i * 4} for i in range(5)]
        notes2 = [{"pitch": 70 + i * 3, "time": i * 4} for i in range(5)]
        v1 = embed_note_sequence(notes1)
        v2 = embed_note_sequence(notes2)
        sim = cosine_similarity(v1, v2)
        self.assertLess(sim, 0.99, f"Different melodies should differ, got {sim}")


class CosineSimilarityTests(unittest.TestCase):

    def test_identical_vectors(self):
        v = [1.0 / (30 ** 0.5)] * 30
        self.assertAlmostEqual(cosine_similarity(v, v), 1.0, places=10)

    def test_opposite_vectors(self):
        v1 = [1.0] + [0.0] * 29
        v2 = [-1.0] + [0.0] * 29
        self.assertAlmostEqual(cosine_similarity(v1, v2), -1.0, places=10)

    def test_orthogonal_vectors(self):
        v1 = [1.0, 0.0] + [0.0] * 28
        v2 = [0.0, 1.0] + [0.0] * 28
        self.assertAlmostEqual(cosine_similarity(v1, v2), 0.0, places=10)


class TwoStageSearchTests(unittest.TestCase):

    def test_finds_exact_match(self):
        query = [{"pitch": 60, "time": 0}, {"pitch": 62, "time": 4}, {"pitch": 64, "time": 8}]
        db_notes = [
            [{"pitch": 60, "time": 0}, {"pitch": 62, "time": 4}, {"pitch": 64, "time": 8}],
            [{"pitch": 50, "time": 0}, {"pitch": 51, "time": 4}],
        ]
        db_embs = [embed_note_sequence(n) for n in db_notes]

        results = search_melodies_with_embedding(query, db_embs, db_notes, threshold=0.5, top_k=2)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0][0], 0)  # First song matched
        self.assertAlmostEqual(results[0][1], 1.0, places=3)

    def test_returns_empty_when_no_candidates(self):
        query = [{"pitch": 60, "time": 0}, {"pitch": 62, "time": 4}]
        results = search_melodies_with_embedding(query, [], [], threshold=0.5, top_k=10)
        self.assertEqual(results, [])

    def test_ranks_by_similarity(self):
        """A closer DTW match should rank higher than a distant one."""
        query = [{"pitch": 60, "time": 0}, {"pitch": 62, "time": 4}, {"pitch": 64, "time": 8}]

        # Close match: same intervals, different absolute pitches (key transposition)
        close_match = [
            {"pitch": 58, "time": 0},
            {"pitch": 60, "time": 4},
            {"pitch": 62, "time": 8},
        ]

        # Distant match: very different intervals and pitch range
        distant_match = [
            {"pitch": 70, "time": 0},
            {"pitch": 55, "time": 4},
            {"pitch": 80, "time": 8},
        ]

        db_notes = [close_match, distant_match]
        db_embs = [embed_note_sequence(n) for n in db_notes]

        results = search_melodies_with_embedding(query, db_embs, db_notes, threshold=0.1, top_k=2)

        # Close match passes both filters; distant match is excluded by vector filter
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0][0], 0)
        self.assertAlmostEqual(results[0][1], 1.0, places=3)

    def test_vector_filter_reduces_candidates(self):
        """The vector stage should narrow candidates before expensive DTW."""
        query = [{"pitch": 60 + i * 2, "time": i * 4} for i in range(10)]

        # One close match, many distant matches
        close = [{"pitch": 58 + i * 2, "time": i * 4} for i in range(10)]
        distant = [{"pitch": 70 + i, "time": i * 4} for i in range(10)]

        db_notes = [close] + [distant] * 5
        db_embs = [embed_note_sequence(n) for n in db_notes]

        results = search_melodies_with_embedding(query, db_embs, db_notes, threshold=0.5, top_k=3)

        # Only the close match should survive both stages
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0][0], 0)


if __name__ == "__main__":
    unittest.main()
