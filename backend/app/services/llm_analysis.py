"""
LLM Melody Analysis Service
----------------------------
Sends melody data to an LLM for analysis of melodic tropes, musical devices,
and similar song recommendations.

Requires OPENAI_API_KEY environment variable.
"""
import os
import logging
from typing import List, Dict, Optional

logger = logging.getLogger(__name__)

# System prompt for melodic analysis
SYSTEM_PROMPT = """You are a music theory expert and melody analyst. Your job is to analyze melodies and provide insights about their musical characteristics.

When analyzing a melody, consider:

1. **Melodic Trope/Pattern**: Identify any recognizable melodic patterns (e.g., descending scale, ascending arpeggio, stepwise motion, leaps, sequences, ostinatos).

2. **Musical Devices**: Identify specific musical devices used:
   - Repetition/variation
   - Sequence (repeating at different pitch levels)
   - Inversion
   - Retrograde
   - Diminution/augmentation
   - Call and response
   - Cadence patterns

3. **Characteristics**:
   - Range (narrow/wide)
   - Contour (ascending, descending, arch-shaped, etc.)
   - Rhythmic character
   - Key/mode implications

4. **Similar Songs**: Based on the melodic analysis, suggest 2-3 well-known songs or musical pieces that share similar melodic characteristics. Explain WHY they're similar.

Format your response clearly with these sections:
- **Melodic Analysis**: Your detailed analysis
- **Musical Devices**: List of devices identified
- **Similar Songs**: Recommendations with explanations

Be concise but informative. Use proper music theory terminology."""


def analyze_melody(
    notes: List[Dict],
    similar_songs: Optional[List[Dict]] = None,
    model: str = "gpt-4o-mini",
) -> Dict:
    """
    Send melody data to OpenAI for analysis.
    
    Args:
        notes: List of note dictionaries with 'pitch', 'time', 'velocity', 'duration'
        similar_songs: Optional list of similar songs from database search
        model: OpenAI model to use
        
    Returns:
        Dict with 'analysis' (str) and 'model' (str) keys
    """
    try:
        from openai import OpenAI
    except ImportError:
        raise ImportError(
            "openai package not installed. Run: pip install openai"
        )
    
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise ValueError(
            "OPENAI_API_KEY environment variable not set. "
            "Get one from https://platform.openai.com/api-keys"
        )
    
    client = OpenAI(api_key=api_key)
    
    # Format notes for the LLM in a readable way
    notes_str = format_notes_for_llm(notes)
    
    # Build the user message
    user_message = f"""Please analyze this melody:

{notes_str}"""
    
    if similar_songs:
        songs_str = "\n\n**Songs from database that are melodically similar:**\n"
        for song in similar_songs:
            songs_str += f"- {song['title']} by {song['artist']} (similarity: {song['similarity']})\n"
        user_message += f"\n{songs_str}\n\nBased on this melody and the similar songs found, please provide your analysis."
    else:
        user_message += "\n\nPlease provide a complete melodic analysis of this melody."
    
    # Call OpenAI API
    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_message},
        ],
        temperature=0.7,
        max_tokens=1000,
    )
    
    analysis_text = response.choices[0].message.content
    
    return {
        "analysis": analysis_text,
        "model": model,
    }


def format_notes_for_llm(notes: List[Dict]) -> str:
    """
    Format notes into a readable string for the LLM.
    
    Args:
        notes: List of note dictionaries
        
    Returns:
        Formatted string representation of the melody
    """
    if not notes:
        return "No notes provided."
    
    lines = []
    for i, note in enumerate(notes):
        pitch_name = midi_note_to_name(note['pitch'])
        duration_beats = note.get('duration', 480) / 480.0  # Convert ticks to beats (assuming 480 ticks/beat)
        lines.append(f"Note {i+1}: {pitch_name} at time {note['time']}, duration ~{duration_beats:.1f} beats")
    
    return "\n".join(lines)


def midi_note_to_name(pitch: int) -> str:
    """Convert MIDI pitch number to note name (e.g., 60 -> C4)."""
    note_names = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']
    octave = (pitch // 12) - 1
    note_name = note_names[pitch % 12]
    return f"{note_name}{octave}"
