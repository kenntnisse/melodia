"""
Quick database check script for Melodia
"""
import sys
sys.path.insert(0, '.')

from app.database import SessionLocal
from app.models import Song, Melody

db = SessionLocal()
try:
    song_count = db.query(Song).count()
    melody_count = db.query(Melody).count()
    
    print(f"Total Songs: {song_count}")
    print(f"Total Melodies: {melody_count}")
    
    if song_count > 0:
        print("\nSample songs:")
        songs = db.query(Song).limit(5).all()
        for song in songs:
            print(f"  - {song.title} by {song.artist}")
    else:
        print("\nDatabase is empty. Run scripts/ingest_data.py to add sample songs.")
finally:
    db.close()
