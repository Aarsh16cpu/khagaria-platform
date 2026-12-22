"""Append-only audit trail model, ORM immutability guard, and read-only API."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import JSON, DateTime, Integer, String, Text, event, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.core import clock
from app.core.auth import CurrentUser, require_roles
from app.core.db import Base, get_db


class ImmutableAuditError(RuntimeError):
    """Raised if any code attempts to update or delete an audit_events row."""


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    actor_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    entity_id: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    before_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    after_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=clock.now, index=True
    )


@event.listens_for(AuditEvent, "before_update")
def _block_audit_update(_mapper: Any, _connection: Any, _target: AuditEvent) -> None:
    raise ImmutableAuditError("audit_events rows are append-only and cannot be updated.")


@event.listens_for(AuditEvent, "before_delete")
def _block_audit_delete(_mapper: Any, _connection: Any, _target: AuditEvent) -> None:
    raise ImmutableAuditError("audit_events rows are append-only and cannot be deleted.")


class AuditEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    actor_id: int | None
    action: str
    entity_type: str
    entity_id: str
    before_json: dict[str, Any] | None
    after_json: dict[str, Any] | None
    reason: str | None
    created_at: datetime


def record_audit_event(
    db: Session,
    *,
    actor_id: int | None,
    action: str,
    entity_type: str,
    entity_id: str | int,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
    reason: str | None = None,
) -> AuditEvent:
    """Append a single immutable audit event row to the session."""
    row = AuditEvent(
        actor_id=actor_id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        before_json=before,
        after_json=after,
        reason=reason,
        created_at=clock.now(),
    )
    db.add(row)
    db.flush()
    return row


def list_audit_events(
    db: Session,
    *,
    entity_type: str | None = None,
    entity_id: str | None = None,
    limit: int = 200,
) -> list[AuditEvent]:
    """Read-only query of append-only audit events, newest first."""
    stmt = select(AuditEvent)
    if entity_type:
        stmt = stmt.where(AuditEvent.entity_type == entity_type)
    if entity_id:
        stmt = stmt.where(AuditEvent.entity_id == str(entity_id))
    stmt = stmt.order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc()).limit(limit)
    return list(db.scalars(stmt).all())


router = APIRouter(prefix="/api/v1/audit", tags=["audit"])


@router.get("", response_model=list[AuditEventOut])
def get_audit_trail(
    entity: str | None = Query(default=None, description="Filter by entity_type or entity_type:id"),
    entity_id: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=500),
    _user: CurrentUser = Depends(require_roles("authority", "dept_head", "coordinator")),
    db: Session = Depends(get_db),
) -> list[AuditEventOut]:
    resolved_type = entity
    resolved_id = entity_id
    if entity and ":" in entity and entity_id is None:
        resolved_type, resolved_id = entity.split(":", 1)
    rows = list_audit_events(db, entity_type=resolved_type, entity_id=resolved_id, limit=limit)
    return [AuditEventOut.model_validate(row) for row in rows]
