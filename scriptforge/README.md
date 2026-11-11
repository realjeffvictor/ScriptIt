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
- Production checklist: `GET/POST /api/v1/projects/{id}/production-checklist` and `PATCH/DELETE /api/v1/projects/{id}/production-checklist/{item_id}`
- Scenes: `GET/POST /api/v1/projects/{id}/scenes`, `PATCH/DELETE /api/v1/projects/{id}/scenes/{scene_id}`, and `PATCH /api/v1/projects/{id}/scenes/order`
- AI story-bible options: `POST /api/v1/ai/story-field-options` and `POST /api/v1/ai/character-options`

The frontend defaults to `http://127.0.0.1:8000` for the API. Set `NEXT_PUBLIC_API_URL` if the backend is hosted elsewhere. The SQLite database is created in the backend working directory; existing SQLite project tables receive missing story columns at startup without dropping existing data.

Story-bible suggestions use an OpenAI-compatible chat-completions API. When a writer requests options, their current story details and character profiles are sent to the configured provider. Configure these variables in `backend/.env`; keep the API key on the backend and never put it in a `NEXT_PUBLIC_` variable:

```env
AI_API_KEY=your-provider-key
AI_BASE_URL=https://api.openai.com/v1
AI_MODEL=gpt-4o-mini
```

Set `AI_BASE_URL` and `AI_MODEL` for a different OpenAI-compatible provider. The project form and story workspace offer three contextual options for logline, premise, theme, synopsis, and character profiles. A writer must choose an option; it only updates the editable draft and is not saved until the writer submits the form.

The project form, project list/dashboard, story foundation, character workspace, screenplay draft, and production planning sections use the API and persist edits. The screenplay workspace stores scene outlines and script notes and supports an ordered scene-by-beat outline with locations, time of day, characters, and action. The production planning page stores production overview, shot list, storyboard notes, and a project-scoped checklist of production tasks.
