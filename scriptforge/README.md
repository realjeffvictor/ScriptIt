# ScriptForge

A minimal AI-powered scriptwriting and film production platform starter.

## Stack
- Backend: FastAPI + SQLAlchemy + SQLite
- Frontend: Next.js + TypeScript

## Getting started

### Backend

```bash
cd scriptforge/backend
python3 -m pip install --break-system-packages -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Frontend

```bash
cd scriptforge/frontend
npm install
npm run dev -- --hostname 0.0.0.0 --port 3000
```

## API

- Health check: `GET /api/v1/health`
- Projects: `GET /api/v1/projects`, `POST /api/v1/projects`, `GET /api/v1/projects/{id}`
