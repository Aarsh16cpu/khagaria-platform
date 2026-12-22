"""Service layer for template backward-scheduling and explainable officer routing.

Uses org_hierarchy.service and work_graph.service exclusively — never joins their tables.
"""

from __future__ import annotations

from collections import defaultdict, deque
from datetime import date, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.auth import CurrentUser
from app.core.config import RoutingWeights
from app.core.errors import AppError
from app.modules.org_hierarchy import service as org_service
from app.modules.routing_engine.models import TaskTemplate, TemplateTask
from app.modules.work_graph import service as wg_service


def backward_schedule_from_target(
    items: list[dict[str, Any]],
    dep_pairs_by_index: list[tuple[int, int]],
    target_date: date,
    today: date | None = None,
) -> tuple[list[tuple[date, date]], dict[str, Any] | None]:
    """Compute (start_date, deadline) backward from target_date along the critical path.

    Returns (schedule_per_index, warning_or_none). Warning reports shortfall_days when
    the earliest required start date falls before today.
    """
    ref_today = today or clock.today()
    n = len(items)
    if n == 0:
        return [], None

    in_degree = [0] * n
    succs: dict[int, list[int]] = defaultdict(list)
    preds: dict[int, list[int]] = defaultdict(list)
    for t_idx, d_idx in dep_pairs_by_index:
        succs[d_idx].append(t_idx)
        preds[t_idx].append(d_idx)
        in_degree[t_idx] += 1

    queue = deque(i for i in range(n) if in_degree[i] == 0)
    topo: list[int] = []
    while queue:
        cur = queue.popleft()
        topo.append(cur)
        for nxt in succs[cur]:
            in_degree[nxt] -= 1
            if in_degree[nxt] == 0:
                queue.append(nxt)

    if len(topo) != n:
        raise AppError(422, "DAG_CYCLE", "Template tasks contain a cycle.")

    latest_start: dict[int, date] = {}
    latest_finish: dict[int, date] = {}
    for idx in reversed(topo):
        duration = max(int(items[idx]["default_days"]), 1)
        if succs[idx]:
            lf = min(latest_start[s] - timedelta(days=1) for s in succs[idx])
        else:
            lf = target_date
        ls = lf - timedelta(days=duration - 1)
        latest_finish[idx] = lf
        latest_start[idx] = ls

    min_start = min(latest_start.values())
    warning: dict[str, Any] | None = None
    if min_start < ref_today:
        shortfall = (ref_today - min_start).days
        warning = {
            "shortfall_days": shortfall,
            "message": (
                f"Target date {target_date.isoformat()} cannot be met starting today "
                f"({ref_today.isoformat()}): schedule is short by {shortfall} day(s)."
            ),
        }

    # Forward-assign proposed (start_date, deadline) from min_start so parallel tasks
    # start as early as possible and retain real positive slack before target_date.
    earliest_start: dict[int, date] = {}
    earliest_finish: dict[int, date] = {}
    for idx in topo:
        duration = max(int(items[idx]["default_days"]), 1)
        if preds[idx]:
            es = max(earliest_finish[p] + timedelta(days=1) for p in preds[idx])
        else:
            es = min_start
        earliest_start[idx] = es
        earliest_finish[idx] = es + timedelta(days=duration - 1)

    schedule = [(earliest_start[i], earliest_finish[i]) for i in range(n)]
    return schedule, warning


def _format_explanations(metrics: dict[str, float]) -> list[str]:
    """Turn raw officer signals into plain-language strings (no hidden score)."""
    open_count = int(metrics["open_count"])
    overdue_count = int(metrics["overdue_count"])
    similar = int(metrics["similar_completed"])
    completed_total = int(metrics["completed_total"])
    on_time_pct = round(metrics["on_time_rate"] * 100)

    reasons: list[str] = [
        f"{open_count} open task" if open_count == 1 else f"{open_count} open tasks",
    ]
    if overdue_count == 0:
        reasons.append("No overdue tasks")
    elif overdue_count == 1:
        reasons.append("1 overdue task")
    else:
        reasons.append(f"{overdue_count} overdue tasks")

    if similar == 0:
        reasons.append("No similar works completed")
    elif similar == 1:
        reasons.append("1 similar work completed")
    else:
        reasons.append(f"{similar} similar works completed")

    if completed_total > 0:
        reasons.append(f"{on_time_pct}% on time")
    else:
        reasons.append("No completed history yet")
    return reasons


