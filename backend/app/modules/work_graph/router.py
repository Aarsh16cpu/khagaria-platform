"""FastAPI routes for works, tasks, critical path, and approval."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.orm import Session

from app.core.auth import CurrentUser, get_current_user, require_roles
from app.core.db import get_db
from app.core.event_bus import EventBus
from app.modules.work_graph import service
from app.modules.work_graph.schemas import (
    MyTaskOut,
    TaskCreate,
    TaskOut,
    TaskPatch,
    WorkCreate,
    WorkDetailOut,
    WorkStateCountsOut,
    WorkSummaryOut,
)

works_router = APIRouter(prefix="/api/v1/works", tags=["works"])
tasks_router = APIRouter(prefix="/api/v1/tasks", tags=["tasks"])
officers_me_router = APIRouter(prefix="/api/v1/officers", tags=["officers"])


@works_router.post("", response_model=WorkDetailOut, status_code=201)
def create_work(
    payload: WorkCreate,
    user: CurrentUser = Depends(require_roles("authority")),
    db: Session = Depends(get_db),
) -> WorkDetailOut:
    work = service.create_work(
        db,
        title=payload.title,
        category=payload.category,
        block=payload.block,
        priority=payload.priority,
        target_date=payload.target_date,
        latitude=payload.latitude,
        longitude=payload.longitude,
        actor=user,
    )
    return WorkDetailOut.model_validate(service.serialize_work_detail(db, work))


@works_router.get("/summary", response_model=WorkStateCountsOut)
def get_works_summary(
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WorkStateCountsOut:
    return WorkStateCountsOut.model_validate(service.get_work_state_counts(db, user))


@works_router.get("", response_model=list[WorkSummaryOut])
def list_works(
    block: str | None = Query(default=None),
    department_id: int | None = Query(default=None),
    state: str | None = Query(default=None),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[WorkSummaryOut]:
    rows = service.list_works_summary(
        db, user=user, block=block, department_id=department_id, state=state
    )
    return [WorkSummaryOut.model_validate(r) for r in rows]


@works_router.get("/{work_id}", response_model=WorkDetailOut)
def get_work_detail(
    work_id: int,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WorkDetailOut:
    work = service.ensure_work_visible(db, work_id, user)
    return WorkDetailOut.model_validate(service.serialize_work_detail(db, work))


@works_router.post("/{work_id}/tasks", response_model=WorkDetailOut, status_code=201)
def create_task(
    work_id: int,
    payload: TaskCreate,
    user: CurrentUser = Depends(require_roles("authority")),
    db: Session = Depends(get_db),
) -> WorkDetailOut:
    service.add_task(
        db,
        work_id=work_id,
        title=payload.title,
        department_id=payload.department_id,
        owner_id=payload.owner_id,
        planned_days=payload.planned_days,
        start_date=payload.start_date,
        deadline=payload.deadline,
        public_summary=payload.public_summary,
        depends_on_task_ids=payload.depends_on_task_ids,
        actor=user,
    )
    work = service.ensure_work_visible(db, work_id, user)
    return WorkDetailOut.model_validate(service.serialize_work_detail(db, work))


@tasks_router.patch("/{task_id}", response_model=TaskOut)
def update_task(
    task_id: int,
    payload: TaskPatch,
    user: CurrentUser = Depends(require_roles("authority")),
    db: Session = Depends(get_db),
) -> TaskOut:
    updates = payload.model_dump(exclude_unset=True)
    task = service.patch_task(db, task_id=task_id, updates=updates, actor=user)
    work = service.ensure_work_visible(db, task.work_id, user)
    detail = service.serialize_work_detail(db, work)
    task_out = next(t for t in detail["tasks"] if t["id"] == task.id)
    return TaskOut.model_validate(task_out)


@tasks_router.delete("/{task_id}", status_code=204, response_class=Response)
def remove_task(
    task_id: int,
    user: CurrentUser = Depends(require_roles("authority")),
    db: Session = Depends(get_db),
) -> Response:
    service.delete_task(db, task_id=task_id, actor=user)
    return Response(status_code=204)


@works_router.post("/{work_id}/approve", response_model=WorkDetailOut)
def approve_work_plan(
    work_id: int,
    request: Request,
    user: CurrentUser = Depends(require_roles("authority")),
    db: Session = Depends(get_db),
) -> WorkDetailOut:
    bus: EventBus = request.app.state.event_bus
    work = service.approve_work(db, work_id=work_id, actor=user, bus=bus)
    return WorkDetailOut.model_validate(service.serialize_work_detail(db, work))


@officers_me_router.get("/me/tasks", response_model=list[MyTaskOut])
def get_my_tasks(
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[MyTaskOut]:
    return [MyTaskOut.model_validate(row) for row in service.list_my_tasks(db, user)]
