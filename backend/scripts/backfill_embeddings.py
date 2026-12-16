"""
Backfill: generate vector embeddings for all existing melodies.

Run after the pgvector migration and before enabling vector search:
    cd backend && python -m scripts.backfill_embeddings

This script is idempotent — it skips rows that already have embeddings.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal
from app.models import Melody
from app.services.melody_search import embed_note_sequence


def backfill():
    db = SessionLocal()
    try:
        # Find melodies without embeddings
        missing = db.query(Melody).filter(Melody.embedding_vector == None).all()
        
        if not missing:
            print("All melodies already have embeddings. Nothing to do.")
            return
        
        print(f"Found {len(missing)} melodies without embeddings.")
        
        updated = 0
        for melody in missing:
            try:
                embedding = embed_note_sequence(melody.note_sequence)
                melody.embedding_vector = embedding
                updated += 1
                
                if updated % 100 == 0:
                    db.commit()
                    print(f"  Updated {updated}/{len(missing)}...")
                    
            except Exception as e:
                print(f"  Error processing melody {melody.id}: {e}")
        
        db.commit()
        print(f"\nBackfill complete. Updated {updated} melodies.")
        
    finally:
        db.close()


if __name__ == "__main__":
    backfill()
