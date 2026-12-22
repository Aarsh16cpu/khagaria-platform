# Architecture Notes

## Modular Monolith Structure

The backend (`backend/app/`) is a single FastAPI application split into strictly isolated domain modules. Each module exposes `register(app, bus)` from `__init__.py` and contains `models.py`, `schemas.py`, `service.py`, and `router.py`.

| Module | Tables Owned | Key Responsibility |
|---|---|---|
| `core` | `audit_events` | Settings/feature-flag loader, SQLAlchemy 2.0 DB session, demo clock, event bus, swappable auth dependency, append-only audit trail |
| `org_hierarchy` | `departments`, `offices`, `officers` | Hierarchy traversal, block jurisdiction checks, demo login, role-based officer visibility |
| `work_graph` | `works`, `tasks`, `task_dependencies` | Permanent `KHG-YYYY-NNNN` codes, DAG cycle validation (`422`), critical path & cascading projected finish dates, approval gate |
| `routing_engine` | `task_templates`, `template_tasks` | Template expansion, backward deadline scheduling with shortfall warnings, explainable officer ranking (no numeric score exposed) |
| `tracking_sla` | `evidence`, `flags`, `file_references` | Status updates, blocker requirements, local-disk evidence upload/download, SLA flag checks, 4-level escalation, demo clock API |
| `review_hub` | `review_actions` | Ranked open flags, tracked decisions, optional plan-revision re-approval loop, evidence-gated closing |
| `public_portal` | `public_work_snapshots`, `citizen_reports` | Explicit publication gate, isolated public read wall, citizen feedback storage, internal verification triage |
| `assets` *(optional)* | — | Flagged off via `config/features.yaml` |
| `integrations` *(optional)* | — | Flagged off via `config/features.yaml` |

## Cross-Module & Security Invariants

1. **No direct cross-module table queries:** Services call exported functions on other modules' `service.py` or react via `core.event_bus` (`work.approved`, `work.completed`, `task.status_changed`).
2. **Public data wall:** `GET /api/v1/public/works` and `GET /api/v1/public/works/{code}` read exclusively from `public_work_snapshots`. `public.show_officer_names` defaults to `false`. Complainant `contact` is internal-only and never serialized publicly.
3. **Append-only audit trail:** `audit_events` has SQLAlchemy `before_update` and `before_delete` listeners raising `ImmutableAuditError`, and `/api/v1/audit` exposes only `GET` restricted to `authority`, `dept_head`, and `coordinator`.
4. **Demo clock isolation:** All business date logic reads `core.clock.today()`/`now()`. Authentication token expiry uses real UTC wall time (`_wall_now()` in `core/auth.py`) so advancing the demo clock never invalidates sessions.
5. **Swappable authentication:** Replace only `backend/app/core/auth.py` (and remove `POST /api/v1/auth/demo-login`) when moving to real JWT / NIC SSO.
6. **Database portability:** All migrations use SQLAlchemy 2.0 portable types and explicit `MetaData(naming_convention=...)`. Dev uses SQLite; Docker Compose uses PostgreSQL 16 (`postgresql+psycopg://`).