def rank_candidates_for_task(
    db: Session,
    *,
    department_id: int,
    block: str,
    category: str,
    weights: RoutingWeights,
    as_of: date | None = None,
) -> list[dict[str, Any]]:
    """Return eligible officers ranked by configured weights with plain-language reasons.

    Numeric scores are computed purely for ordering and never included in the output.
    """
    eligible = org_service.list_eligible_officers(db, department_id, block)
    if not eligible:
        return []

    officer_ids = [int(o["id"]) for o in eligible]
    metrics_by_id = wg_service.get_officer_task_metrics(
        db, officer_ids, category, as_of=as_of or clock.today()
    )

    scored: list[tuple[float, float, float, int, dict[str, Any]]] = []
    for officer in eligible:
        oid = int(officer["id"])
        m = metrics_by_id[oid]
        # Normalized [0, 1] signals where higher is better.
        open_signal = 1.0 / (1.0 + m["open_weighted"])
        overdue_signal = 1.0 / (1.0 + m["overdue_count"])
        similar_signal = m["similar_completed"] / (m["similar_completed"] + 1.0)
        on_time_signal = m["on_time_rate"] if m["completed_total"] > 0 else 0.5

        score = (
            weights.open_tasks * open_signal
            + weights.overdue_tasks * overdue_signal
            + weights.similar_completed * similar_signal
            + weights.on_time_rate * on_time_signal
        )
        candidate = {
            "officer_id": oid,
            "name": officer["name"],
            "designation": officer["designation"],
            "office_name": officer["office_name"],
            "role": officer["role"],
            "explanation": _format_explanations(m),
        }
        # Higher score first; tie-break by fewer weighted open tasks, fewer overdue, lower id.
        scored.append((-score, m["open_weighted"], m["overdue_count"], oid, candidate))

    scored.sort(key=lambda row: (row[0], row[1], row[2], row[3]))
    return [row[4] for row in scored]


def list_templates(db: Session) -> list[dict[str, Any]]:
    """Return all task templates with their tasks and department names."""
    depts = {d.id: d.name for d in org_service.list_departments(db)}
    templates = list(db.scalars(select(TaskTemplate).order_by(TaskTemplate.name)).all())
    results: list[dict[str, Any]] = []
    for tmpl in templates:
        ttasks = list(
            db.scalars(
                select(TemplateTask)
                .where(TemplateTask.template_id == tmpl.id)
                .order_by(TemplateTask.sort_order, TemplateTask.id)
            ).all()
        )
        results.append(
            {
                "id": tmpl.id,
                "category": tmpl.category,
                "name": tmpl.name,
                "description": tmpl.description,
                "tasks": [
                    {
                        "id": tt.id,
                        "title": tt.title,
                        "department_id": tt.department_id,
                        "department_name": depts.get(tt.department_id, ""),
                        "default_days": tt.default_days,
                        "sort_order": tt.sort_order,
                        "depends_on_template_task_id": tt.depends_on_template_task_id,
                        "default_public_summary": tt.default_public_summary,
                    }
                    for tt in ttasks
                ],
            }
        )
    return results


