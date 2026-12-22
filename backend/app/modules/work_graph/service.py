"""Service layer for works, task DAG validation, critical path, and metrics.

Other modules interact with works/tasks exclusively through these functions.
"""

from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.audit import record_audit_event
from app.core.auth import ROLE_AUTHORITY, ROLE_COORDINATOR, ROLE_DEPT_HEAD, CurrentUser
from app.core.errors import AppError
from app.core.event_bus import EventBus
from app.modules.org_hierarchy import service as org_service
from app.modules.work_graph.models import Task, TaskDependency, Work

WORK_STATES = ("draft", "proposed", "approved", "in_progress", "completed", "closed")
TASK_STATUSES = ("not_started", "in_progress", "blocked", "done")


@dataclass(frozen=True)
class CriticalPathResult:
    topo_order: list[int]
    earliest_start: dict[int, date]
    earliest_finish: dict[int, date]
    slack_days: dict[int, int]
    critical_task_ids: list[int]
    projected_finish_date: date | None


def validate_dag(task_ids: list[int], edges: list[tuple[int, int]]) -> list[int]:
    """Validate edges (task_id, depends_on_task_id) form a DAG; return topological order."""
    id_set = set(task_ids)
    in_degree: dict[int, int] = {tid: 0 for tid in task_ids}
    adj: dict[int, list[int]] = defaultdict(list)

    seen_edges: set[tuple[int, int]] = set()
    for task_id, depends_on_id in edges:
        if task_id not in id_set or depends_on_id not in id_set:
            raise AppError(422, "INVALID_DEPENDENCY", "Dependency references a task not in this work.")
        if task_id == depends_on_id:
            raise AppError(422, "DAG_CYCLE", "A task cannot depend on itself.")
        pair = (task_id, depends_on_id)
        if pair in seen_edges:
            continue
        seen_edges.add(pair)
        adj[depends_on_id].append(task_id)
        in_degree[task_id] += 1

    queue = deque(tid for tid in task_ids if in_degree[tid] == 0)
    order: list[int] = []
    while queue:
        current = queue.popleft()
        order.append(current)
        for nxt in adj[current]:
            in_degree[nxt] -= 1
            if in_degree[nxt] == 0:
                queue.append(nxt)

    if len(order) != len(task_ids):
        raise AppError(422, "DAG_CYCLE", "Task dependencies must form a DAG (cycle detected).")
    return order


def compute_critical_path(
    tasks: list[Task],
    edges: list[tuple[int, int]],
    base_date: date | None = None,
) -> CriticalPathResult:
    """Compute earliest start/finish, slack, critical path, and projected finish date.

    If an upstream task's planned_days grows or its explicit deadline slips past its
    earliest finish, downstream earliest dates and projected_finish_date update.
    """
    if not tasks:
        return CriticalPathResult([], {}, {}, {}, [], None)

    task_map = {t.id: t for t in tasks}
    topo = validate_dag([t.id for t in tasks], edges)

    preds: dict[int, list[int]] = defaultdict(list)
    succs: dict[int, list[int]] = defaultdict(list)
    for task_id, depends_on_id in edges:
        preds[task_id].append(depends_on_id)
        succs[depends_on_id].append(task_id)

    explicit_starts = [t.start_date for t in tasks if t.start_date is not None]
    anchor = base_date or (min(explicit_starts) if explicit_starts else clock.today())

    es: dict[int, date] = {}
    ef: dict[int, date] = {}
    eff_duration: dict[int, int] = {}

    for tid in topo:
        task = task_map[tid]
        start = anchor
        if task.start_date is not None and task.start_date > start:
            start = task.start_date
        if preds[tid]:
            after_preds = max(ef[pid] + timedelta(days=1) for pid in preds[tid])
            if after_preds > start:
                start = after_preds

        min_finish = start + timedelta(days=max(task.planned_days, 1) - 1)
        finish = min_finish
        if task.deadline is not None and task.deadline > finish:
            finish = task.deadline
        es[tid] = start
        ef[tid] = finish
        eff_duration[tid] = (finish - start).days + 1

    projected_finish = max(ef.values())

    # Backward pass from projected_finish to compute total float (slack).
    lf: dict[int, date] = {}
    ls: dict[int, date] = {}
    for tid in reversed(topo):
        if succs[tid]:
            latest_finish = min(ls[sid] - timedelta(days=1) for sid in succs[tid])
        else:
            latest_finish = projected_finish
        lf[tid] = latest_finish
        ls[tid] = latest_finish - timedelta(days=eff_duration[tid] - 1)

    slack: dict[int, int] = {tid: max(0, (ls[tid] - es[tid]).days) for tid in topo}
    critical = [tid for tid in topo if slack[tid] == 0]
    return CriticalPathResult(
        topo_order=topo,
        earliest_start=es,
        earliest_finish=ef,
        slack_days=slack,
        critical_task_ids=critical,
        projected_finish_date=projected_finish,
    )


