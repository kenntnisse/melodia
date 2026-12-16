"""
Database Models for Melodia
---------------------------
Defines the SQLAlchemy models for the 'songs' and 'melodies' tables.
These models map directly to the database schema.
"""

from sqlalchemy import Column, Integer, String, ForeignKey, LargeBinary, DateTime, JSON
from sqlalchemy.orm import relationship, declarative_base
import uuid
from datetime import datetime
from pgvector.sqlalchemy import Vector

# Base class for all models
Base = declarative_base()

class Song(Base):
    """
    Represents a song in the database.
    Stores metadata like title, artist, and source information.
    """
    __tablename__ = "songs"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    title = Column(String, nullable=False)
    artist = Column(String, nullable=False)
    album = Column(String, nullable=True)
    
    # JSONB column for flexible metadata (genre, tags, etc.)
    metadata_json = Column(JSON, default={})  
    
    source_url = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationship to the melody data (one-to-one)
    melody = relationship("Melody", back_populates="song", uselist=False)

class Melody(Base):
    """
    Represents the searchable melody data for a song.
    Stores both raw MIDI data and processed note sequences.
    """
    __tablename__ = "melodies"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    song_id = Column(String, ForeignKey("songs.id"), nullable=False)
    
    # Raw MIDI file data (stored as binary bytes)
    raw_midi_data = Column(LargeBinary, nullable=True)
    
    # Normalized note sequence for search (e.g., [{"pitch": 60, "duration": 1.0}])
    note_sequence = Column(JSON, nullable=False)
    
    # Vector embedding for fast approximate nearest-neighbor search
    # Dimension: 30 (interval histogram + aggregate stats)
    embedding_vector = Column(Vector(30), nullable=True)

    # Relationship back to the song
    song = relationship("Song", back_populates="melody")
