"""Phase 3 tests: backward deadlines, shortfall warning, ranking order, no hidden score."""

from __future__ import annotations

from datetime import timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.config import RoutingWeights
from app.modules.org_hierarchy.models import Department, Officer
from app.modules.routing_engine import service as routing_service
from tests.conftest import auth_headers


def test_backward_schedule_and_shortfall_warning() -> None:
    today = clock.today()
    items = [
        {"title": "Sanction", "default_days": 5},
        {"title": "Repair", "default_days": 10},
        {"title": "Water", "default_days": 7},
    ]
    edges = [(1, 0)]  # Repair depends on Sanction; Water runs in parallel.

    # Feasible target: 20 days out.
    feasible_target = today + timedelta(days=20)
    sched, warning = routing_service.backward_schedule_from_target(items, edges, feasible_target, today)
    assert warning is None
    assert sched[1][1] == feasible_target
    assert sched[1][0] == feasible_target - timedelta(days=9)
    assert sched[0][1] == sched[1][0] - timedelta(days=1)
    assert sched[0][0] == sched[0][1] - timedelta(days=4)
    # Parallel task (Water, 7d) starts at min_start and finishes 8 days before target_date (8d slack).
    assert sched[2][0] == sched[0][0]
    assert sched[2][1] == feasible_target - timedelta(days=8)

    # Infeasible target: 10 days out (critical path needs 15 days -> 4 days shortfall from today).
    tight_target = today + timedelta(days=10)
    _, tight_warning = routing_service.backward_schedule_from_target(items, edges, tight_target, today)
    assert tight_warning is not None
    assert tight_warning["shortfall_days"] == 4


def test_candidate_ranking_explanations_and_no_hidden_score(
    client: TestClient, db_session: Session
) -> None:
    bcd = db_session.scalar(select(Department).where(Department.code == "BCD"))
    assert bcd is not None

    # Default weights rank Amitabh Roy (100% on time, 1 similar) #1,
    # Rohan Mandal (50% on time, 2 similar) #2, and Suresh Kulkarni (no history) #3.
    ranked = routing_service.rank_candidates_for_task(
        db_session,
        department_id=bcd.id,
        block="Beldaur",
        category="school_repair",
        weights=RoutingWeights(),
    )
    assert len(ranked) == 3
    assert ranked[0]["name"] == "Amitabh Roy"
    assert ranked[1]["name"] == "Rohan Mandal"
    assert ranked[2]["name"] == "Suresh Kulkarni"

    # Plain-language reasons present; no hidden numeric score key exposed.
    for cand in ranked:
        assert "score" not in cand
        assert "weight" not in cand
        assert any("open task" in line for line in cand["explanation"])
        assert any("on time" in line or "history yet" in line for line in cand["explanation"])
        assert any("similar work" in line for line in cand["explanation"])


def test_propose_edit_and_approve_demo_flow(
    client: TestClient, db_session: Session
) -> None:
    authority = db_session.scalar(select(Officer).where(Officer.role == "authority"))
    field_staff = db_session.scalar(select(Officer).where(Officer.name == "Rohan Mandal"))
    assert authority and field_staff

    auth_h = auth_headers(client, authority.id)
    field_h = auth_headers(client, field_staff.id)

    target = (clock.today() + timedelta(days=20)).isoformat()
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
    work_id = created.json()["id"]

    # Non-authority cannot generate a proposal.
    assert client.post(f"/api/v1/works/{work_id}/propose", headers=field_h).status_code == 403

    # Generate proposal -> creates 3 unassigned tasks, state = 'proposed'.
    prop_resp = client.post(f"/api/v1/works/{work_id}/propose", headers=auth_h)
    assert prop_resp.status_code == 200
    prop = prop_resp.json()
    assert prop["state"] == "proposed"
    assert prop["schedule_warning"] is None
    assert len(prop["tasks"]) == 3

    by_title = {t["title"]: t for t in prop["tasks"]}
    assert by_title["Building Repair"]["depends_on_task_ids"] == [by_title["Administrative Sanction"]["task_id"]]
    assert by_title["Water Supply"]["depends_on_task_ids"] == []
    # Humans decide: no task auto-assigned by the routing engine!
    assert all(t["owner_id"] is None for t in prop["tasks"])
    # No numeric score anywhere in the serialized proposal JSON.
    assert '"score"' not in prop_resp.text.lower()

    # Approving before assigning owners must fail with 422.
    assert client.post(f"/api/v1/works/{work_id}/approve", headers=auth_h).status_code == 422

    # Authority picks an owner for each proposed task (using top candidate).
    for task in prop["tasks"]:
        assert len(task["candidates"]) >= 1
        chosen = task["candidates"][0]["officer_id"]
        patch = client.patch(
            f"/api/v1/tasks/{task['task_id']}",
            headers=auth_h,
            json={"owner_id": chosen},
        )
        assert patch.status_code == 200

    # Authority approves plan -> transitions to approved.
    approved = client.post(f"/api/v1/works/{work_id}/approve", headers=auth_h)
    assert approved.status_code == 200
    assert approved.json()["state"] == "approved"