def generate_work_code(db: Session, year: int | None = None) -> str:
    """Generate the next permanent work code KHG-YYYY-NNNN (SQLite/PostgreSQL safe)."""
    yr = year or clock.today().year
    prefix = f"KHG-{yr}-"
    existing_codes = db.scalars(select(Work.code).where(Work.code.like(f"{prefix}%"))).all()
    max_num = 0
    for code in existing_codes:
        suffix = code[len(prefix):]
        if suffix.isdigit():
            max_num = max(max_num, int(suffix))
    return f"{prefix}{max_num + 1:04d}"


def get_work(db: Session, work_id: int) -> Work | None:
    """Return a Work by primary key."""
    return db.get(Work, work_id)


def get_work_by_code(db: Session, code: str) -> Work | None:
    """Return a Work by its permanent code."""
    return db.scalar(select(Work).where(Work.code == code))


def get_task(db: Session, task_id: int) -> Task | None:
    """Return a Task by primary key."""
    return db.get(Task, task_id)


def list_work_tasks(db: Session, work_id: int) -> list[Task]:
    """Return all tasks for a work ordered by sort_order and id."""
    return list(
        db.scalars(
            select(Task).where(Task.work_id == work_id).order_by(Task.sort_order, Task.id)
        ).all()
    )


def list_task_dependencies(db: Session, work_id: int) -> list[tuple[int, int]]:
    """Return (task_id, depends_on_task_id) pairs for all tasks in a work."""
    task_ids = [t.id for t in list_work_tasks(db, work_id)]
    if not task_ids:
        return []
    rows = db.scalars(select(TaskDependency).where(TaskDependency.task_id.in_(task_ids))).all()
    return [(r.task_id, r.depends_on_task_id) for r in rows]


def get_downstream_blocked_count(db: Session, task_id: int) -> int:
    """Count distinct downstream tasks reachable from task_id in its work DAG."""
    task = db.get(Task, task_id)
    if task is None:
        return 0
    edges = list_task_dependencies(db, task.work_id)
    succs: dict[int, list[int]] = defaultdict(list)
    for t_id, dep_id in edges:
        succs[dep_id].append(t_id)

    visited: set[int] = set()
    queue = deque(succs.get(task_id, ()))
    while queue:
        current = queue.popleft()
        if current in visited:
            continue
        visited.add(current)
        for nxt in succs.get(current, ()):
            if nxt not in visited:
                queue.append(nxt)
    return len(visited)


def get_task_critical_path_info(db: Session, task_id: int) -> dict[str, Any] | None:
    """Return {'is_critical': bool, 'slack_days': int} for a task via its work DAG."""
    task = db.get(Task, task_id)
    if task is None:
        return None
    tasks = list_work_tasks(db, task.work_id)
    edges = list_task_dependencies(db, task.work_id)
    cp = compute_critical_path(tasks, edges)
    return {
        "is_critical": task.id in cp.critical_task_ids,
        "slack_days": cp.slack_days.get(task.id, 0),
    }


def _visible_work_ids(db: Session, user: CurrentUser) -> set[int] | None:
    """Return None if user sees all works, otherwise the set of permitted work IDs."""
    if user.role in (ROLE_AUTHORITY, ROLE_COORDINATOR):
        return None
    if user.role == ROLE_DEPT_HEAD:
        if user.department_id is None:
            return set()
        task_work_ids = set(
            db.scalars(select(Task.work_id).where(Task.department_id == user.department_id)).all()
        )
        created_work_ids = set(
            db.scalars(select(Work.id).where(Work.created_by == user.id)).all()
        )
        return task_work_ids | created_work_ids
    # field_staff: strictly works containing their own assigned tasks.
    return set(db.scalars(select(Task.work_id).where(Task.owner_id == user.id)).all())


