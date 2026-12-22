"""Audit immutability and access-control tests."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.audit import AuditEvent, ImmutableAuditError, record_audit_event
from app.modules.org_hierarchy.models import Officer
from tests.conftest import auth_headers


def test_audit_event_cannot_be_updated_or_deleted(db_session: Session) -> None:
    row = record_audit_event(
        db_session,
        actor_id=1,
        action="test.created",
        entity_type="work",
        entity_id="KHG-2026-9999",
        after={"state": "draft"},
    )
    db_session.commit()

    row.reason = "attempted tampering"
    with pytest.raises(ImmutableAuditError):
        db_session.commit()
    db_session.rollback()

    persisted = db_session.get(AuditEvent, row.id)
    assert persisted is not None
    assert persisted.reason is None

    db_session.delete(persisted)
    with pytest.raises(ImmutableAuditError):
        db_session.commit()
    db_session.rollback()

    assert db_session.get(AuditEvent, row.id) is not None


def test_audit_api_is_read_only_and_role_restricted(
    client: TestClient, db_session: Session
) -> None:
    authority = db_session.scalar(select(Officer).where(Officer.role == "authority"))
    field_staff = db_session.scalar(select(Officer).where(Officer.role == "field_staff"))
    assert authority is not None and field_staff is not None

    # Unauthenticated callers cannot read audit logs.
    assert client.get("/api/v1/audit").status_code == 401

    # Field staff cannot enumerate internal audit trails.
    field_headers = auth_headers(client, field_staff.id)
    assert client.get("/api/v1/audit", headers=field_headers).status_code == 403

    # Authority can read audit trail (including the login events just written).
    auth_h = auth_headers(client, authority.id)
    resp = client.get("/api/v1/audit?entity=officer", headers=auth_h)
    assert resp.status_code == 200
    events = resp.json()
    assert len(events) >= 2
    assert events[0]["action"] == "auth.demo_login"

    # No mutating endpoints exist on /api/v1/audit.
    assert client.delete("/api/v1/audit", headers=auth_h).status_code in (404, 405)
    assert client.put("/api/v1/audit", headers=auth_h, json={}).status_code in (404, 405)
    assert client.patch("/api/v1/audit", headers=auth_h, json={}).status_code in (404, 405)
