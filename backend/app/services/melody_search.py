"""
Melody Search Service
---------------------
Provides melody matching and similarity comparison functionality.
Uses interval-based matching to handle key changes naturally,
and vector embeddings for fast candidate retrieval.
"""

from typing import List, Dict, Tuple
import math


# ---------------------------------------------------------------------------
# Embedding: convert a note sequence into a fixed-length vector.
#
# The embedding captures melody characteristics in 30 dimensions so that
# similar melodies end up close together in vector space.  This lets an
# HNSW index on PostgreSQL answer "nearest neighbours" in O(log n) time
# instead of scanning every row.
#
# Dimensions:
#   0-24   : histogram of single intervals (-12 .. +12), normalised
#   25     : normalised note count (log-scaled)
#   26     : normalised pitch range (max_pitch - min_pitch) / 84
#   27-29  : normalised average duration, min duration, max duration
# ---------------------------------------------------------------------------

EMBEDDING_DIM = 30


def _normalise(values: List[float]) -> List[float]:
    """L2-normalise a list of floats in-place."""
    norm = math.sqrt(sum(v * v for v in values)) or 1.0
    return [v / norm for v in values]


def embed_note_sequence(notes: List[Dict]) -> List[float]:
    """
    Convert a note sequence into a fixed-length embedding vector.

    Args:
        notes: list of dicts with 'pitch' and optionally 'duration' keys.

    Returns:
        A list of 30 floats (L2-normalised).
    """
    if not notes:
        return [0.0] * EMBEDDING_DIM

    # --- Interval histogram (25 bins, -12 to +12) ------------------------
    intervals = []
    for i in range(1, len(notes)):
        intervals.append(notes[i]['pitch'] - notes[i - 1]['pitch'])

    histogram = [0] * 25  # bin index = interval + 12
    for iv in intervals:
        if -12 <= iv <= 12:
            histogram[iv + 12] += 1.0

    # Normalise histogram to [0, 1] range
    max_hist = max(histogram) or 1.0
    histogram = [v / max_hist for v in histogram]

    # --- Aggregate stats -------------------------------------------------
    pitches = [n['pitch'] for n in notes]
    min_pitch = min(pitches)
    max_pitch = max(pitches)
    pitch_range = (max_pitch - min_pitch) / 84.0  # normalise to ~0-1

    durations = [n.get('duration', 4) for n in notes]
    avg_duration = sum(durations) / len(durations)
    min_duration = min(durations)
    max_duration = max(durations)

    # Log-scale note count so very long melodies don't dominate
    note_count_norm = math.log1p(len(notes)) / math.log1p(500)  # cap at ~500 notes

    # --- Assemble vector -------------------------------------------------
    vec = histogram + [
        note_count_norm,
        pitch_range,
        avg_duration / 16.0,   # normalise against whole-note duration
        min_duration / 16.0,
        max_duration / 16.0,
    ]

    return _normalise(vec)


# ---------------------------------------------------------------------------
# Similarity helpers
# ---------------------------------------------------------------------------


def cosine_similarity(a: List[float], b: List[float]) -> float:
    """Compute cosine similarity between two L2-normalised vectors."""
    dot = sum(x * y for x, y in zip(a, b))
    # Clamp to [-1, 1] to avoid NaN from floating-point drift
    return max(-1.0, min(1.0, dot))


# ---------------------------------------------------------------------------
# DTW-based similarity (used for fine-grained reranking)
# ---------------------------------------------------------------------------


def extract_intervals(note_sequence: List[Dict]) -> List[int]:
    """
    Extract intervals (distance between consecutive notes) from a note sequence.
    This allows us to match melodies regardless of their starting pitch.

    Args:
        note_sequence: List of note dictionaries with 'pitch' and 'time' keys

    Returns:
        List of interval values between consecutive notes
    """
    intervals = []
    for i in range(1, len(note_sequence)):
        interval = note_sequence[i]['pitch'] - note_sequence[i - 1]['pitch']
        intervals.append(interval)
    return intervals


