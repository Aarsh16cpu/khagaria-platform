"""Pydantic schemas for routing templates and explainable proposals.

Important: numeric ranking scores are intentionally excluded from API responses.
"""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel


class TemplateTaskOut(BaseModel):
    id: int
    title: str
    department_id: int
    department_name: str
    default_days: int
    sort_order: int
    depends_on_template_task_id: int | None
    default_public_summary: str | None


class TaskTemplateOut(BaseModel):
    id: int
    category: str
    name: str
    description: str | None
    tasks: list[TemplateTaskOut]


class CandidateSuggestionOut(BaseModel):
    officer_id: int
    name: str
    designation: str
    office_name: str
    role: str
    explanation: list[str]


class ProposedTaskOut(BaseModel):
    task_id: int
    title: str
    department_id: int
    department_name: str
    owner_id: int | None
    planned_days: int
    start_date: date | None
    deadline: date | None
    depends_on_task_ids: list[int]
    is_critical: bool
    candidates: list[CandidateSuggestionOut]


class ScheduleWarningOut(BaseModel):
    shortfall_days: int
    message: str


class ProposalOut(BaseModel):
    work_id: int
    work_code: str
    work_title: str
    category: str
    block: str
    state: str
    target_date: date
    schedule_warning: ScheduleWarningOut | None
    tasks: list[ProposedTaskOut]
