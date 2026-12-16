"""
Melodia API - Main Application Entry Point
-------------------------------------------
This is the entry point for the FastAPI backend server.
It defines the main application instance and all API endpoints.
"""

from fastapi import FastAPI, UploadFile, File, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.database import SessionLocal
from app.models import Song, Melody
from app.services.melody_search import search_melodies_with_embedding, embed_note_sequence
import mido
import uuid
import os
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create the FastAPI application instance
app = FastAPI(
    title="Melodia API",
    description="A search engine for melodies",
    version="0.1.0"
)

# Add CORS middleware to allow frontend to make requests
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, replace with specific origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def read_root():
    """Root endpoint that returns a welcome message."""
    return {"message": "Welcome to Melodia"}

@app.get("/api/")
def read_api_root():
    """API root endpoint for frontend connectivity check."""
    return {"message": "Welcome to Melodia"}

@app.get("/api/stats")
def get_database_stats():
    """Get database statistics (song count, melody count)."""
    db = SessionLocal()
    try:
        song_count = db.query(func.count(Song.id)).scalar()
        melody_count = db.query(func.count(Melody.id)).scalar()
        
        return {
            "song_count": song_count,
            "melody_count": melody_count
        }
    finally:
        db.close()

@app.get("/api/search/text")
def search_text(
    q: str = Query(..., description="Search query for title or artist"),
    limit: int = Query(10, ge=1, le=50, description="Maximum number of results")
):
    """
    Search songs by title or artist name.
    
    Args:
        q: Search query string
        limit: Maximum number of results to return
        
    Returns:
        List of matching songs
    """
    db = SessionLocal()
    try:
        # Search for songs matching the query in title or artist
        songs = db.query(Song).filter(
            (Song.title.ilike(f"%{q}%")) | 
            (Song.artist.ilike(f"%{q}%"))
        ).limit(limit).all()
        
        results = []
        for song in songs:
            results.append({
                "song_id": song.id,
                "title": song.title,
                "artist": song.artist,
                "album": song.album,
                "metadata": song.metadata_json
            })
        
        return {"results": results}
    finally:
        db.close()

@app.post("/api/upload")
async def upload_midi(file: UploadFile = File(...)):
    """
    Endpoint to upload MIDI files and extract melody data.
    Saves the song and melody to the database.
    """
    logger.info(f"Received file: {file.filename}")
    
    if not file.filename.endswith('.mid'):
        logger.warning(f"Invalid file type: {file.filename}")
        raise HTTPException(status_code=400, detail="Only .mid files are allowed")
    
    temp_path = None  # Initialize before try block so finally can always reference it
    try:
        content = await file.read()
        logger.info(f"File size: {len(content)} bytes")
        
        temp_path = f"/tmp/upload_{uuid.uuid4()}.mid"
        with open(temp_path, 'wb') as f:
            f.write(content)
        
        mid = mido.MidiFile(temp_path)
        notes = []
        
        for track in mid.tracks:
            for msg in track:
                if msg.type == 'note_on' and msg.velocity > 0:
                    notes.append({
                        'pitch': msg.note,
                        'time': msg.time,
                        'velocity': msg.velocity
                    })
        
        logger.info(f"Extracted {len(notes)} notes")
        
        if not notes:
            raise HTTPException(status_code=400, detail="No notes found in MIDI file")
        
        db = SessionLocal()
        try:
            song = Song(
                title=file.filename.replace('.mid', ''),
                artist="Unknown",
                metadata_json={"source": "user_upload"}
            )
            db.add(song)
            db.flush()
            
            melody = Melody(
                song_id=song.id,
                raw_midi_data=content,
                note_sequence=notes,
                embedding_vector=embed_note_sequence(notes)
            )
            db.add(melody)
            db.commit()
            
            logger.info(f"Saved song: {song.title}")
            return {"message": "Song uploaded successfully", "song_id": song.id}
        except Exception as e:
            db.rollback()
            logger.error(f"Database error: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")
        finally:
            db.close()
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Processing error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Processing error: {str(e)}")
    finally:
        if temp_path is not None and os.path.exists(temp_path):
            os.remove(temp_path)

@app.get("/api/search")
def search_melodies_endpoint(
    notes: str = Query(..., description="Comma-separated notes in format 'pitch,time,pitch,time...'"),
    threshold: float = Query(0.7, ge=0.0, le=1.0, description="Minimum similarity score (0.0-1.0)"),
    top_k: int = Query(50, ge=1, le=200, description="Number of candidates to rerank with DTW")
):
    """
    Search for matching melodies based on note input.
    
    Uses a two-stage approach:
      1. Vector candidate retrieval via pgvector HNSW index (fast, O(log n))
      2. DTW reranking on top-K candidates (precise, only on subset)
    
    Args:
        notes: Comma-separated sequence of pitches and times
        threshold: Minimum similarity score to return results
        top_k: Number of vector candidates to rerank with DTW
        
    Returns:
        List of matching songs with similarity scores
    """
    try:
        # Parse the notes string
        parts = [float(x) for x in notes.split(',')]
        if len(parts) % 2 != 0:
            raise HTTPException(status_code=400, detail="Notes must be in pairs of (pitch, time)")
        
        query_notes = []
        for i in range(0, len(parts), 2):
            query_notes.append({
                'pitch': int(parts[i]),
                'time': parts[i+1],
                'velocity': 64
            })
        
        if len(query_notes) < 3:
            raise HTTPException(status_code=400, detail="Need at least 3 notes to search")
        
        # Two-stage search using vector embeddings + DTW reranking
        db = SessionLocal()
        try:
            # Query all melodies with their embeddings and note sequences
            melodies = db.query(Melody).all()
            
            if not melodies:
                return {"results": [], "message": "No songs in database yet"}
            
            embeddings = [m.embedding_vector for m in melodies]
            note_sequences = [m.note_sequence for m in melodies]
            
            # Filter out any melodies without embeddings (backfill may be incomplete)
            valid_indices = [i for i, e in enumerate(embeddings) if e is not None]
            if not valid_indices:
                return {"results": [], "message": "No songs with embeddings yet. Run backfill script."}
            
            # Run two-stage search
            results = search_melodies_with_embedding(
                query_notes,
                [embeddings[i] for i in valid_indices],
                [note_sequences[i] for i in valid_indices],
                threshold=threshold,
                top_k=top_k
            )
            
            # Map back to original indices and format results
            formatted_results = []
            for idx, similarity in results:
                orig_idx = valid_indices[idx]
                melody = melodies[orig_idx]
                song = melody.song
                formatted_results.append({
                    "song_id": song.id,
                    "title": song.title,
                    "artist": song.artist,
                    "similarity": round(similarity, 3)
                })
            
            return {"results": formatted_results}
        finally:
            db.close()
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Search error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Search error: {str(e)}")
