"""FastAPI routes for routing templates and explainable work proposals."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.auth import CurrentUser, get_current_user, require_roles
from app.core.config import FeaturesConfig
from app.core.db import get_db
from app.modules.routing_engine import service
from app.modules.routing_engine.schemas import ProposalOut, TaskTemplateOut

routing_router = APIRouter(prefix="/api/v1/routing", tags=["routing"])
proposal_router = APIRouter(prefix="/api/v1/works", tags=["routing"])


@routing_router.get("/templates", response_model=list[TaskTemplateOut])
def get_templates(
    _user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[TaskTemplateOut]:
    return [TaskTemplateOut.model_validate(t) for t in service.list_templates(db)]


@proposal_router.post("/{work_id}/propose", response_model=ProposalOut)
def propose_work_plan(
    work_id: int,
    request: Request,
    user: CurrentUser = Depends(require_roles("authority")),
    db: Session = Depends(get_db),
) -> ProposalOut:
    features: FeaturesConfig = request.app.state.features
    payload = service.generate_proposal(
        db, work_id=work_id, actor=user, weights=features.routing.weights
    )
    return ProposalOut.model_validate(payload)


@proposal_router.get("/{work_id}/proposal", response_model=ProposalOut)
def fetch_work_proposal(
    work_id: int,
    request: Request,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProposalOut:
    features: FeaturesConfig = request.app.state.features
    payload = service.get_proposal(
        db, work_id=work_id, user=user, weights=features.routing.weights
    )
    return ProposalOut.model_validate(payload)
