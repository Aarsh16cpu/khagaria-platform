"""Pydantic schemas for works, tasks, dependencies, and critical path."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, Field


class WorkCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    category: str = Field(min_length=2, max_length=64)
    block: str = Field(min_length=2, max_length=80)
    priority: int = Field(default=2, ge=1, le=3)
    target_date: date
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)


class TaskCreate(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    department_id: int
    owner_id: int | None = None
    planned_days: int = Field(default=1, ge=1, le=365)
    start_date: date | None = None
    deadline: date | None = None
    public_summary: str | None = None
    depends_on_task_ids: list[int] = Field(default_factory=list)


class TaskPatch(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=200)
    department_id: int | None = None
    owner_id: int | None = None
    planned_days: int | None = Field(default=None, ge=1, le=365)
    start_date: date | None = None
    deadline: date | None = None
    public_summary: str | None = None
    depends_on_task_ids: list[int] | None = None


class TaskOut(BaseModel):
    id: int
    work_id: int
    department_id: int
    department_name: str
    owner_id: int | None
    owner_name: str | None
    owner_designation: str | None
    owner_office_id: int | None
    owner_office_name: str | None
    title: str
    planned_days: int
    start_date: date | None
    deadline: date | None
    status: str
    blocker_reason: str | None
    public_summary: str | None
    completed_at: datetime | None
    sort_order: int
    depends_on_task_ids: list[int]
    is_critical: bool
    slack_days: int
    earliest_start: date | None
    earliest_finish: date | None


class WorkSummaryOut(BaseModel):
    id: int
    code: str
    title: str
    category: str
    block: str
    latitude: float | None
    longitude: float | None
    priority: int
    target_date: date
    state: str
    approved_delay_reason: str | None
    created_by: int
    created_at: datetime
    task_count: int
    done_count: int
    blocked_count: int
    department_names: list[str]
    projected_finish_date: date | None


class WorkDetailOut(BaseModel):
    id: int
    code: str
    title: str
    category: str
    block: str
    latitude: float | None
    longitude: float | None
    priority: int
    target_date: date
    state: str
    approved_delay_reason: str | None
    created_by: int
    created_at: datetime
    tasks: list[TaskOut]
    dependencies: list[tuple[int, int]]
    critical_task_ids: list[int]
    projected_finish_date: date | None
    schedule_slip_days: int


class MyTaskOut(BaseModel):
    id: int
    work_id: int
    work_code: str
    work_title: str
    work_block: str
    work_priority: int
    department_id: int
    department_name: str
    title: str
    planned_days: int
    start_date: date | None
    deadline: date | None
    status: str
    blocker_reason: str | None
    public_summary: str | None
    completed_at: datetime | None


class WorkStateCountsOut(BaseModel):
    total: int
    by_state: dict[str, int]
