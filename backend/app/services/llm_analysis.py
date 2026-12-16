"""
LLM Melody Analysis Service
----------------------------
Sends melody data to an LLM via LiteLLM for analysis of melodic tropes, 
musical devices, and similar song recommendations.

Requires a .env file in the backend directory with:
    LITELLM_BASE_URL=https://your-litellm-proxy-url
    LITELLM_API_KEY=your-api-key
    HARNESS_MODEL=model-name (optional, defaults to gpt-4o-mini)
"""
import os
import logging
from typing import List, Dict, Optional
from pathlib import Path
import requests
from dotenv import load_dotenv

# Load environment variables from .env file in the backend directory
# Try multiple locations to support both local dev and Docker
_env_locations = [
    Path(__file__).resolve().parent.parent / ".env",  # backend/.env (local)
    Path("/app/.env"),  # Docker container
    Path(".env"),  # Current directory
]

for env_location in _env_locations:
    if env_location.exists():
        load_dotenv(dotenv_path=env_location)
        break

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
    model: Optional[str] = None,
) -> Dict:
    """
    Send melody data to LiteLLM for analysis.
    
    Args:
        notes: List of note dictionaries with 'pitch', 'time', 'velocity', 'duration'
        similar_songs: Optional list of similar songs from database search
        model: Model name to use (optional, uses HARNESS_MODEL env var or defaults to gpt-4o-mini)
        
    Returns:
        Dict with 'analysis' (str) and 'model' (str) keys
    """
    # Get LiteLLM configuration from environment variables
    base_url = os.environ.get("LITELLM_BASE_URL")
    api_key = os.environ.get("LITELLM_API_KEY")
    
    if not base_url:
        raise ValueError(
            "LITELLM_BASE_URL environment variable not set. "
            "Example: http://localhost:8000/v1"
        )
    
    if not api_key:
        raise ValueError(
            "LITELLM_API_KEY environment variable not set."
        )
    
    # Use model from parameter, HARNESS_MODEL env var, or default
    if model is None:
        model = os.environ.get("HARNESS_MODEL", "gpt-4o-mini")
    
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
    
    # Build the LiteLLM request URL (add /v1 prefix if not present)
    base_url = base_url.rstrip('/')
    if not base_url.endswith('/v1'):
        base_url += '/v1'
    url = f"{base_url}/chat/completions"
    
    # Build payload - match harness format: only model, messages, tools
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_message},
        ],
        "tools": [],
    }
    
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
        "User-Agent": "melodia/1.0",
    }
    
    # Make the request to LiteLLM
    try:
        response = requests.post(url, json=payload, headers=headers, timeout=60)
        response.raise_for_status()
        data = response.json()
        
        # Extract the analysis text from the response
        message = data['choices'][0]['message']
        
        # Handle both regular responses and reasoning models (like Claude)
        analysis_text = message.get('content', '') or message.get('reasoning_content', '')
        
        if not analysis_text:
            raise ValueError("No content found in LLM response")
        
        return {
            "analysis": analysis_text,
            "model": model,
        }
    except requests.exceptions.HTTPError as e:
        logger.error(f"LiteLLM HTTP error: {e}")
        try:
            error_body = response.text
            logger.error(f"Response body: {error_body}")
        except:
            pass
        raise RuntimeError(f"Failed to get LLM response: {e}")
    except requests.exceptions.RequestException as e:
        logger.error(f"LiteLLM request failed: {e}")
        raise RuntimeError(f"Failed to get LLM response: {e}")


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
