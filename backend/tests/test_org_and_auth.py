"""Phase 1 tests: idempotent seed, demo auth, token checks, and role scoping."""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import create_demo_token
from app.modules.org_hierarchy import service as org_service
from app.modules.org_hierarchy.models import Department, Office, Officer
from seeds.seed import seed_all
from tests.conftest import auth_headers


def test_seed_is_idempotent(db_session: Session) -> None:
    first = seed_all(db_session)
    second = seed_all(db_session)
    assert first == second
    assert first["departments"] == 5
    assert first["officers"] >= 10


def test_demo_login_and_token_validation(client: TestClient, db_session: Session) -> None:
    officers_resp = client.get("/api/v1/auth/demo-officers")
    assert officers_resp.status_code == 200
    assert len(officers_resp.json()) >= 10

    authority = db_session.scalar(select(Officer).where(Officer.role == "authority"))
    assert authority is not None

    headers = auth_headers(client, authority.id)
    me_resp = client.get("/api/v1/auth/me", headers=headers)
    assert me_resp.status_code == 200
    assert me_resp.json()["id"] == authority.id
    assert me_resp.json()["role"] == "authority"

    # Missing, malformed, or tampered token -> 401.
    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.get("/api/v1/auth/me", headers={"Authorization": "Bearer bad"}).status_code == 401
    tampered = headers["Authorization"][:-2] + ("AA" if not headers["Authorization"].endswith("AA") else "BB")
    assert client.get("/api/v1/auth/me", headers={"Authorization": tampered}).status_code == 401

    # Expired token -> 401 (using real wall clock so demo clock jumps don't log users out).
    expired_token, _ = create_demo_token(authority.id, ttl_hours=-1)
    expired_resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired_token}"})
    assert expired_resp.status_code == 401
    assert expired_resp.json()["code"] == "TOKEN_EXPIRED"


def test_org_officers_permission_scoping(client: TestClient, db_session: Session) -> None:
    authority = db_session.scalar(select(Officer).where(Officer.role == "authority"))
    bcd_head = db_session.scalar(
        select(Officer).where(Officer.designation == "Executive Engineer (BCD)")
    )
    field_staff = db_session.scalar(
        select(Officer).where(Officer.name == "Rohan Mandal")
    )
    assert authority and bcd_head and field_staff

    # Unauthenticated blocked.
    assert client.get("/api/v1/org/officers").status_code == 401

    # Authority sees everyone.
    all_rows = client.get("/api/v1/org/officers", headers=auth_headers(client, authority.id)).json()
    assert len(all_rows) == db_session.query(Officer).count()

    # Dept head sees own department & descendant offices only.
    bcd_rows = client.get("/api/v1/org/officers", headers=auth_headers(client, bcd_head.id)).json()
    assert bcd_rows
    bcd_dept = db_session.scalar(select(Department).where(Department.code == "BCD"))
    assert bcd_dept is not None
    assert all(row["department_id"] == bcd_dept.id for row in bcd_rows)
    assert len(bcd_rows) < len(all_rows)

    # Field staff sees only themselves.
    self_rows = client.get("/api/v1/org/officers", headers=auth_headers(client, field_staff.id)).json()
    assert [row["id"] for row in self_rows] == [field_staff.id]


def test_eligible_officers_and_hierarchy_helpers(db_session: Session) -> None:
    bcd = db_session.scalar(select(Department).where(Department.code == "BCD"))
    phed = db_session.scalar(select(Department).where(Department.code == "PHED"))
    dm_office = db_session.scalar(select(Office).where(Office.level == "district", Office.department_id.is_(None)))
    assert bcd and phed and dm_office

    # BCD Beldaur includes district-pool + Beldaur field unit, excludes Alauli/Chautham.
    bcd_beldaur = org_service.list_eligible_officers(db_session, bcd.id, "Beldaur")
    names = {o["name"] for o in bcd_beldaur}
    assert "Rohan Mandal" in names
    assert "Amitabh Roy" in names
    assert "Pooja Kumari" not in names

    # PHED excludes Vivek Kumar who is on_leave=True.
    phed_beldaur = org_service.list_eligible_officers(db_session, phed.id, "Beldaur")
    phed_names = {o["name"] for o in phed_beldaur}
    assert "Smita Sinha" in phed_names
    assert "Vivek Kumar" not in phed_names

    # Descendant office traversal covers the full district tree.
    descendants = org_service.get_descendant_office_ids(db_session, dm_office.id)
    assert len(descendants) == db_session.query(Office).count()
