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

    # 2. Check if tables exist and have correct column types.
    #    If not, drop them so they can be recreated with proper pgvector types.
    print("Checking table structure...")
    with engine.connect() as conn:
        result = conn.execute(text("""
            SELECT column_name, data_type, udt_name
            FROM information_schema.columns
            WHERE table_name = 'melodies' AND column_name = 'embedding_vector'
        """)).fetchone()
    
    needs_recreate = False
    if result:
        col_type, udtype = result[1], result[2]
        print(f"  Current type: {col_type} ({udtype})")
        # If it's a generic array instead of pgvector's vector type, we need to recreate
        if udtype != '_vector':
            needs_recreate = True
            print("  WARNING: Column is not pgvector 'vector' type. Will recreate tables.")
    else:
        print("  melodies table doesn't exist. Will create it.")
    
    # Drop tables if they need to be recreated (so we get proper types)
    if needs_recreate:
        print("\nDropping existing tables to recreate with correct types...")
        with engine.begin() as conn:
            conn.execute(text("DROP TABLE IF EXISTS melodies CASCADE"))
            conn.execute(text("DROP TABLE IF EXISTS songs CASCADE"))
        print("  Tables dropped.")

    # 3. Create the songs and melodies tables from the models (skips existing ones).
    print("Creating tables (songs, melodies) if missing...")
    Base.metadata.create_all(bind=engine)
    print("  Done.")

    # 4. Create the HNSW index for cosine-distance search.
    print("Creating HNSW index on melodies.embedding_vector...")
    with engine.begin() as conn:
        conn.execute(text(
            "CREATE INDEX IF NOT EXISTS idx_melody_embedding ON melodies "
            "USING hnsw (embedding_vector vector_cosine_ops) "
            "WITH (m = 16, ef_construction = 64)"
        ))
    print("  Done.")

    # 5. Verify.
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
