# Khagaria District Work Orchestration Platform: Build Spec

You are building a real, working, modular prototype of a district work-orchestration platform. This is not a mock-up: every screen must read and write through a real backend and database. Read this whole file, then run /plan and show me the plan before writing any code. Do not skip phases or change the stack without asking me.

## 1. What the product does (one paragraph)

An authority (the District Magistrate, DM) lodges a "work" once, for example "Repair Government Middle School, Beldaur". The system proposes a task graph across departments from a template, suggests an owner for each task using explainable signals, and waits for the authority to approve or edit it. Field officers update their tasks. Overdue or blocked tasks are flagged automatically with a plain-language reason and escalated up the office hierarchy. A review-meeting screen ranks flagged items, and a decision there creates a tracked action and can revise the workflow. Citizens see a separate public page for each work, showing only fields that an approver has released.

Core principle: one permanent ID per work. Two views of one record: officers see everything, the public sees only released fields.

## 2. Hard constraints

- **Modular monolith.** One backend app, one frontend app, one database, divided into independent domain modules. Modules never read each other's tables directly; they call each other's service functions or publish events on an in-process event bus.
- **Future-proof database.** Use SQLAlchemy 2.0 and Alembic from the first table. Default to SQLite for development. The database URL comes from an environment variable, and every migration and query must also work on PostgreSQL. Do not use SQLite-only features.
- **Feature flags.** `config/features.yaml` turns optional modules on or off at startup. Disabled modules do not register their routes or menu items.
- **Humans decide.** The routing engine only proposes. Nothing is assigned until a user with the authority role approves.
- **Public data wall.** Public endpoints must read only from a separate `public_work_snapshots` table. They must never join to internal tables.
- **Append-only audit.** Every state change writes a row to `audit_events`. No endpoint or service function may update or delete audit rows.
- **Version control from minute one.** `git init`, `main` always runs. Work on feature branches named `feat/<module>`. Use Conventional Commits (`feat:`, `fix:`, `test:`, `docs:`, `refactor:`). Commit after each passing step.
- **All sample data is fictional.** Use made-up names and records shaped like Khagaria's structure. No real personal data.

## 3. Stack (do not substitute)

- Backend: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, pytest, httpx for API tests, `uv` or `pip` with a pinned `requirements.txt`.
- Frontend: React 18 with TypeScript, Vite, Tailwind CSS, React Router, TanStack Query. Generate the API client types from the backend's OpenAPI schema (`openapi-typescript`).
- Maps (stretch only): Leaflet with OpenStreetMap.
- Packaging (final phase, only if time remains): Dockerfile for backend and frontend, `docker-compose.yml`.

## 4. Repository layout

```text
khagaria-platform/
  SPEC.md
  README.md
  .env.example
  config/features.yaml
  docs/                         # architecture notes, API notes, handover
  backend/
    app/
      main.py                   # app factory; registers enabled modules
      core/                     # config, db session, auth dependency, audit, event bus, clock
      modules/
        org_hierarchy/          # offices, departments, officers
        work_graph/             # works, tasks, dependencies, critical path
        routing_engine/         # templates, candidate ranking, explanations
        tracking_sla/           # status updates, evidence, flags, escalation
        review_hub/             # ranked review list, decisions, review actions
        public_portal/          # publication gate, snapshots, citizen feedback
        assets/                 # OPTIONAL, behind a feature flag
        integrations/           # OPTIONAL: e-Office reference linking, CSV import
    migrations/                 # Alembic
    seeds/                      # seed script and fixtures
    tests/
  frontend/
    src/
      apps/officer/             # dashboard, lodge work, work detail, review list
      apps/field/               # mobile-first "my tasks" view
      apps/public/              # citizen browse, work page, feedback
      components/               # shared UI
      lib/                      # api client, auth context, offline queue
```

Each module folder contains `models.py`, `schemas.py`, `service.py`, `router.py`, and `__init__.py` that exposes `register(app, bus)`.

## 5. Domain model (tables)

Create these with Alembic migrations.

