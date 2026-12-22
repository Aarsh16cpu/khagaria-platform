"""Pydantic schemas for task status updates, evidence, flags, and file references."""

from __future__ import annotations

from datetime import date as DateType, datetime

from pydantic import BaseModel, Field


class TaskStatusUpdate(BaseModel):
    status: str = Field(pattern="^(not_started|in_progress|blocked|done)$")
    blocker_reason: str | None = None


class EvidenceOut(BaseModel):
    id: int
    task_id: int
    kind: str
    original_filename: str
    mime_type: str
    uploaded_by: int
    uploaded_by_name: str
    captured_at: datetime
    latitude: float | None
    longitude: float | None


class FlagOut(BaseModel):
    id: int
    task_id: int | None
    task_title: str | None
    work_id: int
    work_code: str
    work_title: str
    reason_code: str
    reason_text: str
    responsible_office_id: int
    responsible_office_name: str
    raised_at: datetime
    resolved_at: datetime | None
    escalation_level: int
    escalation_label: str


class FileReferenceCreate(BaseModel):
    task_id: int | None = None
    efile_number: str = Field(min_length=2, max_length=80)
    pending_since: DateType
    decision_required: str = Field(min_length=2, max_length=500)


class FileReferenceOut(BaseModel):
    id: int
    work_id: int
    task_id: int | None
    efile_number: str
    pending_since: DateType
    decision_required: str
    resolved_at: datetime | None


class RunCheckOut(BaseModel):
    checked_at: str
    flags_created: int
    flags_resolved: int
    flags_escalated: int
    open_flags_total: int


class ClockUpdateRequest(BaseModel):
    date: DateType | None = None
    clear: bool = False


class ClockStatusOut(BaseModel):
    is_overridden: bool
    now: str
    today: str