def ensure_work_visible(db: Session, work_id: int, user: CurrentUser) -> Work:
    """Fetch a work and enforce backend read scope."""
    work = db.get(Work, work_id)
    if work is None:
        raise AppError(404, "WORK_NOT_FOUND", f"Work {work_id} not found.")
    allowed = _visible_work_ids(db, user)
    if allowed is not None and work.id not in allowed:
        raise AppError(403, "FORBIDDEN", "You do not have permission to view this work.")
    return work


def create_work(
    db: Session,
    *,
    title: str,
    category: str,
    block: str,
    priority: int,
    target_date: date,
    latitude: float | None,
    longitude: float | None,
    actor: CurrentUser,
) -> Work:
    """Lodge a new draft work with a permanent code and audit record."""
    work = Work(
        code=generate_work_code(db),
        title=title.strip(),
        category=category.strip(),
        block=block.strip(),
        priority=priority,
        target_date=target_date,
        latitude=latitude,
        longitude=longitude,
        state="draft",
        created_by=actor.id,
        created_at=clock.now(),
    )
    db.add(work)
    db.flush()
    record_audit_event(
        db,
        actor_id=actor.id,
        action="work.created",
        entity_type="work",
        entity_id=work.code,
        after={
            "id": work.id,
            "code": work.code,
            "title": work.title,
            "category": work.category,
            "block": work.block,
            "priority": work.priority,
            "target_date": work.target_date.isoformat(),
            "state": work.state,
        },
    )
    db.commit()
    db.refresh(work)
    return work


def _replace_task_dependencies(
    db: Session,
    work_id: int,
    task_id: int,
    new_depends_on: list[int],
) -> None:
    tasks = list_work_tasks(db, work_id)
    task_ids = [t.id for t in tasks]
    existing_edges = list_task_dependencies(db, work_id)
    other_edges = [(t_id, dep_id) for t_id, dep_id in existing_edges if t_id != task_id]
    candidate_edges = other_edges + [(task_id, dep_id) for dep_id in dict.fromkeys(new_depends_on)]
    validate_dag(task_ids, candidate_edges)

    db.execute(delete(TaskDependency).where(TaskDependency.task_id == task_id))
    for dep_id in dict.fromkeys(new_depends_on):
        db.add(TaskDependency(task_id=task_id, depends_on_task_id=dep_id))
    db.flush()


def add_task(
    db: Session,
    *,
    work_id: int,
    title: str,
    department_id: int,
    owner_id: int | None,
    planned_days: int,
    start_date: date | None,
    deadline: date | None,
    public_summary: str | None,
    depends_on_task_ids: list[int],
    actor: CurrentUser,
) -> Task:
    """Add a task to a draft or proposed work, validating DAG acyclicity."""
    work = db.get(Work, work_id)
    if work is None:
        raise AppError(404, "WORK_NOT_FOUND", f"Work {work_id} not found.")
    if work.state not in ("draft", "proposed"):
        raise AppError(
            422,
            "WORK_LOCKED",
            f"Tasks can only be added while work is draft or proposed (current: {work.state}).",
        )
    if org_service.get_department(db, department_id) is None:
        raise AppError(422, "DEPARTMENT_NOT_FOUND", f"Department {department_id} not found.")
    if owner_id is not None and org_service.get_officer(db, owner_id) is None:
        raise AppError(422, "OFFICER_NOT_FOUND", f"Officer {owner_id} not found.")

    existing_tasks = list_work_tasks(db, work_id)
    next_order = max((t.sort_order for t in existing_tasks), default=-1) + 1
    task = Task(
        work_id=work_id,
        department_id=department_id,
        owner_id=owner_id,
        title=title.strip(),
        planned_days=planned_days,
        start_date=start_date,
        deadline=deadline,
        status="not_started",
        public_summary=public_summary.strip() if public_summary else title.strip(),
        sort_order=next_order,
    )
    db.add(task)
    db.flush()
    if depends_on_task_ids:
        _replace_task_dependencies(db, work_id, task.id, depends_on_task_ids)

    record_audit_event(
        db,
        actor_id=actor.id,
        action="task.created",
        entity_type="task",
        entity_id=task.id,
        after={
            "work_id": work_id,
            "title": task.title,
            "department_id": department_id,
            "owner_id": owner_id,
            "planned_days": planned_days,
            "deadline": deadline.isoformat() if deadline else None,
            "depends_on_task_ids": depends_on_task_ids,
        },
    )
    db.commit()
    db.refresh(task)
    return task