- `offices`: id, name, level (`district` | `block` | `circle` | `field`), parent_id, department_id
- `departments`: id, name, code
- `officers`: id, name, designation, office_id, role (`authority` | `dept_head` | `field_staff` | `coordinator`), is_active, on_leave
- `works`: id, code (permanent, e.g. `KHG-2026-0001`), title, category, block, latitude, longitude, priority (1 to 3), target_date, state (`draft` | `proposed` | `approved` | `in_progress` | `completed` | `closed`), created_by, created_at
- `tasks`: id, work_id, department_id, owner_id (nullable until approved), title, planned_days, start_date, deadline, status (`not_started` | `in_progress` | `blocked` | `done`), blocker_reason, public_summary
- `task_dependencies`: task_id, depends_on_task_id
- `task_templates` and `template_tasks`: work category, task title, department, default_days, order, depends_on template task
- `evidence`: id, task_id, kind (`photo` | `document`), file_path, uploaded_by, captured_at, latitude, longitude
- `flags`: id, task_id, work_id, reason_code (`deadline_missed` | `blocker_raised` | `file_pending` | `finding_unresolved`), reason_text, responsible_office_id, raised_at, resolved_at, escalation_level
- `review_actions`: id, work_id, task_id, decision_text, assignee_id, new_deadline, evidence_required, status, created_at
- `file_references`: id, work_id, task_id, efile_number, pending_since, decision_required
- `audit_events`: id, actor_id, action, entity_type, entity_id, before_json, after_json, reason, created_at
- `public_work_snapshots`: work_id, title, block, latitude, longitude, stage, responsible_office_names (json), tasks_public (json: title, office, deadline, public_status), deadline, approved_delay_reason, published_by, published_at
- `citizen_reports`: id, work_id, message, contact (internal only), status (`unverified_citizen_report` | `verified_finding` | `dismissed`), created_at

## 6. Business rules to implement exactly

**Work graph**
- Dependencies must form a DAG. Reject a cycle with HTTP 422.
- Compute the critical path and the projected finish date. When an upstream task slips, the projected finish updates.
- A work moves `proposed` to `approved` only through the approve endpoint, by an `authority`.

**Routing engine**
- Step 1: choose a template by `category`; create proposed tasks with default durations and dependencies; set deadlines backward from the work's target date along the critical path. If the target date cannot be met, return a warning with the shortfall in days.
- Step 2: for each task, list eligible officers: same department, jurisdiction covers the work's block, active, not on leave. Rank them by these signals: open task count (priority-weighted), overdue count, completed tasks of the same category, on-time completion rate. Weights live in `config/features.yaml` (`routing.weights`).
- Step 3: return an `explanation` list of plain strings per suggestion, such as `"2 open tasks"`, `"3 similar works completed"`, `"90% on time"`. No hidden numeric score is shown to users.
- The proposal has status `proposed`. The authority may swap any owner, change any deadline, or add or remove a task before approving. Approval writes an audit event.

