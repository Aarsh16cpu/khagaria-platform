"""Pydantic schemas for the ranked review list and tracked review decisions."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, Field


class ReviewItemOut(BaseModel):
    flag_id: int
    work_id: int
    work_code: str
    work_title: str
    work_block: str
    work_priority: int
    work_state: str
    task_id: int | None
    task_title: str | None
    task_deadline: date | None
    reason_code: str
    reason_text: str
    responsible_office_id: int
    responsible_office_name: str
    escalation_level: int
    escalation_label: str
    days_overdue: int
    blocked_downstream_count: int
    on_critical_path: bool = False
    slack_days: int | None = None
    suggested_next_step: str
    raised_at: datetime


class ReviewDecisionCreate(BaseModel):
    work_id: int
    task_id: int | None = None
    flag_id: int | None = None
    decision_text: str = Field(min_length=3, max_length=1000)
    assignee_id: int | None = None
    new_deadline: date | None = None
    evidence_required: bool = True
    approved_delay_reason: str | None = None
    revise_plan: bool = True


class ReviewActionOut(BaseModel):
    id: int
    work_id: int
    work_code: str
    work_title: str
    work_state: str
    task_id: int | None
    task_title: str | None
    flag_id: int | None
    decision_text: str
    assignee_id: int | None
    assignee_name: str | None
    new_deadline: date | None
    evidence_required: bool
    evidence_count: int
    status: str
    created_by: int
    created_at: datetime
    closed_at: datetime | None