def patch_task(
    db: Session,
    *,
    task_id: int,
    updates: dict[str, Any],
    actor: CurrentUser,
) -> Task:
    """Edit a task (owner, deadline, duration, dependencies, etc.) and audit changes."""
    task = db.get(Task, task_id)
    if task is None:
        raise AppError(404, "TASK_NOT_FOUND", f"Task {task_id} not found.")

    before = {
        "title": task.title,
        "department_id": task.department_id,
        "owner_id": task.owner_id,
        "planned_days": task.planned_days,
        "start_date": task.start_date.isoformat() if task.start_date else None,
        "deadline": task.deadline.isoformat() if task.deadline else None,
        "public_summary": task.public_summary,
    }

    if "department_id" in updates and updates["department_id"] is not None:
        if org_service.get_department(db, updates["department_id"]) is None:
            raise AppError(422, "DEPARTMENT_NOT_FOUND", "Department does not exist.")
        task.department_id = updates["department_id"]

    if "owner_id" in updates:
        new_owner = updates["owner_id"]
        if new_owner is not None and org_service.get_officer(db, new_owner) is None:
            raise AppError(422, "OFFICER_NOT_FOUND", "Officer does not exist.")
        task.owner_id = new_owner

    for field in ("title", "planned_days", "start_date", "deadline", "public_summary"):
        if field in updates and (field == "public_summary" or field in ("start_date", "deadline") or updates[field] is not None):
            setattr(task, field, updates[field])

    if "depends_on_task_ids" in updates and updates["depends_on_task_ids"] is not None:
        _replace_task_dependencies(db, task.work_id, task.id, updates["depends_on_task_ids"])

    db.flush()
    after = {
        "title": task.title,
        "department_id": task.department_id,
        "owner_id": task.owner_id,
        "planned_days": task.planned_days,
        "start_date": task.start_date.isoformat() if task.start_date else None,
        "deadline": task.deadline.isoformat() if task.deadline else None,
        "public_summary": task.public_summary,
    }
    record_audit_event(
        db,
        actor_id=actor.id,
        action="task.updated",
        entity_type="task",
        entity_id=task.id,
        before=before,
        after=after,
    )
    db.commit()
    db.refresh(task)
    return task


def delete_task(db: Session, *, task_id: int, actor: CurrentUser) -> None:
    """Remove a task from a draft or proposed work and audit the removal."""
    task = db.get(Task, task_id)
    if task is None:
        raise AppError(404, "TASK_NOT_FOUND", f"Task {task_id} not found.")
    work = db.get(Work, task.work_id)
    if work is None or work.state not in ("draft", "proposed"):
        raise AppError(422, "WORK_LOCKED", "Tasks can only be removed before approval.")

    before = {"work_id": task.work_id, "title": task.title, "department_id": task.department_id}
    db.execute(
        delete(TaskDependency).where(
            (TaskDependency.task_id == task_id) | (TaskDependency.depends_on_task_id == task_id)
        )
    )
    db.delete(task)
    record_audit_event(
        db,
        actor_id=actor.id,
        action="task.deleted",
        entity_type="task",
        entity_id=task_id,
        before=before,
    )
    db.commit()


def approve_work(db: Session, *, work_id: int, actor: CurrentUser, bus: EventBus) -> Work:
    """Transition a proposed work to approved after validating DAG and owners."""
    work = db.get(Work, work_id)
    if work is None:
        raise AppError(404, "WORK_NOT_FOUND", f"Work {work_id} not found.")
    if work.state != "proposed":
        raise AppError(
            422,
            "INVALID_STATE_TRANSITION",
            f"Only 'proposed' works can be approved (current state: '{work.state}').",
        )
    tasks = list_work_tasks(db, work_id)
    if not tasks:
        raise AppError(422, "NO_TASKS", "Cannot approve a work with no tasks.")
    edges = list_task_dependencies(db, work_id)
    validate_dag([t.id for t in tasks], edges)

    unassigned = [t.title for t in tasks if t.owner_id is None]
    if unassigned:
        raise AppError(
            422,
            "UNASSIGNED_TASKS",
            f"Assign an owner to every task before approving: {', '.join(unassigned)}.",
        )

    before = {"state": work.state}
    work.state = "approved"
    record_audit_event(
        db,
        actor_id=actor.id,
        action="work.approved",
        entity_type="work",
        entity_id=work.code,
        before=before,
        after={"state": work.state, "task_count": len(tasks)},
    )
    db.commit()
    db.refresh(work)
    bus.publish("work.approved", {"work_id": work.id, "work_code": work.code, "actor_id": actor.id})
    return work


