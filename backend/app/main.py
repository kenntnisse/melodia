"""
Melodia API - Main Application Entry Point
-------------------------------------------
This is the entry point for the FastAPI backend server.
It defines the main application instance and root endpoint.
"""

from fastapi import FastAPI, UploadFile, File, HTTPException
from sqlalchemy.orm import Session
from app.database import SessionLocal
from app.models import Song, Melody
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
    """
    Root endpoint that returns a welcome message.
    Used to verify the backend is running correctly.
    """
    return {"message": "Welcome to Melodia"}

@app.get("/api/")
def read_api_root():
    """
    API root endpoint for frontend connectivity check.
    """
    return {"message": "Welcome to Melodia"}

@app.post("/api/upload")
async def upload_midi(file: UploadFile = File(...)):
    """
    Endpoint to upload MIDI files and extract melody data.
    Saves the song and melody to the database.
    """
    logger.info(f"Received file: {file.filename}")
    
    # Check if file is a MIDI file
    if not file.filename.endswith('.mid'):
        logger.warning(f"Invalid file type: {file.filename}")
        raise HTTPException(status_code=400, detail="Only .mid files are allowed")
    
    try:
        # Read the file content
        content = await file.read()
        logger.info(f"File size: {len(content)} bytes")
        
        # Save to temp file for processing
        temp_path = f"/tmp/upload_{uuid.uuid4()}.mid"
        with open(temp_path, 'wb') as f:
            f.write(content)
        
        # Extract melody data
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
        
        # Save to database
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
        # Re-raise HTTP exceptions as-is
        raise
    except Exception as e:
        logger.error(f"Processing error: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Processing error: {str(e)}")
    finally:
        # Clean up temp file
        if os.path.exists(temp_path):
            os.remove(temp_path)
