"""Phase 2 tests: DAG validation, critical path, upstream slip, permissions, and approval."""

from __future__ import annotations

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import AppError
from app.modules.org_hierarchy.models import Department, Officer
from app.modules.work_graph import service as wg_service
from app.modules.work_graph.models import Task
from tests.conftest import auth_headers


def test_dag_cycle_detection_and_self_loop() -> None:
    # Acyclic chain + parallel branch succeeds.
    order = wg_service.validate_dag([1, 2, 3], [(2, 1)])
    assert order.index(1) < order.index(2)

    # Self-loop rejected with 422.
    with pytest.raises(AppError) as exc_info:
        wg_service.validate_dag([1], [(1, 1)])
    assert exc_info.value.status_code == 422
    assert exc_info.value.code == "DAG_CYCLE"

    # 3-node cycle rejected with 422.
    with pytest.raises(AppError) as exc_info2:
        wg_service.validate_dag([1, 2, 3], [(2, 1), (3, 2), (1, 3)])
    assert exc_info2.value.status_code == 422
    assert exc_info2.value.code == "DAG_CYCLE"


def test_critical_path_and_upstream_slip_updates_projected_finish(db_session: Session) -> None:
    start = clock.today()
    t1 = Task(id=1, work_id=1, department_id=1, title="Sanction", planned_days=5, start_date=start)
    t2 = Task(id=2, work_id=1, department_id=2, title="Repair", planned_days=10, start_date=None)
    t3 = Task(id=3, work_id=1, department_id=3, title="Water", planned_days=7, start_date=start)

    edges = [(2, 1)]  # Repair depends on Sanction; Water runs in parallel.
    cp = wg_service.compute_critical_path([t1, t2, t3], edges, base_date=start)
    assert set(cp.critical_task_ids) == {1, 2}
    assert cp.slack_days[3] == 8  # 15 total - 7 = 8 days slack
    assert cp.projected_finish_date == start + timedelta(days=14)

    # Upstream task deadline slips by 4 days -> projected finish shifts by +4 days.
    t1.deadline = start + timedelta(days=8)
    cp_slipped = wg_service.compute_critical_path([t1, t2, t3], edges, base_date=start)
    assert cp_slipped.projected_finish_date == start + timedelta(days=18)
    assert cp_slipped.earliest_start[2] == start + timedelta(days=9)


def test_api_cycle_rejection_and_work_approval_flow(
    client: TestClient, db_session: Session
) -> None:
    authority = db_session.scalar(select(Officer).where(Officer.role == "authority"))
    field_staff = db_session.scalar(select(Officer).where(Officer.name == "Rohan Mandal"))
    deo = db_session.scalar(select(Department).where(Department.code == "DEO"))
    bcd = db_session.scalar(select(Department).where(Department.code == "BCD"))
    assert authority and field_staff and deo and bcd

    auth_h = auth_headers(client, authority.id)
    field_h = auth_headers(client, field_staff.id)

    # Field staff cannot lodge a work.
    target = (clock.today() + timedelta(days=20)).isoformat()
    denied = client.post(
        "/api/v1/works",
        headers=field_h,
        json={"title": "Unauthorized", "category": "school_repair", "block": "Beldaur", "priority": 1, "target_date": target},
    )
    assert denied.status_code == 403

    # Authority lodges a new work.
    created = client.post(
        "/api/v1/works",
        headers=auth_h,
        json={
            "title": "Repair Government Middle School, Beldaur",
            "category": "school_repair",
            "block": "Beldaur",
            "priority": 1,
            "target_date": target,
        },
    )
    assert created.status_code == 201
    work = created.json()
    assert work["code"].startswith("KHG-")
    assert work["state"] == "draft"

    # Add two tasks: B depends on A.
    r1 = client.post(
        f"/api/v1/works/{work['id']}/tasks",
        headers=auth_h,
        json={"title": "Administrative Sanction", "department_id": deo.id, "owner_id": field_staff.id, "planned_days": 5},
    )
    assert r1.status_code == 201
    t_a_id = r1.json()["tasks"][0]["id"]

    r2 = client.post(
        f"/api/v1/works/{work['id']}/tasks",
        headers=auth_h,
        json={"title": "Building Repair", "department_id": bcd.id, "owner_id": field_staff.id, "planned_days": 10, "depends_on_task_ids": [t_a_id]},
    )
    assert r2.status_code == 201
    t_b_id = [t["id"] for t in r2.json()["tasks"] if t["id"] != t_a_id][0]

    # Introducing a cycle A -> B -> A must return HTTP 422.
    cycle_resp = client.patch(
        f"/api/v1/tasks/{t_a_id}",
        headers=auth_h,
        json={"depends_on_task_ids": [t_b_id]},
    )
    assert cycle_resp.status_code == 422
    assert cycle_resp.json()["code"] == "DAG_CYCLE"

    # Cannot approve a draft work (must be proposed first).
    premature = client.post(f"/api/v1/works/{work['id']}/approve", headers=auth_h)
    assert premature.status_code == 422

    # Move to proposed and approve -> succeeds for authority, denied for field_staff.
    wg_work = wg_service.get_work(db_session, work["id"])
    assert wg_work is not None
    wg_work.state = "proposed"
    db_session.commit()

    assert client.post(f"/api/v1/works/{work['id']}/approve", headers=field_h).status_code == 403
    approved = client.post(f"/api/v1/works/{work['id']}/approve", headers=auth_h)
    assert approved.status_code == 200
    assert approved.json()["state"] == "approved"


def test_field_staff_sees_only_own_tasks(client: TestClient, db_session: Session) -> None:
    deepak = db_session.scalar(select(Officer).where(Officer.name == "Deepak Yadav"))
    assert deepak is not None
    headers = auth_headers(client, deepak.id)
    resp = client.get("/api/v1/officers/me/tasks", headers=headers)
    assert resp.status_code == 200
    tasks = resp.json()
    assert len(tasks) >= 1
    assert all(t["title"] == "Desilting and Clearance" for t in tasks)


def test_school_repair_template_critical_path_and_slack(
    client: TestClient, db_session: Session
) -> None:
    authority = db_session.scalar(select(Officer).where(Officer.role == "authority"))
    assert authority is not None
    auth_h = auth_headers(client, authority.id)

    target = (clock.today() + timedelta(days=35)).isoformat()
    created = client.post(
        "/api/v1/works",
        headers=auth_h,
        json={
            "title": "Test School Repair Critical Path",
            "category": "school_repair",
            "block": "Beldaur",
            "priority": 1,
            "target_date": target,
        },
    )
    assert created.status_code == 201
    work_id = created.json()["id"]

    prop = client.post(f"/api/v1/works/{work_id}/propose", headers=auth_h)
    assert prop.status_code == 200

    detail = client.get(f"/api/v1/works/{work_id}", headers=auth_h).json()
    by_title = {t["title"]: t for t in detail["tasks"]}

    assert by_title["Administrative Sanction"]["is_critical"] is True
    assert by_title["Administrative Sanction"]["slack_days"] == 0
    assert by_title["Building Repair"]["is_critical"] is True
    assert by_title["Building Repair"]["slack_days"] == 0
    assert by_title["Water Supply"]["is_critical"] is False
    assert by_title["Water Supply"]["slack_days"] > 0
