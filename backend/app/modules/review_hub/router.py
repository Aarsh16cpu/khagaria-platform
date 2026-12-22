"""FastAPI routes for the ranked review-meeting hub and tracked decisions."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.core.auth import CurrentUser, require_roles
from app.core.config import FeaturesConfig
from app.core.db import get_db
from app.modules.review_hub import service
from app.modules.review_hub.schemas import ReviewActionOut, ReviewDecisionCreate, ReviewItemOut

review_router = APIRouter(prefix="/api/v1/review", tags=["review"])


@review_router.get("/list", response_model=list[ReviewItemOut])
def get_review_list(
    request: Request,
    user: CurrentUser = Depends(require_roles("authority", "dept_head", "coordinator")),
    db: Session = Depends(get_db),
) -> list[ReviewItemOut]:
    features: FeaturesConfig = request.app.state.features
    items = service.get_ranked_review_list(db, user=user, sla_config=features.sla)
    return [ReviewItemOut.model_validate(item) for item in items]


@review_router.post("/decisions", response_model=ReviewActionOut, status_code=201)
def post_review_decision(
    payload: ReviewDecisionCreate,
    request: Request,
    user: CurrentUser = Depends(require_roles("authority", "dept_head")),
    db: Session = Depends(get_db),
) -> ReviewActionOut:
    features: FeaturesConfig = request.app.state.features
    action = service.record_decision(
        db,
        work_id=payload.work_id,
        task_id=payload.task_id,
        flag_id=payload.flag_id,
        decision_text=payload.decision_text,
        assignee_id=payload.assignee_id,
        new_deadline=payload.new_deadline,
        evidence_required=payload.evidence_required,
        approved_delay_reason=payload.approved_delay_reason,
        revise_plan=payload.revise_plan,
        actor=user,
        sla_config=features.sla,
    )
    return ReviewActionOut.model_validate(action)


@review_router.get("/actions", response_model=list[ReviewActionOut])
def get_review_actions(
    work_id: int | None = Query(default=None),
    _user: CurrentUser = Depends(require_roles("authority", "dept_head", "coordinator")),
    db: Session = Depends(get_db),
) -> list[ReviewActionOut]:
    return [ReviewActionOut.model_validate(row) for row in service.list_review_actions(db, work_id=work_id)]


@review_router.post("/actions/{action_id}/close", response_model=ReviewActionOut)
def close_action(
    action_id: int,
    user: CurrentUser = Depends(require_roles("authority", "dept_head")),
    db: Session = Depends(get_db),
) -> ReviewActionOut:
    return ReviewActionOut.model_validate(service.close_review_action(db, action_id=action_id, actor=user))
