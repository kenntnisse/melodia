"""
Melodia API - Main Application Entry Point
-------------------------------------------
This is the entry point for the FastAPI backend server.
It defines the main application instance and all API endpoints.
"""

from fastapi import FastAPI, UploadFile, File, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.database import SessionLocal
from app.models import Song, Melody
from app.services.melody_search import search_melodies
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
                note_sequence=notes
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
        if os.path.exists(temp_path):
            os.remove(temp_path)

@app.get("/api/search")
def search_melodies_endpoint(
    notes: str = Query(..., description="Comma-separated notes in format 'pitch,time,pitch,time...'"),
    threshold: float = Query(0.7, ge=0.0, le=1.0, description="Minimum similarity score (0.0-1.0)")
):
    """
    Search for matching melodies based on note input.
    
    Args:
        notes: Comma-separated sequence of pitches and times
        threshold: Minimum similarity score to return results
        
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
        
        # Get all melodies from database
        db = SessionLocal()
        try:
            melodies = db.query(Melody).all()
            
            if not melodies:
                return {"results": [], "message": "No songs in database yet"}
            
            # Extract note sequences
            db_note_sequences = [m.note_sequence for m in melodies]
            
            # Search for matches
            results = search_melodies(query_notes, db_note_sequences, threshold)
            
            # Format results with song information
            formatted_results = []
            for idx, similarity in results:
                melody = melodies[idx]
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
