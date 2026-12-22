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

See [docs/architecture.md](./docs/architecture.md) and [docs/handover.md](./docs/handover.md) for architecture invariants, feature flags, demo script, and handover notes.
