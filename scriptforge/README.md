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
- Projects: `GET /api/v1/projects`, `POST /api/v1/projects`, `GET/PATCH/DELETE /api/v1/projects/{id}`
- Story fields are saved on the project with `PATCH /api/v1/projects/{id}`.
- Characters: `GET/POST /api/v1/projects/{id}/characters` and `PATCH/DELETE /api/v1/projects/{id}/characters/{character_id}`

The frontend defaults to `http://127.0.0.1:8000` for the API. Set `NEXT_PUBLIC_API_URL` if the backend is hosted elsewhere. The SQLite database is created in the backend working directory; existing SQLite project tables receive missing story columns at startup without dropping existing data.

The project form, project list/dashboard, story foundation, and character workspace use the API and persist edits. Screenplay drafting, production breakdowns, shot lists, and storyboards are not yet backed by persistent models.
