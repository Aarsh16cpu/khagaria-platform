"""Pydantic schemas for public portal snapshots and citizen feedback."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, Field


class PublishWorkRequest(BaseModel):
    approved_delay_reason: str | None = None


class PublicTaskOut(BaseModel):
    title: str
    office: str
    department: str
    deadline: date | None
    public_status: str
    summary: str | None = None


class PublicWorkSnapshotOut(BaseModel):
    code: str
    title: str
    block: str
    latitude: float | None
    longitude: float | None
    stage: str
    department_names: list[str]
    responsible_office_names: list[str]
    tasks_public: list[PublicTaskOut]
    deadline: date | None
    approved_delay_reason: str | None
    published_at: datetime


class CitizenFeedbackCreate(BaseModel):
    message: str = Field(min_length=5, max_length=2000)
    contact: str | None = Field(default=None, max_length=200)


class CitizenFeedbackPublicOut(BaseModel):
    """Public response intentionally omits contact details."""

    id: int
    work_code: str
    status: str
    created_at: datetime


class CitizenReportInternalOut(BaseModel):
    id: int
    work_id: int
    work_code: str
    message: str
    contact: str | None
    status: str
    created_at: datetime


class CitizenReportTriageRequest(BaseModel):
    status: str = Field(pattern="^(unverified_citizen_report|verified_finding|dismissed)$")
