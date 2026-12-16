# Melodia 🎵

A search engine for melodies. Find songs based on sheet music images or direct note input.

## Features
- **Melody Search**: Find songs by humming, drawing notes, or uploading sheet music.
- **Music Transcription**: Convert sheet music images to digital notation.
- **Comparison Tools**: Compare melody intervals and rhythm.
- **LLM-Powered Melodic Analysis**: Get AI-powered insights about melodic tropes, musical devices, and similar song recommendations.

## Tech Stack
- **Backend**: Python (FastAPI), Music21, Librosa
- **Frontend**: React.js (Vite)
- **Database**: PostgreSQL with [pgvector](https://github.com/pgvector/pgvector) for fast melody similarity search
- **LLM Integration**: LiteLLM proxy for melodic trope analysis

---

## Getting Started

You can run this project locally on your machine or using Docker.

### Option 1: Local Setup (No Docker)

#### Prerequisites
*   **Python 3.9+**
*   **Yarn** (or npm)
*   **PostgreSQL 15+ with pgvector extension**
*   **LiteLLM proxy** (for LLM analysis feature)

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

# Load sample songs into the database (sample MIDI files included in repo)
python -m scripts.ingest_data

# (Optional) Backfill embeddings for existing melodies
python -m scripts.backfill_embeddings

# Configure LLM access (optional, for melody analysis)
# Create a .env file with:
#   LITELLM_BASE_URL=https://your-litellm-proxy-url
#   LITELLM_API_KEY=your-api-key
#   HARNESS_MODEL=model-name (e.g., external/haiku-5-5, defaults to gpt-4o-mini)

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

> **Note**: Use `docker compose` (with space), not `docker-compose` (with hyphen). The newer Docker Compose V2 plugin works correctly, while the standalone V1 has compatibility issues.

1.  **Build and Start Services**:
    ```bash
    docker compose up --build
    ```

2.  **Initialise the database** (first time only):
    ```bash
    # Inside the backend container
    docker exec -it melodia_backend python -m scripts.migrate_pgvector
    
    # Load sample songs into the database (sample MIDI files included in repo)
    docker exec -it melodia_backend python -m scripts.ingest_data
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

## LLM Melodic Analysis

Melodia integrates with LiteLLM to provide AI-powered melodic analysis. When enabled, the `/api/search/analyze` endpoint combines database search results with LLM insights about:

### What the LLM analyzes:
1. **Melodic Trope/Pattern**: Identifies recognizable patterns like descending scales, ascending arpeggios, stepwise motion, leaps, sequences, and ostinatos.

2. **Musical Devices**: Detects specific devices including:
   - Repetition and variation
   - Sequences (repeating at different pitch levels)
   - Inversion and retrograde
   - Diminution/augmentation
   - Call and response patterns
   - Cadence patterns

3. **Characteristics**: Analyzes range (narrow/wide), contour (ascending, descending, arch-shaped), rhythmic character, and key/mode implications.

4. **Similar Songs**: Recommends 2-3 well-known songs sharing similar melodic characteristics with explanations.

### Enabling LLM Analysis:
Create a `.env` file in the `backend/` directory with:
```bash
LITELLM_BASE_URL=https://your-litellm-proxy-url
LITELLM_API_KEY=your-api-key
HARNESS_MODEL=model-name  # e.g., external/haiku-5-5 (defaults to gpt-4o-mini)
```

Then use the `/api/search/analyze` endpoint with your melody notes.

---

## API Endpoints

### Search & Analysis
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/` | GET | API connectivity check |
| `/api/stats` | GET | Database statistics (song/melody count) |
| `/api/search/text?q=...` | GET | Search by title or artist name |
| `/api/search?notes=...` | GET | Search melodies by note sequence |
| `/api/search/analyze?notes=...` | GET | **LLM-powered melody analysis** |
| `/api/upload` | POST | Upload MIDI files for storage |

### Analyze Endpoint Parameters
- `notes`: Comma-separated notes in format `pitch,time,pitch,time...` (required)
- `threshold`: Minimum similarity score (0.0-1.0, default 0.7)
- `top_k`: Number of similar songs to find (default 5)
- `llm_model`: LLM model name (optional, uses HARNESS_MODEL env var if not specified)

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
│   │       ├── melody_search.py  # Embedding, DTW, two-stage search
│   │       └── llm_analysis.py   # LLM-powered melodic trope analysis
│   ├── sample_midi/      # Sample MIDI files (included in repo)
│   │   ├── arpeggio_c_major.mid
│   │   ├── happy_birthday.mid
│   │   ├── mary_had_a_little_lamb.mid
│   │   ├── ode_to_joy.mid
│   │   ├── scale_c_major.mid
│   │   └── twinkle_twinkle.mid
│   ├── scripts/              # Utility scripts
│   │   ├── ingest_data.py    # Load & import sample MIDI files
│   │   ├── migrate_pgvector.py   # Create pgvector extension + HNSW index
│   │   └── backfill_embeddings.py  # Generate embeddings for existing melodies
│   ├── tests/
│   │   ├── test_upload.py    # Upload endpoint error-path tests
│   │   ├── test_rerank.py    # DTW reranking tests
│   │   ├── test_urls.py      # URL handling tests
│   │   └── test_search.py    # Embedding & search logic tests
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/         # React.js frontend
│   ├── src/
│   └── package.json
├── docker-compose.yml
└── README.md
```
