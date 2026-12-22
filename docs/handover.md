# Handover Guide

## Running Locally (Development — SQLite)

### Backend
```powershell
Copy-Item .env.example backend\.env
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head
python seeds\seed.py
uvicorn app.main:app --reload --port 8000
```

### Frontend
```powershell
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173`.

Regenerate TypeScript types whenever backend schemas change:
```powershell
cd frontend
npm run gen:api
```

## Running with Docker Compose (PostgreSQL 16)

```bash
export SECRET_KEY="$(openssl rand -hex 32)"
export POSTGRES_PASSWORD="strong-password-here"
docker compose up --build
```
- Frontend (Nginx): `http://localhost:8080`
- Backend API: `http://localhost:8000`
- Health check: `http://localhost:8000/health`

On startup, `backend/entrypoint.sh` automatically runs `alembic upgrade head` and idempotent `python seeds/seed.py` before launching `uvicorn`.

## Feature Flags (`config/features.yaml`)

- `features.assets` / `features.integrations`: toggle optional modules (routes and nav items are omitted when `false`).
- `routing.weights`: relative weights for `open_tasks`, `overdue_tasks`, `similar_completed`, and `on_time_rate`.
- `sla.file_pending_days`: days before an unresolved e-Office file reference raises a `file_pending` flag.
- `sla.escalation_days_per_level`: days per escalation tier (0 = Owner Office → 1 = Supervisor → 2 = Dept Head → 3 = District Authority).
- `public.show_officer_names`: defaults to `false` (public pages show office/designation names only).

## Verification Suite

```powershell
cd backend
pytest -v
```

Critical mandatory tests included:
- `tests/test_public_leak.py`: asserts zero internal notes, review memos, e-file numbers, officer metrics, complainant contacts, audit data, or officer names leak on any `/api/v1/public/*` route.
- `tests/test_audit_immutability.py`: asserts `audit_events` rows cannot be updated or deleted and no mutating HTTP methods exist.

## Demo Script (SPEC §12)

1. Reset local DB cleanly if desired (`del backend\khagaria.db`, `alembic upgrade head`, `python seeds\seed.py`).
2. Switch **Act as:** to **Raghavendra Prasad** (`Authority`), click **Lodge Work**, and submit *"Repair Government Middle School, Beldaur"*.
3. Inspect the 3-task DAG (*Administrative Sanction* → *Building Repair*, parallel *Water Supply*) and plain-language owner suggestions (no scores). Choose owners and click **Approve Plan**.
4. Switch to **Neha Kumari** (`Field Staff`), open **Field Tasks**, update *Administrative Sanction* to **In Progress**, optionally attach a photo or test the **Work offline** IndexedDB queue.
5. Switch to **Sunita Rao** (`Coordinator`), click the date badge in the top bar (**Demo Date Control**), and advance it past the *Administrative Sanction* deadline.
6. Switch back to **Raghavendra Prasad**, open **Review Hub**, record a decision with a new owner/deadline and approved delay reason (re-approving if *Move work back to proposed* stays checked).
7. On the work detail page, click **Publish to Public Portal** and open the public page (`/public/works/KHG-2026-0005`).

## Known Prototype Boundaries (Production Next Steps)

- Prototype login uses a role switcher (`core/auth.py` HMAC demo tokens); replace with real SSO / OIDC / JWT in production.
- Move evidence storage from local disk (`UPLOAD_DIR`) to object storage (S3/MinIO) with virus scanning.
- Replace synchronous in-process `EventBus` and on-demand SLA checks with a scheduled worker (e.g. cron/APScheduler/Celery) if deploying multi-replica.
- Internal citizen-report triage is available at `/officer/citizen-reports` (visible to `authority` and `coordinator`).
- Note: Docker Desktop was not installed on the build machine, so `docker compose up --build` should be smoke-tested once in a Docker-enabled environment.
