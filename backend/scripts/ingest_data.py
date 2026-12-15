"""
Data Ingestion Script for Melodia
----------------------------------
This script downloads sample MIDI files from public sources, 
extracts their melody data, and saves them to the PostgreSQL database.
"""

import os
import sys
import requests
import mido
from sqlalchemy.orm import Session

# Add the parent directory to the path so we can import 'app'
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal, engine
from app.models import Song, Melody

# ------------------------------------------------------------------
# Configuration: Source URLs for MIDI Files
# ------------------------------------------------------------------
# We are using public domain MIDI files from midiworld.com for testing.
SAMPLE_FILES = [
    "https://www.midiworld.com/files/1148.mid",
    "https://www.midiworld.com/files/1025.mid",
    "https://www.midiworld.com/files/1352.mid",
]

def extract_melody(midi_path):
    """
    Extracts the melody from a MIDI file.
    Currently, it simply collects all note-on events sorted by time.
    """
    try:
        mid = mido.MidiFile(midi_path)
        notes = []
        
        for track in mid.tracks:
            for msg in track:
                # Only capture note-on messages with velocity > 0
                if msg.type == 'note_on' and msg.velocity > 0:
                    notes.append({
                        'pitch': msg.note,
                        'time': msg.time,
                        'velocity': msg.velocity
                    })
        return notes
    except Exception as e:
        print(f"  [Error] Failed to parse MIDI structure: {e}")
        return []

def ingest():
    print("="*50)
    print("Starting Data Ingestion...")
    print("="*50)
    
    db = SessionLocal()
    try:
        for i, url in enumerate(SAMPLE_FILES):
            print(f"\n[Step 1/3] Downloading file {i+1}/{len(SAMPLE_FILES)}...")
            print(f"  Source: {url}")
            
            response = requests.get(url)
            
            # Check if download was successful
            if response.status_code != 200:
                print(f"  [Error] HTTP {response.status_code}. Skipping.")
                continue
                
            # Save temp MIDI file to disk for processing
            temp_path = f"/tmp/song_{i}.mid"
            with open(temp_path, 'wb') as f:
                f.write(response.content)
            
            print(f"[Step 2/3] Extracting melody data...")
            try:
                melody_data = extract_melody(temp_path)
                
                if not melody_data:
                    print("  [Warning] No notes found in this file.")
                    continue
                    
                print(f"  Found {len(melody_data)} notes.")
                
                print("[Step 3/3] Saving to Database...")
                
                # Create Song entry
                song = Song(
                    title=f"Sample Song {i+1}",
                    artist="Public Domain",
                    metadata_json={"source": "midiworld"}
                )
                db.add(song)
                db.flush() # Get the ID
                
                # Create Melody entry
                melody = Melody(
                    song_id=song.id,
                    raw_midi_data=response.content,
                    note_sequence=melody_data
                )
                db.add(melody)
                
                print(f"  [Success] Saved: {song.title}")
                
            except Exception as e:
                print(f"  [Error] Processing failed: {e}")
            
            # Clean up temp file
            if os.path.exists(temp_path):
                os.remove(temp_path)
        
        db.commit()
        print("\n" + "="*50)
        print("Ingestion Complete!")
        print("="*50)
    finally:
        db.close()

if __name__ == "__main__":
    ingest()
