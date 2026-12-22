"""Pydantic schemas for org hierarchy and demo authentication."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class DepartmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    code: str


class OfficeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    level: str
    parent_id: int | None
    department_id: int | None
    block: str | None


class OfficerOut(BaseModel):
    id: int
    name: str
    designation: str
    office_id: int
    office_name: str
    department_id: int | None
    department_name: str | None
    role: str
    is_active: bool
    on_leave: bool


class DemoOfficerOut(BaseModel):
    id: int
    name: str
    designation: str
    role: str
    office_name: str
    department_name: str | None


class DemoLoginRequest(BaseModel):
    officer_id: int


class CurrentUserOut(BaseModel):
    id: int
    name: str
    designation: str
    office_id: int
    office_name: str
    department_id: int | None
    department_name: str | None
    role: str


class DemoLoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_at: int
    user: CurrentUserOut
