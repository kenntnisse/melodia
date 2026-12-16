"""
Database Configuration for Melodia
-----------------------------------
Handles the database connection, session management, and table initialization.
Uses SQLAlchemy to interact with PostgreSQL.
"""

import os
from sqlalchemy import create_engine, event, URL
from sqlalchemy.orm import sessionmaker
from app.models import Base

# Get database credentials from environment variable or use defaults
db_url = os.getenv("DATABASE_URL", "postgresql+psycopg2://melodia_user:melodia_password@localhost:5432/melodia_db")

# Build the URL explicitly to ensure psycopg2 dialect is used
from sqlalchemy.engine.url import make_url
url = make_url(db_url)

# Verify the dialect name is psycopg2 (not psycopg/v3)
if url.drivername != "postgresql+psycopg2":
    # Force psycopg2 dialect
    from sqlalchemy.dialects.postgresql import psycopg2
    url = url.set(drivername="postgresql+psycopg2")

# Create the database engine with explicit driver selection
engine = create_engine(url)

# Register the vector type with psycopg2 on every new connection.
@event.listens_for(engine, "connect")
def register_vector_types(dbapi_connection, connection_record):
    """Register pgvector types when a new database connection is created."""
    try:
        from pgvector.psycopg2 import register_vector
        register_vector(dbapi_connection)
    except ImportError:
        pass

# Create a session factory for database transactions
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def init_db():
    """
    Creates all database tables if they don't already exist.
    Used during initial setup or migration.
    """
    Base.metadata.create_all(bind=engine)

def get_db():
    """
    Dependency injection for FastAPI to get a database session.
    Ensures the session is closed after the request is complete.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
