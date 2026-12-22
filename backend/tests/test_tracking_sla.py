"""Phase 4 tests: status updates, blockers, evidence uploads, flags, escalation, and demo clock."""

from __future__ import annotations

import io
from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.modules.org_hierarchy.models import Officer
from app.modules.work_graph.models import Task, Work
from tests.conftest import auth_headers


def test_demo_clock_restricted_to_coordinator(client: TestClient, db_session: Session) -> None:
    authority = db_session.scalar(select(Officer).where(Officer.role == "authority"))
    coordinator = db_session.scalar(select(Officer).where(Officer.role == "coordinator"))
    assert authority and coordinator

    target_date = (clock.today() + timedelta(days=10)).isoformat()
    # Authority cannot override demo clock.
    assert (
        client.post(
            "/api/v1/admin/clock",
            headers=auth_headers(client, authority.id),
            json={"date": target_date},
        ).status_code
        == 403
    )

    # Coordinator can set and clear demo clock.
    coord_h = auth_headers(client, coordinator.id)
    set_resp = client.post("/api/v1/admin/clock", headers=coord_h, json={"date": target_date})
    assert set_resp.status_code == 200
    assert set_resp.json()["is_overridden"] is True
    assert set_resp.json()["today"] == target_date

    clear_resp = client.post("/api/v1/admin/clock", headers=coord_h, json={"clear": True})
    assert clear_resp.status_code == 200
    assert clear_resp.json()["is_overridden"] is False


def test_field_status_blocker_and_evidence_upload(
    client: TestClient, db_session: Session, tmp_path, monkeypatch
) -> None:
    # Isolate upload directory for tests.
    from app.core import config

    orig_settings = config.get_settings()
    monkeypatch.setattr(
        config,
        "get_settings",
        lambda: orig_settings.model_copy(update={"upload_dir": tmp_path / "uploads"}),
    )

    deepak = db_session.scalar(select(Officer).where(Officer.name == "Deepak Yadav"))
    rohan = db_session.scalar(select(Officer).where(Officer.name == "Rohan Mandal"))
    assert deepak and rohan

    deepak_task = db_session.scalar(select(Task).where(Task.owner_id == deepak.id))
    assert deepak_task is not None

    deepak_h = auth_headers(client, deepak.id)
    rohan_h = auth_headers(client, rohan.id)

    # Another field officer cannot mutate Deepak's task.
    assert (
        client.post(
            f"/api/v1/tasks/{deepak_task.id}/status",
            headers=rohan_h,
            json={"status": "done"},
        ).status_code
        == 403
    )

    # Raising a blocker without reason -> 422.
    assert (
        client.post(
            f"/api/v1/tasks/{deepak_task.id}/status",
            headers=deepak_h,
            json={"status": "blocked"},
        ).status_code
        == 422
    )

    # Raising a blocker creates an open blocker_raised flag.
    blk_resp = client.post(
        f"/api/v1/tasks/{deepak_task.id}/status",
        headers=deepak_h,
        json={"status": "blocked", "blocker_reason": "Encroachment preventing JCB access"},
    )
    assert blk_resp.status_code == 200
    flags = client.get(f"/api/v1/flags?work_id={deepak_task.work_id}", headers=deepak_h).json()
    assert any(f["reason_code"] == "blocker_raised" for f in flags)

    # Attach photo evidence and verify metadata + download.
    upload = client.post(
        f"/api/v1/tasks/{deepak_task.id}/evidence",
        headers=deepak_h,
        data={"kind": "photo"},
        files={"file": ("site_photo.jpg", io.BytesIO(b"fake-jpeg-bytes"), "image/jpeg")},
    )
    assert upload.status_code == 201
    ev_id = upload.json()["id"]

    # Another field officer cannot download Deepak's evidence.
    assert client.get(f"/api/v1/evidence/{ev_id}/file", headers=rohan_h).status_code == 403
    dl = client.get(f"/api/v1/evidence/{ev_id}/file", headers=deepak_h)
    assert dl.status_code == 200
    assert dl.content == b"fake-jpeg-bytes"


def test_deadline_flag_and_escalation_levels_via_demo_clock(
    client: TestClient, db_session: Session
) -> None:
    coordinator = db_session.scalar(select(Officer).where(Officer.role == "coordinator"))
    authority = db_session.scalar(select(Officer).where(Officer.role == "authority"))
    work = db_session.scalar(select(Work).where(Work.code == "KHG-2026-0002"))
    assert coordinator and authority and work

    task = db_session.scalar(
        select(Task).where(Task.work_id == work.id, Task.title == "Damage Assessment")
    )
    assert task is not None and task.deadline is not None

    coord_h = auth_headers(client, coordinator.id)
    auth_h = auth_headers(client, authority.id)

    # Advance clock 1 day past deadline -> level 0 flag raised.
    client.post(
        "/api/v1/admin/clock",
        headers=coord_h,
        json={"date": (task.deadline + timedelta(days=1)).isoformat()},
    )
    flags_l0 = [
        f
        for f in client.get(f"/api/v1/flags?work_id={work.id}", headers=auth_h).json()
        if f["task_id"] == task.id and f["reason_code"] == "deadline_missed"
    ]
    assert len(flags_l0) == 1
    assert flags_l0[0]["escalation_level"] == 0
    assert "past its deadline" in flags_l0[0]["reason_text"]

    # Advance clock 7 days past deadline -> escalated all the way to level 3 (District Authority).
    client.post(
        "/api/v1/admin/clock",
        headers=coord_h,
        json={"date": (task.deadline + timedelta(days=7)).isoformat()},
    )
    flags_l3 = [
        f
        for f in client.get(f"/api/v1/flags?work_id={work.id}", headers=auth_h).json()
        if f["task_id"] == task.id and f["reason_code"] == "deadline_missed"
    ]
    assert len(flags_l3) == 1
    assert flags_l3[0]["escalation_level"] == 3
    assert flags_l3[0]["escalation_label"] == "District Authority"
