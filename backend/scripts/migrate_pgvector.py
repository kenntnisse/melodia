"""
Database migration: enable pgvector, create tables, and add the HNSW index.

Safe to run on a fresh database or an existing one (every step is idempotent).

Run from the backend directory:
    python -m scripts.migrate_pgvector

Or inside the Docker backend container:
    docker exec -it melodia_backend python -m scripts.migrate_pgvector
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import text

from app.database import engine
from app.models import Base


def migrate():
    # 1. Enable the pgvector extension. This must come before create_all,
    #    because the embedding_vector column uses the vector type.
    print("Enabling pgvector extension...")
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    print("  Done.")

    # 2. Create the songs and melodies tables from the models (skips existing ones).
    print("Creating tables (songs, melodies) if missing...")
    Base.metadata.create_all(bind=engine)
    print("  Done.")

    # 3. Create the HNSW index for cosine-distance search.
    print("Creating HNSW index on melodies.embedding_vector...")
    with engine.begin() as conn:
        conn.execute(text(
            "CREATE INDEX IF NOT EXISTS idx_melody_embedding ON melodies "
            "USING hnsw (embedding_vector vector_cosine_ops) "
            "WITH (m = 16, ef_construction = 64)"
        ))
    print("  Done.")

    # 4. Verify.
    with engine.connect() as conn:
        row = conn.execute(text(
            "SELECT indexname FROM pg_indexes "
            "WHERE tablename = 'melodies' AND indexname = 'idx_melody_embedding'"
        )).fetchone()
    if row:
        print("\nMigration complete. Index verified: idx_melody_embedding")
    else:
        print("\nWARNING: index idx_melody_embedding not found after creation.")


if __name__ == "__main__":
    migrate()