def _build_proposal_payload(
    db: Session,
    work_id: int,
    weights: RoutingWeights,
    warning: dict[str, Any] | None = None,
) -> dict[str, Any]:
    work = wg_service.get_work(db, work_id)
    if work is None:
        raise AppError(404, "WORK_NOT_FOUND", f"Work {work_id} not found.")
    detail = wg_service.serialize_work_detail(db, work)

    if warning is None and detail["tasks"]:
        starts = [t["start_date"] for t in detail["tasks"] if t["start_date"] is not None]
        if starts:
            min_start = min(starts)
            today = clock.today()
            if min_start < today:
                shortfall = (today - min_start).days
                warning = {
                    "shortfall_days": shortfall,
                    "message": (
                        f"Target date {work.target_date.isoformat()} cannot be met starting today "
                        f"({today.isoformat()}): schedule is short by {shortfall} day(s)."
                    ),
                }

    proposed_tasks: list[dict[str, Any]] = []
    for task in detail["tasks"]:
        candidates = rank_candidates_for_task(
            db,
            department_id=task["department_id"],
            block=work.block,
            category=work.category,
            weights=weights,
        )
        proposed_tasks.append(
            {
                "task_id": task["id"],
                "title": task["title"],
                "department_id": task["department_id"],
                "department_name": task["department_name"],
                "owner_id": task["owner_id"],
                "planned_days": task["planned_days"],
                "start_date": task["start_date"],
                "deadline": task["deadline"],
                "depends_on_task_ids": task["depends_on_task_ids"],
                "is_critical": task["is_critical"],
                "candidates": candidates,
            }
        )

    return {
        "work_id": work.id,
        "work_code": work.code,
        "work_title": work.title,
        "category": work.category,
        "block": work.block,
        "state": work.state,
        "target_date": work.target_date,
        "schedule_warning": warning,
        "tasks": proposed_tasks,
    }


def generate_proposal(
    db: Session,
    *,
    work_id: int,
    actor: CurrentUser,
    weights: RoutingWeights,
) -> dict[str, Any]:
    """Build proposed unassigned tasks from category template and rank candidates."""
    work = wg_service.get_work(db, work_id)
    if work is None:
        raise AppError(404, "WORK_NOT_FOUND", f"Work {work_id} not found.")
    template = db.scalar(select(TaskTemplate).where(TaskTemplate.category == work.category))
    if template is None:
        raise AppError(
            422,
            "TEMPLATE_NOT_FOUND",
            f"No routing template configured for category '{work.category}'.",
        )

    ttasks = list(
        db.scalars(
            select(TemplateTask)
            .where(TemplateTask.template_id == template.id)
            .order_by(TemplateTask.sort_order, TemplateTask.id)
        ).all()
    )
    if not ttasks:
        raise AppError(422, "EMPTY_TEMPLATE", f"Template '{template.name}' has no tasks.")

    idx_by_tt_id = {tt.id: idx for idx, tt in enumerate(ttasks)}
    dep_pairs_by_index: list[tuple[int, int]] = []
    items: list[dict[str, Any]] = []
    for idx, tt in enumerate(ttasks):
        items.append(
            {
                "title": tt.title,
                "department_id": tt.department_id,
                "default_days": tt.default_days,
                "sort_order": tt.sort_order,
                "public_summary": tt.default_public_summary or tt.title,
            }
        )
        if tt.depends_on_template_task_id is not None:
            dep_idx = idx_by_tt_id.get(tt.depends_on_template_task_id)
            if dep_idx is not None:
                dep_pairs_by_index.append((idx, dep_idx))

    schedule, warning = backward_schedule_from_target(
        items, dep_pairs_by_index, target_date=work.target_date, today=clock.today()
    )
    task_specs: list[dict[str, Any]] = []
    for idx, item in enumerate(items):
        start_d, end_d = schedule[idx]
        task_specs.append(
            {
                "title": item["title"],
                "department_id": item["department_id"],
                "planned_days": item["default_days"],
                "start_date": start_d,
                "deadline": end_d,
                "sort_order": item["sort_order"],
                "public_summary": item["public_summary"],
            }
        )

    wg_service.create_proposed_tasks_batch(
        db,
        work_id=work.id,
        task_specs=task_specs,
        dep_pairs_by_index=dep_pairs_by_index,
        actor=actor,
    )
    return _build_proposal_payload(db, work.id, weights, warning=warning)


def get_proposal(
    db: Session,
    *,
    work_id: int,
    user: CurrentUser,
    weights: RoutingWeights,
) -> dict[str, Any]:
    """Return current work tasks with live ranked candidate officers and explanations."""
    wg_service.ensure_work_visible(db, work_id, user)
    return _build_proposal_payload(db, work_id, weights)
