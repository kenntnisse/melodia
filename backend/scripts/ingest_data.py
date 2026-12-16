"""
Data Ingestion Script for Melodia
----------------------------------
Loads sample MIDI files, extracts their melody data, generates embeddings,
and saves them to the PostgreSQL database.

Sample MIDI files are included in backend/sample_midi/ directory.

Run from the backend directory:
    python -m scripts.ingest_data
"""
import os
import sys
import mido
from sqlalchemy.orm import Session

# Add the parent directory to the path so we can import 'app'
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal, engine
from app.models import Song, Melody
from app.services.melody_search import embed_note_sequence


# ------------------------------------------------------------------
# Configuration: Sample MIDI files directory
# ------------------------------------------------------------------
SAMPLE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'sample_midi')

# Map MIDI filenames to song titles (without .mid extension)
SONG_NAMES = {
    'happy_birthday': 'Happy Birthday',
    'twinkle_twinkle': 'Twinkle Twinkle Little Star',
    'mary_had_a_little_lamb': 'Mary Had a Little Lamb',
    'ode_to_joy': 'Ode to Joy',
    'scale_c_major': 'C Major Scale',
    'arpeggio_c_major': 'C Major Arpeggio',
}


def extract_melody(midi_path):
    """
    Extracts the melody from a MIDI file.
    Collects all note-on events, calculates their durations by pairing
    note_on with corresponding note_off events across all tracks.
    
    Args:
        midi_path: Path to the MIDI file
        
    Returns:
        List of note dictionaries with 'pitch', 'time', 'velocity', and 'duration' keys
    """
    try:
        mid = mido.MidiFile(midi_path)
        
        # Track active notes: pitch -> {'start_time': int, 'velocity': int}
        active_notes = {}
        notes = []
        
        for track in mid.tracks:
            current_time = 0
            
            for msg in track:
                current_time += msg.time
                
                if msg.type == 'note_on' and msg.velocity > 0:
                    # Start tracking this note
                    active_notes[msg.note] = {
                        'start_time': current_time,
                        'velocity': msg.velocity
                    }
                    
                elif msg.type == 'note_off' or (msg.type == 'note_on' and msg.velocity == 0):
                    # End of a note
                    pitch = msg.note
                    if pitch in active_notes:
                        start_info = active_notes.pop(pitch)
                        duration = current_time - start_info['start_time']
                        
                        notes.append({
                            'pitch': pitch,
                            'time': start_info['start_time'],
                            'velocity': start_info['velocity'],
                            'duration': max(duration, 1)  # Minimum duration of 1 tick
                        })
        
        # Handle any notes that were never closed (end at file end)
        for pitch, info in active_notes.items():
            notes.append({
                'pitch': pitch,
                'time': info['start_time'],
                'velocity': info['velocity'],
                'duration': 480  # Default duration for unclosed notes
            })
        
        # Sort by time to ensure proper ordering
        notes.sort(key=lambda x: x['time'])
        return notes
    except Exception as e:
        print(f"  [Error] Failed to parse MIDI structure: {e}")
        return []


def ingest():
    """
    Main ingestion function.
    Loads all MIDI files from the sample_midi directory, extracts melody data,
    generates embeddings, and saves to the database.
    """
    print("=" * 50)
    print("Starting Data Ingestion...")
    print(f"Loading MIDI files from: {SAMPLE_DIR}")
    print("=" * 50)

    # Check if sample directory exists
    if not os.path.exists(SAMPLE_DIR):
        print(f"\n[Error] Sample MIDI directory not found: {SAMPLE_DIR}")
        print("Please run generate_samples.py first to create sample MIDI files.")
        return

    # Get list of MIDI files
    midi_files = [f for f in os.listdir(SAMPLE_DIR) if f.endswith('.mid')]
    
    if not midi_files:
        print(f"\n[Error] No MIDI files found in {SAMPLE_DIR}")
        print("Please run generate_samples.py first to create sample MIDI files.")
        return

    print(f"Found {len(midi_files)} MIDI files to process.\n")

    db = SessionLocal()
    try:
        for i, filename in enumerate(sorted(midi_files)):
            midi_path = os.path.join(SAMPLE_DIR, filename)
            song_title = SONG_NAMES.get(filename.replace('.mid', ''), f"Sample Song {i + 1}")
            
            print(f"[{i + 1}/{len(midi_files)}] Processing: {filename}")

            # Extract melody data
            print("  Extracting melody data...")
            melody_data = extract_melody(midi_path)

            if not melody_data:
                print("  [Warning] No notes found in this file. Skipping.")
                continue

            print(f"  Found {len(melody_data)} notes.")

            # Generate the embedding vector for this melody
            print("  Generating embedding...")
            embedding = embed_note_sequence(melody_data)
            print(f"  Embedding generated ({len(embedding)} dimensions).")

            # Save to Database
            print("  Saving to database...")

            # Create Song entry
            song = Song(
                title=song_title,
                artist="Sample Collection",
                metadata_json={"source": "local_samples"}
            )
            db.add(song)
            db.flush()  # Get the ID

            # Read raw MIDI content for storage
            with open(midi_path, 'rb') as f:
                raw_midi_data = f.read()

            # Create Melody entry WITH embedding
            melody = Melody(
                song_id=song.id,
                raw_midi_data=raw_midi_data,
                note_sequence=melody_data,
                embedding_vector=embedding
            )
            db.add(melody)

            print(f"  [Success] Saved: {song.title}")
            print()

        db.commit()
        print("=" * 50)
        print("Ingestion Complete!")
        print("=" * 50)
    except Exception as e:
        db.rollback()
        print(f"\n[Error] Ingestion failed: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    ingest()
