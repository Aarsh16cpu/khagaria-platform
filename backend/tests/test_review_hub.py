"""Phase 5 tests: review list ranking, decision re-approval loop, evidence-gated close."""

from __future__ import annotations

import io
from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock, config
from app.modules.org_hierarchy.models import Officer
from app.modules.work_graph.models import Task, Work
from tests.conftest import auth_headers


def test_review_ranking_and_decision_reapproval_and_evidence_gate(
    client: TestClient, db_session: Session, tmp_path, monkeypatch
) -> None:
    orig_settings = config.get_settings()
    monkeypatch.setattr(
        config,
        "get_settings",
        lambda: orig_settings.model_copy(update={"upload_dir": tmp_path / "uploads"}),
    )

    authority = db_session.scalar(select(Officer).where(Officer.role == "authority"))
    coordinator = db_session.scalar(select(Officer).where(Officer.role == "coordinator"))
    field_staff = db_session.scalar(select(Officer).where(Officer.name == "Rohan Mandal"))
    new_owner = db_session.scalar(select(Officer).where(Officer.name == "Amitabh Roy"))
    w2 = db_session.scalar(select(Work).where(Work.code == "KHG-2026-0002"))
    assert authority and coordinator and field_staff and new_owner and w2

    auth_h = auth_headers(client, authority.id)
    coord_h = auth_headers(client, coordinator.id)
    field_h = auth_headers(client, field_staff.id)

    # Field staff cannot view review list.
    assert client.get("/api/v1/review/list", headers=field_h).status_code == 403

    # Advance demo clock past Damage Assessment deadline (blocks 2 downstream tasks!).
    da_task = db_session.scalar(
        select(Task).where(Task.work_id == w2.id, Task.title == "Damage Assessment")
    )
    assert da_task and da_task.deadline
    client.post(
        "/api/v1/admin/clock",
        headers=coord_h,
        json={"date": (da_task.deadline + timedelta(days=5)).isoformat()},
    )

    review_resp = client.get("/api/v1/review/list", headers=auth_h)
    assert review_resp.status_code == 200
    items = review_resp.json()
    assert len(items) >= 2

    # Verify sort order: (days_overdue desc, blocked_downstream_count desc, work_priority asc).
    keys = [
        (-x["days_overdue"], -x["blocked_downstream_count"], x["work_priority"]) for x in items
    ]
    assert keys == sorted(keys)

    target_item = next(x for x in items if x["task_id"] == da_task.id)
    assert target_item["blocked_downstream_count"] == 2
    assert target_item["suggested_next_step"]

    # Record decision revising owner + deadline + approved delay reason -> moves work back to 'proposed'.
    new_deadline = (clock.today() + timedelta(days=6)).isoformat()
    dec_resp = client.post(
        "/api/v1/review/decisions",
        headers=auth_h,
        json={
            "work_id": w2.id,
            "task_id": da_task.id,
            "flag_id": target_item["flag_id"],
            "decision_text": "Reassign assessment and grant 6-day extension due to waterlogging",
            "assignee_id": new_owner.id,
            "new_deadline": new_deadline,
            "evidence_required": True,
            "approved_delay_reason": "Extended due to heavy waterlogging in Chautham.",
            "revise_plan": True,
        },
    )
    assert dec_resp.status_code == 201
    action = dec_resp.json()
    assert action["status"] == "open"
    assert action["work_state"] == "proposed"

    # Cannot close review action without attached evidence!
    close_fail = client.post(f"/api/v1/review/actions/{action['id']}/close", headers=auth_h)
    assert close_fail.status_code == 422
    assert close_fail.json()["code"] == "EVIDENCE_REQUIRED"

    # Attach evidence to the task, then close succeeds.
    upload = client.post(
        f"/api/v1/tasks/{da_task.id}/evidence",
        headers=auth_h,
        data={"kind": "photo"},
        files={"file": ("assessment.jpg", io.BytesIO(b"photo-data"), "image/jpeg")},
    )
    assert upload.status_code == 201

    close_ok = client.post(f"/api/v1/review/actions/{action['id']}/close", headers=auth_h)
    assert close_ok.status_code == 200
    assert close_ok.json()["status"] == "closed"