def serialize_work_detail(db: Session, work: Work) -> dict[str, Any]:
    """Serialize a full work detail payload including critical path calculations."""
    tasks = list_work_tasks(db, work.id)
    edges = list_task_dependencies(db, work.id)
    cp = compute_critical_path(tasks, edges)
    critical_set = set(cp.critical_task_ids)

    deps_by_task: dict[int, list[int]] = defaultdict(list)
    for t_id, dep_id in edges:
        deps_by_task[t_id].append(dep_id)

    depts = {d.id: d for d in org_service.list_departments(db)}
    offices = {o.id: o for o in org_service.list_offices(db)}

    task_rows: list[dict[str, Any]] = []
    for task in tasks:
        dept = depts.get(task.department_id)
        owner = org_service.get_officer(db, task.owner_id) if task.owner_id else None
        owner_office = offices.get(owner.office_id) if owner else None
        task_rows.append(
            {
                "id": task.id,
                "work_id": task.work_id,
                "department_id": task.department_id,
                "department_name": dept.name if dept else "",
                "owner_id": task.owner_id,
                "owner_name": owner.name if owner else None,
                "owner_designation": owner.designation if owner else None,
                "owner_office_id": owner_office.id if owner_office else None,
                "owner_office_name": owner_office.name if owner_office else None,
                "title": task.title,
                "planned_days": task.planned_days,
                "start_date": task.start_date,
                "deadline": task.deadline,
                "status": task.status,
                "blocker_reason": task.blocker_reason,
                "public_summary": task.public_summary,
                "completed_at": task.completed_at,
                "sort_order": task.sort_order,
                "depends_on_task_ids": sorted(deps_by_task.get(task.id, [])),
                "is_critical": task.id in critical_set,
                "slack_days": cp.slack_days.get(task.id, 0),
                "earliest_start": cp.earliest_start.get(task.id),
                "earliest_finish": cp.earliest_finish.get(task.id),
            }
        )

    slip_days = (
        max(0, (cp.projected_finish_date - work.target_date).days)
        if cp.projected_finish_date is not None
        else 0
    )

    return {
        "id": work.id,
        "code": work.code,
        "title": work.title,
        "category": work.category,
        "block": work.block,
        "latitude": work.latitude,
        "longitude": work.longitude,
        "priority": work.priority,
        "target_date": work.target_date,
        "state": work.state,
        "approved_delay_reason": work.approved_delay_reason,
        "created_by": work.created_by,
        "created_at": work.created_at,
        "tasks": task_rows,
        "dependencies": edges,
        "critical_task_ids": cp.critical_task_ids,
        "projected_finish_date": cp.projected_finish_date,
        "schedule_slip_days": slip_days,
    }


def list_works_summary(
    db: Session,
    *,
    user: CurrentUser,
    block: str | None = None,
    department_id: int | None = None,
    state: str | None = None,
) -> list[dict[str, Any]]:
    """List works visible to the user with optional filters and summary metrics."""
    allowed = _visible_work_ids(db, user)
    stmt = select(Work).order_by(Work.priority.asc(), Work.created_at.desc(), Work.id.desc())
    if allowed is not None:
        if not allowed:
            return []
        stmt = stmt.where(Work.id.in_(allowed))
    if block:
        stmt = stmt.where(Work.block == block)
    if state:
        stmt = stmt.where(Work.state == state)

    works = list(db.scalars(stmt).all())
    depts = {d.id: d.name for d in org_service.list_departments(db)}
    results: list[dict[str, Any]] = []
    for work in works:
        tasks = list_work_tasks(db, work.id)
        if department_id is not None and not any(t.department_id == department_id for t in tasks):
            continue
        edges = list_task_dependencies(db, work.id)
        cp = compute_critical_path(tasks, edges)
        dept_names = sorted({depts.get(t.department_id, "") for t in tasks if t.department_id in depts})
        results.append(
            {
                "id": work.id,
                "code": work.code,
                "title": work.title,
                "category": work.category,
                "block": work.block,
                "latitude": work.latitude,
                "longitude": work.longitude,
                "priority": work.priority,
                "target_date": work.target_date,
                "state": work.state,
                "approved_delay_reason": work.approved_delay_reason,
                "created_by": work.created_by,
                "created_at": work.created_at,
                "task_count": len(tasks),
                "done_count": sum(1 for t in tasks if t.status == "done"),
                "blocked_count": sum(1 for t in tasks if t.status == "blocked"),
                "department_names": dept_names,
                "projected_finish_date": cp.projected_finish_date,
            }
        )
    return results