**Tracking and flags**
- A background check (also callable on demand) flags: tasks past deadline, tasks with a raised blocker, file references pending beyond a configurable number of days.
- Each flag stores a plain-language reason and the responsible office.
- Escalation: after a configurable number of days at each level, raise `escalation_level` (owner's supervisor, then department head, then authority).
- **Demo clock:** all date logic uses `core/clock.py`, which returns the real date unless an override is set. Add `POST /api/v1/admin/clock` to set or clear the override so a delay can be demonstrated on demand. Only `coordinator` may call it.

**Review hub**
- `GET /api/v1/review/list` returns open flags ranked by days overdue, then number of blocked downstream tasks, then work priority. Each item includes the reason text, responsible office, and suggested next step.
- Recording a decision creates a `review_action` and, if the decision changes the plan, moves the work back to `proposed` for re-approval.
- A review action closes only when evidence is attached.

**Public portal**
- Publishing is an explicit step by `authority`: `POST /api/v1/works/{id}/publish` copies only cleared fields into `public_work_snapshots`. Public task summaries use the separate `public_summary` text, never internal notes.
- Re-publish on approval, on completion, and when an authority releases a delay reason.
- The setting `public.show_officer_names` defaults to false: show office or designation only.
- Citizen reports are stored as `unverified_citizen_report`. Contact details are never returned by any public endpoint.

**Auth and roles (prototype level, designed to be replaced)**
- Implement a `get_current_user` dependency that reads a signed demo token issued by `POST /api/v1/auth/demo-login` for any seeded officer. The frontend shows a role-switcher that logs in as a chosen officer.
- Enforce permissions on the backend, never only in the UI: field staff see only their own tasks; dept_head sees their department and the offices beneath; authority sees everything; the public has no login.
- Keep this behind one dependency so real JWT or NIC SSO can replace it without touching modules.

## 7. API conventions

- All routes under `/api/v1`. Public routes under `/api/v1/public`. Return typed Pydantic schemas. Use consistent error bodies with a `code` and `detail`.
- Provide the OpenAPI schema at `/openapi.json`. Add `GET /health`.
- Required endpoints at minimum:
  - `POST /works`, `GET /works`, `GET /works/{id}`, `POST /works/{id}/propose`, `POST /works/{id}/approve`, `PATCH /tasks/{id}`, `POST /tasks/{id}/status`, `POST /tasks/{id}/evidence`
  - `GET /review/list`, `POST /review/decisions`
  - `POST /works/{id}/publish`, `GET /public/works`, `GET /public/works/{code}`, `POST /public/works/{code}/feedback`
  - `GET /officers/me/tasks`, `GET /audit?entity=`
  - `POST /admin/clock`

## 8. Seed data (fictional)

Write `backend/seeds/seed.py`, safe to re-run.

- Departments: Building Construction, Public Health Engineering, District Education Office, Block Development Office, Municipal or Panchayat Body.
- Offices: District, 3 blocks (use Beldaur, Alauli, Chautham as sample names), one circle office each where needed.
- Officers: at least 10 fictional officers, including one authority, department heads, and field staff with different workloads and completed-task history so the ranking differs.
- Templates for categories: `school_repair`, `drainage_clearance`, `flood_relief_request`. The school repair template is the demo: Administrative Sanction (District Education Office) must finish before Building Repair; Water Supply (Public Health Engineering) runs in parallel.
- Three works: a school repair in Beldaur, a drainage clearance in a market lane in Alauli, and a flood relief request in Chautham, in different states so every screen has data.
- Some completed historical tasks, so the on-time rate and similar-work signals are meaningful.

## 9. Frontend screens

Mobile-first where noted. Use Tailwind with a clean, plain government-appropriate look. No decorative clutter.

1. **Role switcher** (top bar, prototype only): choose a seeded officer to act as.
2. **Officer: dashboard.** Counts by state, flagged items, works table with filters by block, department, state.
3. **Officer: lodge a work.** Form, then show the proposed graph with owners and plain-language reasons. Controls to swap owner, edit deadline, add task. Button: Approve plan.
4. **Officer: work detail.** Task graph (nodes and arrows), status, evidence, file references, audit trail, publish button.
5. **Officer: review meeting list.** Ranked flags with reason, responsible office, suggested next step. Decision form that creates an action with assignee, deadline, evidence required.
6. **Field (mobile-first): my tasks.** Update status, raise a blocker, attach a photo. Includes an offline queue: when the browser is offline or the "work offline" toggle is on, queue updates in IndexedDB and sync them on reconnection, showing the queue count.
7. **Public: browse.** Filter by block, department, status. Cards for each published work.
8. **Public: work page.** Stage timeline, tasks with responsible office and deadline, approved delay reason, feedback form. No internal data.

## 10. Testing (must pass before each phase gate)

- Unit tests: DAG cycle rejection, critical path, deadline back-calculation, ranking order and explanation strings, flag creation, escalation levels.
- API tests: role permissions (field staff cannot read another officer's tasks; public cannot call internal routes).
- **Public leak test (mandatory):** after seeding, call every `/public` route and assert the JSON contains none of: internal notes, officer workload or on-time figures, complainant contacts, audit data, or officer names (when `show_officer_names` is false).
- **Audit immutability test:** assert no code path updates or deletes `audit_events`.
- Browser verification: run the full demo scenario in the built-in browser and confirm zero console errors.

## 11. Build phases and gates

After each phase: run all tests, run the app, make a commit, and report what works and what does not. Stop and wait for me to say "continue" before starting the next phase. Phases 0 to 6 are the minimum for the demo.

- **Phase 0, scaffold.** Repo, git, backend skeleton with `/health`, Alembic initialised, frontend skeleton with routes, `.env.example`, `features.yaml` loader, README with run instructions.
- **Phase 1, org and auth.** Models, migrations, seed script for offices, departments, officers; demo-login; role-based dependency; role switcher in the UI.
- **Phase 2, work graph.** Works, tasks, dependencies, DAG validation, critical path, audit logging, lodge-a-work form, work detail with task graph.
- **Phase 3, routing.** Templates, proposal generation, ranked candidates with explanations, edit and approve flow in the UI.
- **Phase 4, tracking and flags.** Status updates, blockers, evidence upload, flag creation, escalation, demo clock, field "my tasks" view.
- **Phase 5, review hub.** Ranked list, decisions, review actions, re-approval loop.
- **Phase 6, public portal.** Publication gate, snapshots, public browse and work pages, citizen feedback, leak test.
- **Phase 7, offline queue and polish** (stretch). IndexedDB queue and sync, loading and empty states, consistent error handling.
- **Phase 8, packaging** (stretch). Dockerfiles, `docker-compose.yml` using PostgreSQL, run migrations and seed on start, handover notes in `docs/`.

## 12. Demo scenario the finished app must support end to end

1. Log in as the authority. Lodge "Repair Government Middle School, Beldaur".
2. Review the proposed three-task graph with owners and reasons; approve.
3. Log in as a field officer; update a task and attach a photo.
4. Set the demo clock forward so the Administrative Sanction is past its deadline; open the review list and see it flagged with a reason and responsible office.
5. Record a decision: new owner and new deadline.
6. Publish; open the public page and see the stage, responsible office, new date and approved delay reason, with no internal data.

## 13. Rules of engagement

- Show the plan first and wait for approval. Work one phase at a time.
- If something in this spec is ambiguous or conflicts, ask me. Do not guess silently.
- Prefer small, readable functions and clear names. Add short docstrings to each module's `service.py`.
- Never hard-code secrets. Use `.env`.
- Do not add libraries beyond Section 3 without asking.
- Keep the app runnable at every commit.