def calculate_similarity(intervals1: List[int], intervals2: List[int]) -> float:
    """
    Calculate similarity between two interval sequences using Dynamic Time Warping (DTW).

    Args:
        intervals1: First interval sequence
        intervals2: Second interval sequence

    Returns:
        Similarity score between 0.0 (no match) and 1.0 (perfect match)
    """
    if not intervals1 or not intervals2:
        return 0.0

    # Create DTW matrix
    n = len(intervals1)
    m = len(intervals2)
    dtw_matrix = [[float('inf')] * (m + 1) for _ in range(n + 1)]
    dtw_matrix[0][0] = 0

    # Fill DTW matrix
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            cost = abs(intervals1[i - 1] - intervals2[j - 1])
            dtw_matrix[i][j] = cost + min(
                dtw_matrix[i - 1][j],      # deletion
                dtw_matrix[i][j - 1],      # insertion
                dtw_matrix[i - 1][j - 1]   # match
            )

    # Calculate similarity from DTW distance
    dtw_distance = dtw_matrix[n][m]
    max_possible_distance = max(n, m) * 12  # 12 semitones in an octave

    # Normalise to 0-1 range
    similarity = 1.0 - (dtw_distance / max_possible_distance)
    return max(0.0, min(1.0, similarity))


def search_melodies(query_notes: List[Dict], database_notes: List[List[Dict]], threshold: float = 0.7) -> List[Tuple[int, float]]:
    """
    Search for matching melodies in the database (legacy path, no vector index).

    Args:
        query_notes: Notes from the user's input
        database_notes: List of note sequences from database songs
        threshold: Minimum similarity score to consider a match

    Returns:
        List of (song_index, similarity_score) tuples, sorted by similarity
    """
    query_intervals = extract_intervals(query_notes)
    results = []

    for i, db_notes in enumerate(database_notes):
        db_intervals = extract_intervals(db_notes)
        similarity = calculate_similarity(query_intervals, db_intervals)

        if similarity >= threshold:
            results.append((i, similarity))

    # Sort by similarity (highest first)
    results.sort(key=lambda x: x[1], reverse=True)
    return results


def search_melodies_with_embedding(
    query_notes: List[Dict],
    embeddings: List[List[float]],
    note_sequences: List[List[Dict]],
    threshold: float = 0.7,
    top_k: int = 50,
) -> List[Tuple[int, float]]:
    """
    Two-stage search: vector candidate retrieval + DTW reranking.

    Stage 1 uses cosine similarity on pre-computed embeddings to quickly
    narrow down the candidate set (O(log n) with HNSW index).

    Stage 2 runs DTW on the top-K candidates for precise ranking.

    Args:
        query_notes: Notes from the user's input.
        embeddings: Pre-computed embedding vectors for each song.
        note_sequences: Note sequences for DTW reranking.
        threshold: Minimum DTW similarity to return.
        top_k: Number of vector candidates to rerank with DTW.

    Returns:
        List of (song_index, DTW_similarity_score) tuples, sorted by similarity.
    """
    query_embedding = embed_note_sequence(query_notes)

    # Stage 1: cosine similarity on embeddings, pick top-K candidates
    candidate_scores = []
    for i, emb in enumerate(embeddings):
        sim = cosine_similarity(query_embedding, emb)
        if sim > 0.3:  # rough relevance filter before DTW
            candidate_scores.append((i, sim))

    candidate_scores.sort(key=lambda x: x[1], reverse=True)
    candidates = [idx for idx, _ in candidate_scores[:top_k]]

    # Stage 2: DTW reranking on candidates only
    query_intervals = extract_intervals(query_notes)
    results = []

    for idx in candidates:
        db_intervals = extract_intervals(note_sequences[idx])
        sim = calculate_similarity(query_intervals, db_intervals)
        if sim >= threshold:
            results.append((idx, sim))

    results.sort(key=lambda x: x[1], reverse=True)
    return results


def rerank_candidates(
    query_notes: List[Dict],
    note_sequences: List[List[Dict]],
    threshold: float = 0.7,
) -> List[Tuple[int, float]]:
    """
    DTW reranking only. Used after candidate retrieval has already been done
    by the database (pgvector HNSW index), so no embedding filter is applied here.

    Args:
        query_notes: Notes from the user's input.
        note_sequences: Note sequences for the candidate songs.
        threshold: Minimum DTW similarity to return.

    Returns:
        List of (candidate_index, DTW_similarity_score) tuples, sorted by similarity.
    """
    query_intervals = extract_intervals(query_notes)
    results = []

    for idx, seq in enumerate(note_sequences):
        db_intervals = extract_intervals(seq)
        sim = calculate_similarity(query_intervals, db_intervals)
        if sim >= threshold:
            results.append((idx, sim))

    results.sort(key=lambda x: x[1], reverse=True)
    return results
