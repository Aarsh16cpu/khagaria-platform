"""MANDATORY Public Data Wall & Leak Test (SPEC §10).

Asserts that no /api/v1/public/* route exposes internal notes, officer workloads,
on-time stats, complainant contacts, audit records, e-file numbers, or officer
personal names when public.show_officer_names is False.
"""

from __future__ import annotations

from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.modules.org_hierarchy.models import Officer
from app.modules.work_graph.models import Task, Work
from tests.conftest import auth_headers


def test_public_endpoints_leak_no_internal_data(client: TestClient, db_session: Session) -> None:
    authority = db_session.scalar(select(Officer).where(Officer.role == "authority"))
    field_staff = db_session.scalar(select(Officer).where(Officer.name == "Deepak Yadav"))
    work = db_session.scalar(select(Work).where(Work.code == "KHG-2026-0001"))
    assert authority and field_staff and work

    auth_h = auth_headers(client, authority.id)
    deepak_h = auth_headers(client, field_staff.id)

    secret_blocker = "INTERNAL_SECRET_BLOCKER_DISPUTE_9921"
    secret_decision = "INTERNAL_SECRET_REVIEW_MEMO_8812"
    secret_contact = "9876543210-citizen-secret@example.invalid"

    # Raise a blocker with a unique internal note on a task belonging to KHG-2026-0001.
    task = db_session.scalar(
        select(Task).where(Task.work_id == work.id, Task.owner_id == field_staff.id)
    )
    assert task is not None
    client.post(
        f"/api/v1/tasks/{task.id}/status",
        headers=deepak_h,
        json={"status": "blocked", "blocker_reason": secret_blocker},
    )

    # Record an internal review decision containing a unique internal memo.
    dec = client.post(
        "/api/v1/review/decisions",
        headers=auth_h,
        json={
            "work_id": work.id,
            "task_id": task.id,
            "decision_text": secret_decision,
            "new_deadline": (clock.today() + timedelta(days=5)).isoformat(),
            "evidence_required": True,
            "approved_delay_reason": "Schedule adjusted pending site clearance.",
            "revise_plan": False,
        },
    )
    assert dec.status_code == 201

    # Publish the work (show_officer_names defaults to False).
    pub_resp = client.post(
        f"/api/v1/works/{work.id}/publish",
        headers=auth_h,
        json={"approved_delay_reason": "Schedule adjusted pending site clearance."},
    )
    assert pub_resp.status_code == 200

    # Submit citizen feedback containing a unique internal-only contact string.
    fb_resp = client.post(
        f"/api/v1/public/works/{work.code}/feedback",
        json={"message": "Drain near market corner still has standing water.", "contact": secret_contact},
    )
    assert fb_resp.status_code == 201
    assert fb_resp.json()["status"] == "unverified_citizen_report"
    assert secret_contact not in fb_resp.text

    # Call EVERY public route with NO auth token.
    browse_resp = client.get("/api/v1/public/works")
    detail_resp = client.get(f"/api/v1/public/works/{work.code}")
    filtered_resp = client.get("/api/v1/public/works?block=Alauli")
    assert browse_resp.status_code == detail_resp.status_code == filtered_resp.status_code == 200

    all_public_text = "\n".join([browse_resp.text, detail_resp.text, filtered_resp.text, fb_resp.text])

    # 1. No internal notes, memos, e-file numbers, or complainant contacts.
    for forbidden in (
        secret_blocker,
        secret_decision,
        secret_contact,
        "E-KHG/DRN/2026/041",
        "on_time_rate",
        "open_weighted",
        "overdue_count",
        "audit_events",
        "blocker_reason",
        "decision_text",
        "contact",
        "on_critical_path",
        "slack_days",
        "On the critical path",
        "days of slack",
    ):
        assert forbidden not in all_public_text, f"Leaked forbidden token: {forbidden}"

    # 2. No seeded officer personal names when show_officer_names is False.
    officer_names = list(db_session.scalars(select(Officer.name)).all())
    assert len(officer_names) >= 10
    for name in officer_names:
        assert name not in all_public_text, f"Leaked officer name in public output: {name}"

    # 3. Released delay reason IS visible on the public work page.
    assert "Schedule adjusted pending site clearance." in detail_resp.text

    # 4. Public / unauthenticated callers cannot access internal routes.
    for internal_path in (
        "/api/v1/works",
        "/api/v1/review/list",
        "/api/v1/flags",
        "/api/v1/audit",
        "/api/v1/citizen-reports",
        "/api/v1/org/officers",
    ):
        assert client.get(internal_path).status_code == 401, f"Internal route open: {internal_path}"

    # 5. Internal triage verifies citizen report -> raises finding_unresolved flag.
    reports = client.get("/api/v1/citizen-reports", headers=auth_h).json()
    assert any(r["contact"] == secret_contact for r in reports)
    report_id = reports[0]["id"]
    triaged = client.patch(
        f"/api/v1/citizen-reports/{report_id}",
        headers=auth_h,
        json={"status": "verified_finding"},
    )
    assert triaged.status_code == 200
    flags = client.get(f"/api/v1/flags?work_id={work.id}", headers=auth_h).json()
    assert any(f["reason_code"] == "finding_unresolved" for f in flags)
