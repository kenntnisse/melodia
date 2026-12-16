# Melodia 🎵

A search engine for melodies. Find songs based on sheet music images or direct note input.

## Features
- **Melody Search**: Find songs by humming, drawing notes, or uploading sheet music.
- **Music Transcription**: Convert sheet music images to digital notation.
- **Comparison Tools**: Compare melody intervals and rhythm.

## Tech Stack
- **Backend**: Python (FastAPI), Music21, Librosa
- **Frontend**: React.js (Vite)
- **Database**: PostgreSQL with [pgvector](https://github.com/pgvector/pgvector) for fast melody similarity search

---

## Getting Started

You can run this project locally on your machine or using Docker.

### Option 1: Local Setup (No Docker)

#### Prerequisites
*   **Python 3.9+**
*   **Yarn** (or npm)
*   **PostgreSQL 15+ with pgvector extension**

#### 1. Install pgvector

pgvector enables fast approximate nearest-neighbor search on melody embeddings.

```bash
# Debian/Ubuntu
sudo apt install postgresql-15-pgvector

# Or build from source
git clone https://github.com/pgvector/pgvector.git
cd pgvector
make
sudo make install

# Then enable it in your database:
psql -U postgres -d melodia_db -c "CREATE EXTENSION vector;"
```

#### 2. Database Setup
First, ensure PostgreSQL is running and create the database:

```bash
# Log in to psql (default user is usually 'postgres')
psql -U postgres

# Run these SQL commands inside the prompt:
CREATE DATABASE melodia_db;
CREATE USER melodia_user WITH PASSWORD 'melodia_password';
GRANT ALL PRIVILEGES ON DATABASE melodia_db TO melodia_user;
\q

# Enable pgvector extension
psql -U postgres -d melodia_db -c "CREATE EXTENSION vector;"
```

#### 3. Backend Setup
```bash
cd backend

# Create virtual environment
python -m venv .venv

# Activate it
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Initialise tables and the HNSW index on embedding_vector
python -m scripts.migrate_pgvector

# (Optional) Backfill embeddings for existing melodies
python -m scripts.backfill_embeddings

# Start the server on port 8001
DATABASE_URL=postgresql+psycopg2://melodia_user:melodia_password@localhost:5432/melodia_db uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
```

#### 4. Frontend Setup
Open a **new terminal** window:
```bash
cd frontend
yarn install
yarn dev
```

---

### Option 2: Docker Setup (Recommended)

If you have Docker installed, this is the easiest way to run the app. The `pgvector/pgvector:pg15` image includes the pgvector extension pre-installed.

1.  **Build and Start Services**:
    ```bash
    docker-compose up --build
    ```

2.  **Initialise the database** (first time only):
    ```bash
    # Inside the backend container
    docker exec -it melodia_backend python -m scripts.migrate_pgvector
    docker exec -it melodia_backend python -m scripts.backfill_embeddings
    ```

3.  **Run Frontend**:
    Open a **new terminal** window:
    ```bash
    cd frontend
    yarn install
    yarn dev
    ```

---

## Melody Search Architecture

Melodia uses a **two-stage search** pipeline to balance speed and accuracy:

### Stage 1 — Vector candidate retrieval (fast, O(log n))
Each melody is converted into a fixed-length **30-dimensional embedding vector** that captures its interval distribution, pitch range, note count, and rhythm characteristics. These vectors are stored in the `melody.embedding_vector` column and indexed with an **HNSW (Hierarchical Navigable Small World)** graph index on PostgreSQL.

When a user hums or draws a melody, the query is converted to the same vector representation, and the HNSW index quickly retrieves the top-K most similar stored melodies by cosine distance.

### Stage 2 — DTW reranking (precise, only on candidates)
The top-K candidates from stage 1 are then ranked using **Dynamic Time Warping (DTW)** on interval sequences. DTW compares melodies regardless of tempo and handles different lengths, giving a precise similarity score.

This two-stage approach means the expensive DTW calculation runs on at most `top_k` candidates (default 50) instead of every song in the database.

### Embedding dimensions (30 total)
| Range | Feature | Description |
|-------|---------|-------------|
| 0–24 | Interval histogram | Count of pitch intervals from -12 to +12 semitones, normalised |
| 25 | Note count | Log-scaled number of notes (normalised against ~500) |
| 26 | Pitch range | `(max_pitch - min_pitch) / 84` |
| 27 | Avg duration | Average note duration, normalised against whole-note (16 divisions) |
| 28 | Min duration | Shortest note duration, normalised |
| 29 | Max duration | Longest note duration, normalised |

---

## Project Structure
```text
melodia/
├── backend/          # Python FastAPI backend
│   ├── app/
│   │   ├── main.py           # Entry point + API endpoints
│   │   ├── models.py         # Database schemas (Song, Melody)
│   │   ├── database.py       # DB connection + session management
│   │   └── services/
│   │       └── melody_search.py  # Embedding, DTW, two-stage search
│   ├── scripts/              # Utility scripts
│   │   ├── ingest_data.py    # Download & import sample MIDI files
│   │   ├── migrate_pgvector.py   # Create pgvector extension + HNSW index
│   │   └── backfill_embeddings.py  # Generate embeddings for existing melodies
│   ├── tests/
│   │   ├── test_upload.py    # Upload endpoint error-path tests
│   │   └── test_search.py    # Embedding & search logic tests
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/         # React.js frontend
│   ├── src/
│   └── package.json
├── docker-compose.yml
└── README.md
```
