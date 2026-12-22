"""FastAPI routes for publication gate, public data wall, and citizen feedback."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.core.auth import CurrentUser, require_roles
from app.core.config import FeaturesConfig
from app.core.db import get_db
from app.modules.public_portal import service
from app.modules.public_portal.schemas import (
    CitizenFeedbackCreate,
    CitizenFeedbackPublicOut,
    CitizenReportInternalOut,
    CitizenReportTriageRequest,
    PublicWorkSnapshotOut,
    PublishWorkRequest,
)

publish_router = APIRouter(prefix="/api/v1/works", tags=["public"])
public_router = APIRouter(prefix="/api/v1/public", tags=["public"])
reports_router = APIRouter(prefix="/api/v1/citizen-reports", tags=["public"])


@publish_router.post("/{work_id}/publish", response_model=PublicWorkSnapshotOut)
def publish_work(
    work_id: int,
    request: Request,
    payload: PublishWorkRequest | None = None,
    user: CurrentUser = Depends(require_roles("authority")),
    db: Session = Depends(get_db),
) -> PublicWorkSnapshotOut:
    features: FeaturesConfig = request.app.state.features
    delay_reason = payload.approved_delay_reason if payload else None
    snapshot = service.publish_work_snapshot(
        db,
        work_id=work_id,
        actor_id=user.id,
        show_officer_names=features.public.show_officer_names,
        approved_delay_reason=delay_reason,
    )
    return PublicWorkSnapshotOut.model_validate(snapshot, from_attributes=True)


@public_router.get("/works", response_model=list[PublicWorkSnapshotOut])
def browse_public_works(
    block: str | None = Query(default=None),
    department: str | None = Query(default=None),
    stage: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[PublicWorkSnapshotOut]:
    rows = service.list_public_works(db, block=block, department=department, stage=stage)
    return [PublicWorkSnapshotOut.model_validate(r, from_attributes=True) for r in rows]


@public_router.get("/works/{code}", response_model=PublicWorkSnapshotOut)
def get_public_work(code: str, db: Session = Depends(get_db)) -> PublicWorkSnapshotOut:
    snapshot = service.get_public_work_by_code(db, code)
    return PublicWorkSnapshotOut.model_validate(snapshot, from_attributes=True)


@public_router.post("/works/{code}/feedback", response_model=CitizenFeedbackPublicOut, status_code=201)
def post_public_feedback(
    code: str,
    payload: CitizenFeedbackCreate,
    db: Session = Depends(get_db),
) -> CitizenFeedbackPublicOut:
    report = service.submit_citizen_feedback(
        db, code=code, message=payload.message, contact=payload.contact
    )
    return CitizenFeedbackPublicOut.model_validate(report, from_attributes=True)


@reports_router.get("", response_model=list[CitizenReportInternalOut])
def list_internal_reports(
    _user: CurrentUser = Depends(require_roles("authority", "coordinator")),
    db: Session = Depends(get_db),
) -> list[CitizenReportInternalOut]:
    rows = service.list_citizen_reports(db)
    return [CitizenReportInternalOut.model_validate(r, from_attributes=True) for r in rows]


@reports_router.patch("/{report_id}", response_model=CitizenReportInternalOut)
def update_report_status(
    report_id: int,
    payload: CitizenReportTriageRequest,
    user: CurrentUser = Depends(require_roles("authority", "coordinator")),
    db: Session = Depends(get_db),
) -> CitizenReportInternalOut:
    report = service.triage_citizen_report(
        db, report_id=report_id, new_status=payload.status, actor=user
    )
    return CitizenReportInternalOut.model_validate(report, from_attributes=True)
