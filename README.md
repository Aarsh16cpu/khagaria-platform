# Khagaria District Work Orchestration Platform

A modular monolith prototype for orchestrating cross-department district works: one permanent work ID, explainable task routing with human approval, SLA tracking and escalation, review-meeting decisions, and an isolated public citizen portal.

See [SPEC.md](./SPEC.md) for full architecture constraints and phase gates.

## Prerequisites

- Python 3.12+ (compatible with 3.13)
- Node.js LTS (20+) and `npm`

## Setup & Run (Development)

### 1. Environment

```powershell
Copy-Item .env.example backend\.env
```

### 2. Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

- Health check: `http://localhost:8000/health`
- Feature flags: `http://localhost:8000/api/v1/features`
- OpenAPI schema: `http://localhost:8000/openapi.json`

Run tests:

```powershell
cd backend
pytest
```

### 3. Frontend

```powershell
cd frontend
npm install
npm run dev
```

Generate TypeScript API types from the running backend:

```powershell
cd frontend
npm run gen:api
```

Production build check:

```powershell
cd frontend
npm run build
```

## Build Phases

- **Phase 0 (current):** Scaffold, git, backend `/health`, Alembic initialized, feature flags loader, frontend routes.
- **Phase 1:** Organization hierarchy, demo auth, append-only audit, UI role switcher.
- **Phase 2:** Work graph, DAG cycle check, critical path, lodge work & detail views.
- **Phase 3:** Routing engine, templates, candidate ranking & plain-language explanations.
- **Phase 4:** Tracking, evidence uploads, SLA flags, escalation, demo clock, field view.
- **Phase 5:** Review hub, ranked flags, decisions, re-approval loop.
- **Phase 6:** Public portal, isolated snapshots, citizen feedback, mandatory leak test.
- **Phase 7 (stretch):** IndexedDB offline queue & UI polish.
- **Phase 8 (stretch):** Dockerfiles & `docker-compose.yml` with PostgreSQL.

## Docker Quickstart (PostgreSQL 16)

```bash
docker compose up --build
```
- Frontend: `http://localhost:8080`
- Backend API: `http://localhost:8000`

See [docs/architecture.md](./docs/architecture.md), [docs/handover.md](./docs/handover.md), and [docs/DEMO_WALKTHROUGH.md](./docs/DEMO_WALKTHROUGH.md) for architecture invariants, feature flags, demo script, and handover notes.

## Demo day

> **Note:** Login in this prototype is a **role switcher** (`Act as:` in the top bar) using signed demo tokens for fictional seeded officers. It is designed to be replaced by real SSO/JWT inside `backend/app/core/auth.py`.

1. **Reset demo database, uploads, and clock:**
   ```powershell
   .\reset_demo.ps1
   ```
   *(Refuses to run directly without `--yes` and refuses any non-SQLite `DATABASE_URL` whose database name does not contain `demo` or `dev`.)*

2. **Start fresh and launch both servers (two windows):**
   ```powershell
   .\start_demo.ps1
   ```
   Opens backend on `http://127.0.0.1:8000` and frontend on `http://127.0.0.1:5173`, printing links for Officer Dashboard, Field Tasks, Review Hub, and Public Portal.

3. **Run the scripted end-to-end smoke test:**
   ```powershell
   .\backend\.venv\Scripts\python.exe scripts\smoke_demo.py
   ```
   Resets the DB, runs the full Beldaur scenario through the real API, checks rank `#1` on Review Hub and zero public data leaks, and resets the clock override.

4. **Demo date control:**
   Switch **Act as:** to **Sunita Rao** (`Coordinator`) and click the date badge in the top bar to pick a date, jump **+7 days**, or **Reset to today**. While overridden, the badge highlights clearly in amber as `DEMO DATE: YYYY-MM-DD (override)`.

5. **Presenter walkthrough:** Follow [docs/DEMO_WALKTHROUGH.md](./docs/DEMO_WALKTHROUGH.md) (keep it on a second device, not on the shared screen; zoom browser to 125%).
