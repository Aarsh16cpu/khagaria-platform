"""FastAPI routes for task status, evidence, flags, file references, and demo clock."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core import clock
from app.core.audit import record_audit_event
from app.core.auth import CurrentUser, get_current_user, require_roles
from app.core.config import FeaturesConfig
from app.core.db import get_db
from app.core.errors import AppError
from app.core.event_bus import EventBus
from app.modules.tracking_sla import service
from app.modules.tracking_sla.schemas import (
    ClockStatusOut,
    ClockUpdateRequest,
    EvidenceOut,
    FileReferenceCreate,
    FileReferenceOut,
    FlagOut,
    RunCheckOut,
    TaskStatusUpdate,
)
from app.modules.work_graph import service as wg_service

tracking_router = APIRouter(prefix="/api/v1", tags=["tracking"])
admin_clock_router = APIRouter(prefix="/api/v1/admin", tags=["admin"])


@tracking_router.post("/tasks/{task_id}/status")
def post_task_status(
    task_id: int,
    payload: TaskStatusUpdate,
    request: Request,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    bus: EventBus = request.app.state.event_bus
    features: FeaturesConfig = request.app.state.features
    task = wg_service.update_task_status(
        db,
        task_id=task_id,
        new_status=payload.status,
        blocker_reason=payload.blocker_reason,
        actor=user,
        bus=bus,
    )
    # Keep flags immediately aligned when a task is blocked, unblocked, or completed.
    service.run_sla_check(db, features.sla, actor_id=user.id)
    work = wg_service.get_work(db, task.work_id)
    return {
        "id": task.id,
        "status": task.status,
        "blocker_reason": task.blocker_reason,
        "completed_at": task.completed_at.isoformat() if task.completed_at else None,
        "work_state": work.state if work else None,
    }


@tracking_router.post("/tasks/{task_id}/evidence", response_model=EvidenceOut, status_code=201)
def upload_evidence(
    task_id: int,
    kind: str = Form("photo"),
    latitude: float | None = Form(None),
    longitude: float | None = Form(None),
    file: UploadFile = File(...),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EvidenceOut:
    row = service.save_evidence(
        db,
        task_id=task_id,
        kind=kind,
        upload=file,
        actor=user,
        latitude=latitude,
        longitude=longitude,
    )
    return EvidenceOut(
        id=row.id,
        task_id=row.task_id,
        kind=row.kind,
        original_filename=row.original_filename,
        mime_type=row.mime_type,
        uploaded_by=row.uploaded_by,
        uploaded_by_name=user.name,
        captured_at=row.captured_at,
        latitude=row.latitude,
        longitude=row.longitude,
    )


@tracking_router.get("/tasks/{task_id}/evidence", response_model=list[EvidenceOut])
def get_task_evidence(
    task_id: int,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[EvidenceOut]:
    return [EvidenceOut.model_validate(item) for item in service.list_task_evidence(db, task_id, user)]


@tracking_router.get("/evidence/{evidence_id}/file")
def download_evidence_file(
    evidence_id: int,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FileResponse:
    row, path = service.get_evidence_file_for_download(db, evidence_id, user)
    return FileResponse(path=str(path), media_type=row.mime_type, filename=row.original_filename)


@tracking_router.get("/works/{work_id}/file-references", response_model=list[FileReferenceOut])
def get_work_file_references(
    work_id: int,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[FileReferenceOut]:
    return [
        FileReferenceOut.model_validate(r, from_attributes=True)
        for r in service.list_file_references(db, work_id, user)
    ]


@tracking_router.post(
    "/works/{work_id}/file-references", response_model=FileReferenceOut, status_code=201
)
def create_work_file_reference(
    work_id: int,
    payload: FileReferenceCreate,
    request: Request,
    user: CurrentUser = Depends(require_roles("authority", "dept_head", "coordinator")),
    db: Session = Depends(get_db),
) -> FileReferenceOut:
    row = service.add_file_reference(
        db,
        work_id=work_id,
        task_id=payload.task_id,
        efile_number=payload.efile_number,
        pending_since=payload.pending_since,
        decision_required=payload.decision_required,
        actor=user,
    )
    features: FeaturesConfig = request.app.state.features
    service.run_sla_check(db, features.sla, actor_id=user.id)
    return FileReferenceOut.model_validate(row, from_attributes=True)


@tracking_router.post("/file-references/{ref_id}/resolve", response_model=FileReferenceOut)
def resolve_work_file_reference(
    ref_id: int,
    request: Request,
    user: CurrentUser = Depends(require_roles("authority", "dept_head", "coordinator")),
    db: Session = Depends(get_db),
) -> FileReferenceOut:
    row = service.resolve_file_reference(db, ref_id=ref_id, actor=user)
    features: FeaturesConfig = request.app.state.features
    service.run_sla_check(db, features.sla, actor_id=user.id)
    return FileReferenceOut.model_validate(row, from_attributes=True)


@tracking_router.get("/flags", response_model=list[FlagOut])
def get_flags(
    open_only: bool = Query(default=True),
    work_id: int | None = Query(default=None),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[FlagOut]:
    return [
        FlagOut.model_validate(row)
        for row in service.list_flags(db, user=user, open_only=open_only, work_id=work_id)
    ]


@tracking_router.post("/tracking/run-check", response_model=RunCheckOut)
def trigger_sla_check(
    request: Request,
    user: CurrentUser = Depends(require_roles("authority", "coordinator")),
    db: Session = Depends(get_db),
) -> RunCheckOut:
    features: FeaturesConfig = request.app.state.features
    summary = service.run_sla_check(db, features.sla, actor_id=user.id)
    return RunCheckOut.model_validate(summary)


@admin_clock_router.get("/clock", response_model=ClockStatusOut)
def get_clock_status() -> ClockStatusOut:
    return ClockStatusOut.model_validate(clock.get_status())


@admin_clock_router.post("/clock", response_model=ClockStatusOut)
def set_demo_clock(
    payload: ClockUpdateRequest,
    request: Request,
    user: CurrentUser = Depends(require_roles("coordinator")),
    db: Session = Depends(get_db),
) -> ClockStatusOut:
    if payload.clear:
        clock.clear_override()
        record_audit_event(
            db,
            actor_id=user.id,
            action="clock.cleared",
            entity_type="system",
            entity_id="clock",
        )
        db.commit()
    elif payload.date is not None:
        resolved = clock.set_override(payload.date)
        record_audit_event(
            db,
            actor_id=user.id,
            action="clock.updated",
            entity_type="system",
            entity_id="clock",
            after={"override_date": resolved.date().isoformat()},
        )
        db.commit()
    else:
        raise AppError(422, "CLOCK_DATE_REQUIRED", "Provide 'date' or set 'clear': true.")

    features: FeaturesConfig = request.app.state.features
    service.run_sla_check(db, features.sla, actor_id=user.id)
    return ClockStatusOut.model_validate(clock.get_status())
