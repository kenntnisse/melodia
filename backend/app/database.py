"""
Database Configuration for Melodia
-----------------------------------
Handles the database connection, session management, and table initialization.
Uses SQLAlchemy to interact with PostgreSQL.
"""

import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.models import Base

# Get database URL from environment variable (provided by docker-compose or .env)
# Default is local PostgreSQL setup for development
# Note: +psycopg2 is required because only psycopg2-binary is installed, not psycopg3.
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql+psycopg2://melodia_user:melodia_password@localhost:5432/melodia_db")

# Create the database engine
engine = create_engine(DATABASE_URL)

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
