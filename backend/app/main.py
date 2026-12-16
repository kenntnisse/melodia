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
from app.services.melody_search import rerank_candidates, embed_note_sequence
from app.services.llm_analysis import analyze_melody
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
    version="0.2.0"
)

# Add CORS middleware to allow frontend to make requests
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, replace with specific origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def extract_melody_from_midi(midi_path):
    """
    Extract melody from a MIDI file, calculating note durations.
    
    Args:
        midi_path: Path to the MIDI file
        
    Returns:
        List of note dictionaries with 'pitch', 'time', 'velocity', and 'duration' keys
    """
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
        
        notes = extract_melody_from_midi(temp_path)
        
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
        
        query_embedding = embed_note_sequence(query_notes)

        db = SessionLocal()
        try:
            # Stage 1: let pgvector's HNSW index (vector_cosine_ops) return the
            # top_k nearest melodies. Only these rows are loaded into Python.
            candidates = (
                db.query(Melody)
                .filter(Melody.embedding_vector.isnot(None))
                .order_by(Melody.embedding_vector.cosine_distance(query_embedding))
                .limit(top_k)
                .all()
            )

            if not candidates:
                if db.query(Melody.id).first() is None:
                    return {"results": [], "message": "No songs in database yet"}
                return {"results": [], "message": "No songs with embeddings yet. Run backfill script."}

            # Stage 2: DTW reranking on the candidates only
            results = rerank_candidates(
                query_notes,
                [m.note_sequence for m in candidates],
                threshold=threshold,
            )

            # Format results
            formatted_results = []
            for idx, similarity in results:
                song = candidates[idx].song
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


@app.get("/api/search/analyze")
def analyze_melody_endpoint(
    notes: str = Query(..., description="Comma-separated notes in format 'pitch,time,pitch,time...'"),
    threshold: float = Query(0.7, ge=0.0, le=1.0, description="Minimum similarity score (0.0-1.0)"),
    top_k: int = Query(5, ge=1, le=20, description="Number of similar songs to find"),
    llm_model: str = Query(None, description="LLM model to use for analysis (uses HARNESS_MODEL env var if not specified)")
):
    """
    Analyze a melody using LLM + database search.
    
    This endpoint:
      1. Searches the database for similar melodies (using pgvector + DTW)
      2. Sends the melody and similar songs to an LLM for analysis
      3. Returns both the database matches and LLM analysis
    
    Args:
        notes: Comma-separated sequence of pitches and times
        threshold: Minimum similarity score for database matches
        top_k: Number of similar songs to find in database
        llm_model: Model name to use (optional, uses HARNESS_MODEL env var if not specified)
        
    Returns:
        Dict with 'llm_analysis' (str), 'similar_songs' (list), and 'model' (str)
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
        
        # Step 1: Search database for similar melodies
        db = SessionLocal()
        try:
            query_embedding = embed_note_sequence(query_notes)
            
            candidates = (
                db.query(Melody)
                .filter(Melody.embedding_vector.isnot(None))
                .order_by(Melody.embedding_vector.cosine_distance(query_embedding))
                .limit(top_k)
                .all()
            )

            similar_songs = []
            if candidates:
                results = rerank_candidates(
                    query_notes,
                    [m.note_sequence for m in candidates],
                    threshold=threshold,
                )
                
                for idx, similarity in results:
                    song = candidates[idx].song
                    similar_songs.append({
                        "song_id": song.id,
                        "title": song.title,
                        "artist": song.artist,
                        "similarity": round(similarity, 3)
                    })
        finally:
            db.close()

        # Step 2: Send to LLM for analysis
        try:
            llm_result = analyze_melody(
                notes=query_notes,
                similar_songs=similar_songs if similar_songs else None,
                model=llm_model,
            )
        except ValueError as e:
            # LLM not configured - return database results only
            logger.warning(f"LLM analysis unavailable: {e}")
            return {
                "llm_analysis": None,
                "similar_songs": similar_songs,
                "model": None,
                "message": "LLM not configured. Set LITELLM_BASE_URL and LITELLM_API_KEY to enable analysis."
            }

        # Step 3: Return combined results
        return {
            "llm_analysis": llm_result["analysis"],
            "similar_songs": similar_songs,
            "model": llm_result["model"],
        }
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Analysis error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Analysis error: {str(e)}")
