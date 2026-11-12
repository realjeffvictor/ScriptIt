# ScriptForge

ScriptForge is a private, human-led screenwriting and film-development workspace. Phase 1 covers accounts, project management, Story Development, and an optional project-aware AI consultant. Writers approve all story decisions; AI output remains a suggestion until explicitly accepted.

## Stack

- Backend: FastAPI, SQLAlchemy, SQLite
- Frontend: Next.js 14, React, TypeScript

## Run locally

1. Copy `backend/.env.example` to `backend/.env`. Use a unique `SECRET_KEY` (for example, generate one with `openssl rand -hex 32`).
2. Start the API:

   ```bash
   cd scriptforge/backend
   python3 -m pip install -r requirements.txt
   uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```

3. In a second terminal, start the web app:

   ```bash
   cd scriptforge/frontend
   npm install
   npm run dev -- --hostname 0.0.0.0 --port 3000
   ```

Open [http://localhost:3000](http://localhost:3000). The API health check is at `http://localhost:8000/api/v1/health`. Project data is stored in `backend/scriptforge.db`.

### Docker Compose

With Docker Engine and Compose installed:

```bash
cd scriptforge
sudo docker compose up --build
```

The web app is available on port `3000`, and the API on port `8000`. The backend reads `backend/.env` from the mounted backend directory. Keep secrets there; never use a `NEXT_PUBLIC_` variable for a secret.

## Accounts and password recovery

Register with a name, email, and a password of at least 10 characters. Sessions use an HTTP-only cookie. Every project and project-related API operation is scoped to the signed-in owner. Configure a persistent, unique `SECRET_KEY` before deployment.

Password reset email requires SMTP. Set `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`, and `FRONTEND_URL` in `backend/.env`. If mail is not configured, the reset form returns an explicit configuration error rather than claiming an email was sent.

For HTTPS deployments, set `COOKIE_SECURE=true` and set `FRONTEND_URL` to the actual frontend origin.

## AI assistant

AI is optional. Without a provider key, the assistant displays **AI not configured** and does not invent a response. To enable it, set these values in `backend/.env`, then restart the API:

```env
AI_PROVIDER=gemini
AI_API_KEY=your-provider-key
AI_MODEL=your-gemini-model
```

Set `AI_PROVIDER` to `gemini`, `anthropic`, `openrouter`, or `openai-compatible` for the matching provider. For a custom OpenAI-compatible service, also set `AI_BASE_URL` to its API base URL. The API key remains in the backend environment and is never sent to the frontend. The backend sends project details, current Story Development content, characters, the latest approved Story Bible, and writer corrections to the configured provider only when the writer submits a request. Responses stream into a visibly marked suggestion. Accept, edit, or dismiss is an explicit writer action.

## Phase 1 scope

- Account registration, login, logout, profile, and SMTP-backed password reset
- Dashboard, private project create/open/duplicate/archive/delete
- Project formats: Feature Film, Television Series, Short Film, and Documentary
- Story Development with autosaved, versioned sections and character profiles, documentary evidence status, and immutable approved Story Bible versions
- Project-aware AI modes, streamed responses, stored suggestion decisions, and writer corrections

Structure, Feedback, Packaging, Pre-production, Shooting Script, Shot List, Storyboard, and collaboration remain later phases.

## Phase 2: Screenplay

Feature Film, Short Film, and Television Series projects have one private, structured screenplay per project. Documentary projects can use the editor with a notice that a documentary narration/scene-script mode is planned. Screenplay elements and version snapshots are stored in the database, and every screenplay API read/write checks project ownership.

The editor supports screenplay element types and keyboard flow, scene/character navigation, autosave and local recovery, manual/automatic versions, find and replace, title pages, a paginated preview, and selected-text AI suggestions. The optional AI panel receives the approved Story Bible and surrounding script context; suggestions are never applied without the writer accepting them. AI remains disabled until configured.

Use **Print / Save PDF** to open the browser's print dialog and save the paginated Letter layout as a PDF. Fountain files can be imported with a preview and exported from the editor. FDX and DOCX exports, collaboration, and production tools are not part of this phase. Courier Prime is bundled under the SIL Open Font License in `frontend/public/fonts`.

## Phase 3: Structure

Structure is available after approving a Stage One Story Bible. Feature and short films can select a framework, edit and approve beat sheets, treatments, and scene outlines. Television projects have a separate season and selected-episode workspace; documentary projects use status-tagged research, interview, evidence, archive, location, narration, and sequence items. Approvals create immutable snapshots, and screenplay transfer appends headings and action placeholders only after outline approval and explicit confirmation when a script already contains text. All Structure data is stored in owner-checked database tables. Optional AI suggestions use the approved bible and remain unapplied until selected; manual templates and editing do not require AI configuration.

The current Stage Three implementation is a foundational workflow: episode screenplay documents, fine-grained documentary research schemas, rich-text treatment comparison/diffing, and exhaustive AI continuity/pacing analysis are not yet available.

## Phase 5: Rewrites

The Rewrites workspace requires a saved First Draft snapshot. Writers can run Structure, Character, Dialogue, and Polish analyses; reports and recommendation decisions are stored as versioned records. AI reports use approved story and structure documents, project notes, and screenplay chunks. Text suggestions can be edited and applied only after an exact source-text check and a screenplay snapshot; structural recommendations become explicit rewrite tasks. If AI is unavailable, the Polish pass still provides rule-based formatting checks. Full screenplay branch editing, report PDF export, and comparison of arbitrary screenplay versions remain future work.

## Validation

Backend unit tests:

```bash
cd scriptforge/backend
python3 -m unittest discover -s tests -v
```

Frontend production build:

```bash
cd scriptforge/frontend
npm run build
```
