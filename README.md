# FinCore Banking Assistant (Prototype)

Multi-agent Intelligent Banking Assistant prototype for the FinCore case study.

## What’s included

- **Backend** (`backend/`): FastAPI API for chat + SSE streaming, audit logs, and Neo4j Aura knowledge graph queries.
- **Frontend** (`frontend/`): Next.js UI for chat, event timeline, audit viewer, and basic KG explorer.

## Backend: run

Create a `.env` file under `backend/.env` (same folder as `backend/requirements.txt`) with at least:

- `GOOGLE_API_KEY=...` (optional for now; live Gemini use is staged)
- `NEO4J_URI=neo4j+s://...` (optional if you don’t use KG endpoints)
- `NEO4J_USER=...`
- `NEO4J_PASSWORD=...`
- `NEO4J_DATABASE=...`

Then:

```bash
cd backend
python -m venv .venv  # optional if you want a backend-local env
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

API endpoints:

- `GET /health`
- `POST /chat`
- `POST /chat/stream` (SSE)
- `GET /audit/{audit_id}`
- `GET /kg/*`

## Frontend: run

```bash
cd frontend
npm install
# Optional: set API base URL
cp .env.local.example .env.local
npm run dev
```

Open:

- http://localhost:3000 (Chat)
- http://localhost:3000/kg (KG Explorer)

## Tests

Backend unit tests:

```bash
cd backend
python -m pytest -q
```

Frontend build sanity check:

```bash
cd frontend
npm run build
```

## Notes

- Streaming is currently replay-based (events emitted after `ChatService.run()` finishes). When LangGraph streaming is enabled end-to-end, SSE will become truly incremental.
- The repo-level `.venv/` is used for development in this workspace; VS Code is pinned to it in `.vscode/settings.json`.
