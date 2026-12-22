"""SQLAlchemy models for isolated public snapshots and citizen feedback."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from sqlalchemy import JSON, CheckConstraint, Date, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core import clock
from app.core.db import Base


class PublicWorkSnapshot(Base):
    """Isolated read-only wall for public citizen endpoints. Never join to internal tables."""

    __tablename__ = "public_work_snapshots"

    work_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(32), nullable=False, unique=True, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    block: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    stage: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    department_names: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    responsible_office_names: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    tasks_public: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    deadline: Mapped[date | None] = mapped_column(Date, nullable=True)
    approved_delay_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    published_by: Mapped[int] = mapped_column(Integer, nullable=False)
    published_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=clock.now
    )


class CitizenReport(Base):
    """Citizen feedback on published works. 'contact' is strictly internal."""

    __tablename__ = "citizen_reports"
    __table_args__ = (
        CheckConstraint(
            "status IN ('unverified_citizen_report', 'verified_finding', 'dismissed')",
            name="citizen_report_status_valid",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    work_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    work_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    contact: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="unverified_citizen_report", index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=clock.now
    )