def get_work_state_counts(db: Session, user: CurrentUser) -> dict[str, Any]:
    """Return work counts grouped by state for the caller's role scope."""
    allowed = _visible_work_ids(db, user)
    stmt = select(Work.state)
    if allowed is not None:
        if not allowed:
            return {"total": 0, "by_state": {s: 0 for s in WORK_STATES}}
        stmt = stmt.where(Work.id.in_(allowed))
    states = list(db.scalars(stmt).all())
    by_state = {s: 0 for s in WORK_STATES}
    for st in states:
        by_state[st] = by_state.get(st, 0) + 1
    return {"total": len(states), "by_state": by_state}


def list_my_tasks(db: Session, user: CurrentUser) -> list[dict[str, Any]]:
    """Return strictly the tasks assigned to the authenticated officer."""
    tasks = list(
        db.scalars(
            select(Task).where(Task.owner_id == user.id).order_by(Task.deadline.asc(), Task.id.asc())
        ).all()
    )
    if not tasks:
        return []
    work_ids = {t.work_id for t in tasks}
    works = {w.id: w for w in db.scalars(select(Work).where(Work.id.in_(work_ids))).all()}
    depts = {d.id: d.name for d in org_service.list_departments(db)}

    results: list[dict[str, Any]] = []
    for task in tasks:
        work = works.get(task.work_id)
        if work is None:
            continue
        results.append(
            {
                "id": task.id,
                "work_id": task.work_id,
                "work_code": work.code,
                "work_title": work.title,
                "work_block": work.block,
                "work_priority": work.priority,
                "department_id": task.department_id,
                "department_name": depts.get(task.department_id, ""),
                "title": task.title,
                "planned_days": task.planned_days,
                "start_date": task.start_date,
                "deadline": task.deadline,
                "status": task.status,
                "blocker_reason": task.blocker_reason,
                "public_summary": task.public_summary,
                "completed_at": task.completed_at,
            }
        )
    return results


def get_officer_task_metrics(
    db: Session,
    officer_ids: list[int],
    category: str,
    as_of: date | None = None,
) -> dict[int, dict[str, float]]:
    """Compute explainable workload & history metrics per officer for routing_engine."""
    ref_date = as_of or clock.today()
    metrics: dict[int, dict[str, float]] = {
        oid: {
            "open_count": 0.0,
            "open_weighted": 0.0,
            "overdue_count": 0.0,
            "similar_completed": 0.0,
            "completed_total": 0.0,
            "completed_on_time": 0.0,
            "on_time_rate": 1.0,
        }
        for oid in officer_ids
    }
    if not officer_ids:
        return metrics

    rows = db.execute(
        select(Task, Work.priority, Work.category)
        .join(Work, Work.id == Task.work_id)
        .where(Task.owner_id.in_(officer_ids))
    ).all()

    priority_weight = {1: 3.0, 2: 2.0, 3: 1.0}
    for task, priority, work_category in rows:
        m = metrics[task.owner_id]  # type: ignore[index]
        if task.status == "done":
            m["completed_total"] += 1.0
            if work_category == category:
                m["similar_completed"] += 1.0
            if task.deadline is None or task.completed_at is None or task.completed_at.date() <= task.deadline:
                m["completed_on_time"] += 1.0
        else:
            m["open_count"] += 1.0
            m["open_weighted"] += priority_weight.get(priority, 1.0)
            if task.deadline is not None and task.deadline < ref_date:
                m["overdue_count"] += 1.0

    for m in metrics.values():
        if m["completed_total"] > 0:
            m["on_time_rate"] = m["completed_on_time"] / m["completed_total"]
        else:
            m["on_time_rate"] = 0.0
    return metrics


