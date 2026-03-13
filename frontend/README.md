# FinCore Frontend (MVP)

This is a minimal Next.js frontend for the FinCore Banking Assistant prototype.

Quick start (from repo root):

```bash
cd frontend
npm install
npm run dev
```

The dev server runs on http://localhost:3000 by default. The frontend expects the backend API at http://localhost:8000 (update URLs in the code if your backend runs elsewhere).

Pages:

- `/` — Chat UI with streaming event timeline
- `/audit/[audit_id]` — Audit record viewer
