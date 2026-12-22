"""FastAPI routes for demo authentication and organization hierarchy."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.audit import record_audit_event
from app.core.auth import CurrentUser, create_demo_token, get_current_user
from app.core.db import get_db
from app.core.errors import AppError
from app.modules.org_hierarchy import service
from app.modules.org_hierarchy.schemas import (
    CurrentUserOut,
    DemoLoginRequest,
    DemoLoginResponse,
    DemoOfficerOut,
    DepartmentOut,
    OfficeOut,
    OfficerOut,
)

auth_router = APIRouter(prefix="/api/v1/auth", tags=["auth"])
org_router = APIRouter(prefix="/api/v1/org", tags=["org"])


def _to_user_out(user: CurrentUser) -> CurrentUserOut:
    return CurrentUserOut(
        id=user.id,
        name=user.name,
        designation=user.designation,
        office_id=user.office_id,
        office_name=user.office_name,
        department_id=user.department_id,
        department_name=user.department_name,
        role=user.role,
    )


@auth_router.get("/demo-officers", response_model=list[DemoOfficerOut])
def get_demo_officers(db: Session = Depends(get_db)) -> list[DemoOfficerOut]:
    return [DemoOfficerOut.model_validate(item) for item in service.list_demo_officers(db)]


@auth_router.post("/demo-login", response_model=DemoLoginResponse)
def demo_login(payload: DemoLoginRequest, db: Session = Depends(get_db)) -> DemoLoginResponse:
    user = service.build_current_user(db, payload.officer_id)
    if user is None:
        raise AppError(404, "OFFICER_NOT_FOUND", "Selected officer does not exist or is inactive.")
    token, expires_at = create_demo_token(user.id)
    record_audit_event(
        db,
        actor_id=user.id,
        action="auth.demo_login",
        entity_type="officer",
        entity_id=user.id,
        after={"role": user.role, "office_id": user.office_id},
    )
    db.commit()
    return DemoLoginResponse(access_token=token, expires_at=expires_at, user=_to_user_out(user))


@auth_router.get("/me", response_model=CurrentUserOut)
def get_me(user: CurrentUser = Depends(get_current_user)) -> CurrentUserOut:
    return _to_user_out(user)


@org_router.get("/departments", response_model=list[DepartmentOut])
def get_departments(
    _user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[DepartmentOut]:
    return [DepartmentOut.model_validate(d) for d in service.list_departments(db)]


@org_router.get("/offices", response_model=list[OfficeOut])
def get_offices(
    _user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[OfficeOut]:
    return [OfficeOut.model_validate(o) for o in service.list_offices(db)]


@org_router.get("/officers", response_model=list[OfficerOut])
def get_officers(
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[OfficerOut]:
    return [OfficerOut.model_validate(item) for item in service.list_visible_officers(db, user)]