def create_proposed_tasks_batch(
    db: Session,
    *,
    work_id: int,
    task_specs: list[dict[str, Any]],
    dep_pairs_by_index: list[tuple[int, int]],
    actor: CurrentUser,
) -> list[Task]:
    """Create proposed unassigned tasks from a routing template and set state to proposed."""
    work = db.get(Work, work_id)
    if work is None:
        raise AppError(404, "WORK_NOT_FOUND", f"Work {work_id} not found.")
    if work.state != "draft":
        raise AppError(
            422,
            "INVALID_STATE_TRANSITION",
            f"Proposals can only be generated for 'draft' works (current: '{work.state}').",
        )

    existing = list_work_tasks(db, work_id)
    if existing:
        raise AppError(
            422,
            "TASKS_ALREADY_EXIST",
            "Work already has tasks. Clear them or edit the existing plan directly.",
        )

    created_tasks: list[Task] = []
    for idx, spec in enumerate(task_specs):
        task = Task(
            work_id=work_id,
            department_id=spec["department_id"],
            owner_id=None,  # Humans decide: never auto-assign before approval.
            title=spec["title"],
            planned_days=spec["planned_days"],
            start_date=spec["start_date"],
            deadline=spec["deadline"],
            status="not_started",
            public_summary=spec.get("public_summary") or spec["title"],
            sort_order=spec.get("sort_order", idx),
        )
        db.add(task)
        db.flush()
        created_tasks.append(task)

    task_ids = [t.id for t in created_tasks]
    edge_ids = [(created_tasks[t_idx].id, created_tasks[d_idx].id) for t_idx, d_idx in dep_pairs_by_index]
    validate_dag(task_ids, edge_ids)
    for task_id, dep_id in edge_ids:
        db.add(TaskDependency(task_id=task_id, depends_on_task_id=dep_id))

    work.state = "proposed"
    record_audit_event(
        db,
        actor_id=actor.id,
        action="work.proposed",
        entity_type="work",
        entity_id=work.code,
        before={"state": "draft"},
        after={"state": "proposed", "task_count": len(created_tasks)},
    )
    db.commit()
    for t in created_tasks:
        db.refresh(t)
    return created_tasks


def list_active_tasks_for_sla(db: Session) -> list[tuple[Task, Work]]:
    """Return (task, work) pairs for works in approved or in_progress state."""
    stmt = (
        select(Task, Work)
        .join(Work, Work.id == Task.work_id)
        .where(Work.state.in_(("approved", "in_progress")))
        .order_by(Task.work_id, Task.id)
    )
    return list(db.execute(stmt).all())


def ensure_task_access(
    db: Session,
    task_id: int,
    user: CurrentUser,
    *,
    allow_dept_head: bool = True,
) -> tuple[Task, Work]:
    """Fetch a task and enforce backend role/ownership permissions."""
    task = db.get(Task, task_id)
    if task is None:
        raise AppError(404, "TASK_NOT_FOUND", f"Task {task_id} not found.")
    work = db.get(Work, task.work_id)
    if work is None:
        raise AppError(404, "WORK_NOT_FOUND", f"Work {task.work_id} not found.")

    if user.role in (ROLE_AUTHORITY, ROLE_COORDINATOR):
        return task, work
    if allow_dept_head and user.role == ROLE_DEPT_HEAD and user.department_id == task.department_id:
        return task, work
    if task.owner_id == user.id:
        return task, work
    raise AppError(403, "FORBIDDEN", "You do not have permission to access or update this task.")


