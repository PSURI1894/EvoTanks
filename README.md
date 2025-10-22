EvoTanks — Deployable AI Game (Frontend + Backend)
================================================

What this archive contains (minimal, runnable):
- frontend/index.html        -- Phaser web client (single-file)
- backend/                   -- FastAPI backend that runs GA training (in-memory starter)
  - Dockerfile
  - requirements.txt
  - app/main.py
- docker-compose.yml         -- Launches backend (binds port 8000)
- .env.example               -- environment variables example

Goals:
- Server-side GA training with WebSocket progress updates.
- Frontend can be hosted separately (or opened locally) and connects to backend.
- Simple, reproducible, easy to run locally via Docker Compose.

Quick run (recommended):
1. Install Docker & Docker Compose (or use Docker Desktop).
2. Extract this ZIP.
3. From the extracted folder run:
     docker-compose up --build
   This builds the backend image and starts the service on port 8000.

4. Open the frontend:
   - For a quick test open `frontend/index.html` in a browser (file://) and point UI to backend at http://localhost:8000.
   - Or host frontend on GitHub Pages if you prefer.

Useful endpoints:
- Swagger (interactive API) : http://localhost:8000/docs
- Start a training job: POST /api/train  (see Swagger for schema)
- WebSocket job updates: ws://localhost:8000/ws/jobs/{job_id}
- List saved genomes: GET /api/genomes
- Download genome: GET /api/genome/{genome_id}

Notes:
- This starter backend stores jobs and genomes in memory (JOBS/GENOMES). It is meant for demo and local use.
- For production: replace in-memory with Postgres, use Celery for workers, persist genomes, and secure endpoints.
- The frontend is minimal and demonstrates starting a job and receiving WebSocket updates. It can be improved/extended.

Contact:
- If you want the fully production-ready stack (Postgres, Celery, Redis, persisted models, self-play), reply and I will generate it.
