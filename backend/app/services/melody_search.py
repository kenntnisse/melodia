"""
Melody Search Service
---------------------
Provides melody matching and similarity comparison functionality.
Uses interval-based matching to handle key changes naturally.
"""

from typing import List, Dict, Tuple
import math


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
        # Calculate interval as difference in pitch
        interval = note_sequence[i]['pitch'] - note_sequence[i-1]['pitch']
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
            cost = abs(intervals1[i-1] - intervals2[j-1])
            dtw_matrix[i][j] = cost + min(
                dtw_matrix[i-1][j],      # deletion
                dtw_matrix[i][j-1],      # insertion
                dtw_matrix[i-1][j-1]     # match
            )
    
    # Calculate similarity from DTW distance
    dtw_distance = dtw_matrix[n][m]
    max_possible_distance = max(n, m) * 12  # 12 semitones in an octave
    
    # Normalize to 0-1 range
    similarity = 1.0 - (dtw_distance / max_possible_distance)
    return max(0.0, min(1.0, similarity))


def search_melodies(query_notes: List[Dict], database_notes: List[List[Dict]], threshold: float = 0.7) -> List[Tuple[int, float]]:
    """
    Search for matching melodies in the database.
    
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