def update_task_status(
    db: Session,
    *,
    task_id: int,
    new_status: str,
    blocker_reason: str | None,
    actor: CurrentUser,
    bus: EventBus,
) -> Task:
    """Update a task's status with permission checks, audit logging, and work roll-up."""
    if new_status not in TASK_STATUSES:
        raise AppError(422, "INVALID_STATUS", f"Unknown task status '{new_status}'.")
    task, work = ensure_task_access(db, task_id, actor)
    if actor.role == ROLE_COORDINATOR:
        raise AppError(403, "FORBIDDEN", "Coordinators cannot modify task execution status.")
    if new_status == "blocked" and (not blocker_reason or not blocker_reason.strip()):
        raise AppError(422, "BLOCKER_REASON_REQUIRED", "Provide a plain-language blocker reason.")

    before = {
        "status": task.status,
        "blocker_reason": task.blocker_reason,
        "work_state": work.state,
    }
    task.status = new_status
    if new_status == "blocked":
        task.blocker_reason = blocker_reason.strip()  # type: ignore[union-attr]
        task.completed_at = None
    elif new_status == "done":
        task.blocker_reason = None
        task.completed_at = clock.now()
    else:
        task.blocker_reason = None
        task.completed_at = None

    work_completed = False
    if new_status in ("in_progress", "blocked") and work.state == "approved":
        work.state = "in_progress"
    elif new_status == "done":
        all_tasks = list_work_tasks(db, work.id)
        if all_tasks and all(t.status == "done" for t in all_tasks):
            work.state = "completed"
            work_completed = True
        elif work.state == "approved":
            work.state = "in_progress"

    after = {
        "status": task.status,
        "blocker_reason": task.blocker_reason,
        "work_state": work.state,
    }
    record_audit_event(
        db,
        actor_id=actor.id,
        action="task.status_changed",
        entity_type="task",
        entity_id=task.id,
        before=before,
        after=after,
        reason=task.blocker_reason,
    )
    if work_completed:
        record_audit_event(
            db,
            actor_id=actor.id,
            action="work.completed",
            entity_type="work",
            entity_id=work.code,
            before={"state": before["work_state"]},
            after={"state": "completed"},
        )
    db.commit()
    db.refresh(task)

    bus.publish(
        "task.status_changed",
        {"task_id": task.id, "work_id": work.id, "status": task.status, "actor_id": actor.id},
    )
    if work_completed:
        bus.publish(
            "work.completed",
            {"work_id": work.id, "work_code": work.code, "actor_id": actor.id},
        )
    return task


def apply_review_plan_change(
    db: Session,
    *,
    work_id: int,
    task_id: int | None,
    assignee_id: int | None,
    new_deadline: date | None,
    approved_delay_reason: str | None,
    revise_plan: bool,
    actor: CurrentUser,
) -> Work:
    """Apply a review-meeting plan change and optionally return work to 'proposed'."""
    work = db.get(Work, work_id)
    if work is None:
        raise AppError(404, "WORK_NOT_FOUND", f"Work {work_id} not found.")

    before_work = {
        "state": work.state,
        "approved_delay_reason": work.approved_delay_reason,
    }
    changed = False

    if task_id is not None:
        task = db.get(Task, task_id)
        if task is None or task.work_id != work_id:
            raise AppError(422, "INVALID_TASK", "Selected task does not belong to this work.")
        before_task = {
            "owner_id": task.owner_id,
            "deadline": task.deadline.isoformat() if task.deadline else None,
        }
        if assignee_id is not None:
            if org_service.get_officer(db, assignee_id) is None:
                raise AppError(422, "OFFICER_NOT_FOUND", "Assignee officer does not exist.")
            if task.owner_id != assignee_id:
                task.owner_id = assignee_id
                changed = True
        if new_deadline is not None and task.deadline != new_deadline:
            task.deadline = new_deadline
            changed = True
        if changed:
            record_audit_event(
                db,
                actor_id=actor.id,
                action="task.revised_by_review",
                entity_type="task",
                entity_id=task.id,
                before=before_task,
                after={
                    "owner_id": task.owner_id,
                    "deadline": task.deadline.isoformat() if task.deadline else None,
                },
            )

    if approved_delay_reason is not None and approved_delay_reason.strip():
        work.approved_delay_reason = approved_delay_reason.strip()

    if revise_plan and changed and work.state in ("approved", "in_progress"):
        work.state = "proposed"

    if before_work["state"] != work.state or before_work["approved_delay_reason"] != work.approved_delay_reason:
        record_audit_event(
            db,
            actor_id=actor.id,
            action="work.revised_by_review",
            entity_type="work",
            entity_id=work.code,
            before=before_work,
            after={
                "state": work.state,
                "approved_delay_reason": work.approved_delay_reason,
            },
        )
    db.flush()
    return work
