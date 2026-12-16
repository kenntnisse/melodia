# Melodia 🎵

A search engine for melodies. Find songs based on sheet music images or direct note input.

## Features
- **Melody Search**: Find songs by humming, drawing notes, or uploading sheet music.
- **Music Transcription**: Convert sheet music images to digital notation.
- **Comparison Tools**: Compare melody intervals and rhythm.

## Tech Stack
- **Backend**: Python (FastAPI), Music21, Librosa
- **Frontend**: React.js (Vite)
- **Database**: PostgreSQL

---

## Getting Started

You can run this project locally on your machine or using Docker.

### Option 1: Local Setup (No Docker)

#### Prerequisites
*   **Python 3.9+**
*   **Yarn** (or npm)
*   **PostgreSQL**

#### 1. Database Setup
First, ensure PostgreSQL is running and create the database:

```bash
# Log in to psql (default user is usually 'postgres')
psql -U postgres

# Run these SQL commands inside the prompt:
CREATE DATABASE melodia_db;
CREATE USER melodia_user WITH PASSWORD 'melodia_password';
GRANT ALL PRIVILEGES ON DATABASE melodia_db TO melodia_user;
\q
```

#### 2. Backend Setup
```bash
cd backend

# Create virtual environment
python -m venv .venv

# Activate it
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Start the server on port 8001
DATABASE_URL=postgresql+psycopg2://melodia_user:melodia_password@localhost:5432/melodia_db uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
```

#### 3. Frontend Setup
Open a **new terminal** window:
```bash
cd frontend
yarn install
yarn dev
```

---

### Option 2: Docker Setup (Recommended)

If you have Docker installed, this is the easiest way to run the app.

1.  **Build and Start Services**:
    ```bash
    docker-compose up --build
    ```
    This will automatically set up the PostgreSQL database and run the backend API on port 8001.

2.  **Run Frontend**:
    Open a **new terminal** window:
    ```bash
    cd frontend
    yarn install
    yarn dev
    ```

---

## Project Structure
```text
melodia/
├── backend/          # Python FastAPI backend
│   ├── app/
│   │   ├── main.py   # Entry point
│   │   ├── models.py # Database schemas
│   │   └── database.py
│   ├── scripts/      # Utility scripts (e.g., data ingestion)
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/         # React.js frontend
│   ├── src/
│   └── package.json
├── docker-compose.yml
└── README.md
```
