"""End-to-end API smoke test matching docs/DEMO_WALKTHROUGH.md (Scenes 1–8)."""

from __future__ import annotations

import io
from datetime import date, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock, config
from app.modules.org_hierarchy.models import Officer
from tests.conftest import auth_headers


def test_full_demo_walkthrough_scenario(
    client: TestClient, db_session: Session, tmp_path, monkeypatch
) -> None:
    orig_settings = config.get_settings()
    monkeypatch.setattr(
        config,
        "get_settings",
        lambda: orig_settings.model_copy(update={"upload_dir": tmp_path / "uploads"}),
    )

    try:
        # Scene 1: District at a glance (Authority logs in, fresh DB has 0 open flags).
        authority = db_session.scalar(select(Officer).where(Officer.role == "authority"))
        coordinator = db_session.scalar(select(Officer).where(Officer.role == "coordinator"))
        assert authority is not None, "Scene 1 failed: no authority officer seeded."
        assert coordinator is not None, "Scene 1 failed: no coordinator officer seeded."
        assert coordinator.name == "Sunita Rao", (
            f"Scene 1 failed: expected coordinator 'Sunita Rao', got '{coordinator.name}'."
        )

        auth_h = auth_headers(client, authority.id)
        coord_h = auth_headers(client, coordinator.id)

        initial_flags = client.get("/api/v1/flags", headers=auth_h)
        assert initial_flags.status_code == 200, "Scene 1 failed: /api/v1/flags unreachable."
        assert initial_flags.json() == [], (
            f"Scene 1 failed: expected 0 open flags on fresh DB, got {initial_flags.json()}."
        )

        pub_initial = client.get("/api/v1/public/works")
        assert pub_initial.status_code == 200, "Scene 1 failed: public browse unreachable."
        assert len(pub_initial.json()) >= 2, (
            "Scene 1 failed: expected at least 2 published works on first load."
        )
        assert all(
            "Repair Government Middle School, Beldaur" not in w["title"]
            for w in pub_initial.json()
        ), "Scene 1 failed: Beldaur school repair must not be pre-seeded."

        # Scene 2: Lodge once (~5 weeks ahead).
        target_date = clock.today() + timedelta(days=35)
        lodge = client.post(
            "/api/v1/works",
            headers=auth_h,
            json={
                "title": "Repair Government Middle School, Beldaur",
                "category": "school_repair",
                "block": "Beldaur",
                "priority": 1,
                "target_date": target_date.isoformat(),
            },
        )
        assert lodge.status_code == 201, f"Scene 2 failed: lodge returned {lodge.status_code}: {lodge.text}"
        work = lodge.json()
        work_id = work["id"]
        work_code = work["code"]
        assert work_code.startswith("KHG-"), f"Scene 2 failed: unexpected work code '{work_code}'."

        # Scene 3: System proposes, DM decides (no auto-assign, no numeric score).
        propose = client.post(f"/api/v1/works/{work_id}/propose", headers=auth_h)
        assert propose.status_code == 200, f"Scene 3 failed: propose returned {propose.status_code}: {propose.text}"
        proposal = propose.json()
        assert proposal["state"] == "proposed", "Scene 3 failed: work did not move to 'proposed'."
        assert '"score"' not in propose.text.lower(), "Scene 3 failed: hidden numeric score exposed."
        assert len(proposal["tasks"]) == 3, f"Scene 3 failed: expected 3 tasks, got {len(proposal['tasks'])}."

        by_title = {t["title"]: t for t in proposal["tasks"]}
        sanction = by_title["Administrative Sanction"]
        repair = by_title["Building Repair"]
        water = by_title["Water Supply"]
        assert repair["depends_on_task_ids"] == [sanction["task_id"]], (
            "Scene 3 failed: Building Repair must depend on Administrative Sanction."
        )
        assert water["depends_on_task_ids"] == [], (
            "Scene 3 failed: Water Supply must run in parallel."
        )

        # Top DEO candidate must be active, non-leave, and carry natural explanations.
        assert sanction["candidates"], "Scene 3 failed: no candidates returned for Administrative Sanction."
        top_sanction = sanction["candidates"][0]
        top_officer = db_session.get(Officer, top_sanction["officer_id"])
        assert top_officer is not None and top_officer.is_active and not top_officer.on_leave, (
            "Scene 3 failed: top candidate for Administrative Sanction is inactive or on leave."
        )
        assert top_sanction["explanation"], "Scene 3 failed: missing plain-language explanations."

        # Assign top owner for Sanction & Water; swap Building Repair to 2nd candidate if available.
        chosen_sanction_owner_id = top_sanction["officer_id"]
        repair_choice = (
            repair["candidates"][1]["officer_id"]
            if len(repair["candidates"]) > 1
            else repair["candidates"][0]["officer_id"]
        )
        for tid, oid in (
            (sanction["task_id"], chosen_sanction_owner_id),
            (repair["task_id"], repair_choice),
            (water["task_id"], water["candidates"][0]["officer_id"]),
        ):
            patch = client.patch(f"/api/v1/tasks/{tid}", headers=auth_h, json={"owner_id": oid})
            assert patch.status_code == 200, f"Scene 3 failed: owner patch {tid} returned {patch.status_code}."

        approve = client.post(f"/api/v1/works/{work_id}/approve", headers=auth_h)
        assert approve.status_code == 200, f"Scene 3 failed: approve returned {approve.status_code}."
        assert approve.json()["state"] == "approved", "Scene 3 failed: work not approved."

        # Scene 4: Field officer updates sanction and attaches photo evidence.
        field_h = auth_headers(client, chosen_sanction_owner_id)
        status_resp = client.post(
            f"/api/v1/tasks/{sanction['task_id']}/status",
            headers=field_h,
            json={"status": "in_progress"},
        )
        assert status_resp.status_code == 200, (
            f"Scene 4 failed: field status update returned {status_resp.status_code}: {status_resp.text}"
        )

        ev_resp = client.post(
            f"/api/v1/tasks/{sanction['task_id']}/evidence",
            headers=field_h,
            data={"kind": "photo"},
            files={"file": ("sanction_site.jpg", io.BytesIO(b"demo-jpeg-bytes"), "image/jpeg")},
        )
        assert ev_resp.status_code == 201, (
            f"Scene 4 failed: evidence upload returned {ev_resp.status_code}: {ev_resp.text}"
        )

        # Scene 5: Time passes — Coordinator sets demo clock to sanction deadline + 3 days.
        sanction_deadline = date.fromisoformat(sanction["deadline"])
        override_date = (sanction_deadline + timedelta(days=3)).isoformat()
        clk_resp = client.post("/api/v1/admin/clock", headers=coord_h, json={"date": override_date})
        assert clk_resp.status_code == 200, f"Scene 5 failed: clock override returned {clk_resp.status_code}."
        assert clk_resp.json()["is_overridden"] is True, "Scene 5 failed: clock override flag not set."

        # Scene 6: Delay explains itself — Beldaur Administrative Sanction MUST be #1 on Review Hub.
        review_resp = client.get("/api/v1/review/list", headers=auth_h)
        assert review_resp.status_code == 200, f"Scene 6 failed: review list returned {review_resp.status_code}."
        review_items = review_resp.json()
        assert review_items, "Scene 6 failed: review list is empty after advancing clock."
        first = review_items[0]
        assert first["work_code"] == work_code and first["task_id"] == sanction["task_id"], (
            f"Scene 6 failed: expected Beldaur Administrative Sanction ({work_code}) at rank #1, "
            f"got {first['work_code']} / {first['task_title']} ({first['days_overdue']}d overdue)."
        )
        assert first["reason_text"] and first["responsible_office_name"], (
            "Scene 6 failed: rank #1 item missing reason_text or responsible_office_name."
        )
        assert first["on_critical_path"] is True and first["slack_days"] == 0, (
            f"Scene 6 failed: expected Beldaur sanction on critical path with 0 slack, got {first}."
        )

        secret_decision = "INTERNAL_DEMO_SMOKE_DECISION_NOTE_7741"
        approved_delay_reason = "Extended for revised estimate approval"
        new_deadline = (sanction_deadline + timedelta(days=10)).isoformat()
        dec_resp = client.post(
            "/api/v1/review/decisions",
            headers=auth_h,
            json={
                "work_id": work_id,
                "task_id": sanction["task_id"],
                "flag_id": first["flag_id"],
                "decision_text": secret_decision,
                "new_deadline": new_deadline,
                "evidence_required": True,
                "approved_delay_reason": approved_delay_reason,
                "revise_plan": True,
            },
        )
        assert dec_resp.status_code == 201, f"Scene 6 failed: decision returned {dec_resp.status_code}."
        if dec_resp.json()["work_state"] == "proposed":
            reapprove = client.post(f"/api/v1/works/{work_id}/approve", headers=auth_h)
            assert reapprove.status_code == 200, (
                f"Scene 6 failed: re-approval returned {reapprove.status_code}: {reapprove.text}"
            )

        # Scene 7: Publish & verify public data wall (reusing leak checks).
        pub_resp = client.post(
            f"/api/v1/works/{work_id}/publish",
            headers=auth_h,
            json={"approved_delay_reason": approved_delay_reason},
        )
        assert pub_resp.status_code == 200, f"Scene 7 failed: publish returned {pub_resp.status_code}."

        public_page = client.get(f"/api/v1/public/works/{work_code}")
        assert public_page.status_code == 200, (
            f"Scene 7 failed: public work page returned {public_page.status_code}."
        )
        pub_json = public_page.json()
        pub_text = public_page.text
        assert pub_json["approved_delay_reason"] == approved_delay_reason, (
            "Scene 7 failed: approved delay reason missing from public work page."
        )
        assert pub_json["responsible_office_names"], (
            "Scene 7 failed: responsible offices missing from public work page."
        )
        assert new_deadline in pub_text, "Scene 7 failed: updated deadline missing from public page."

        # Leak assertions: zero internal notes, e-files, metrics, audit info, or officer names.
        for forbidden in (
            secret_decision,
            "E-KHG/DRN/2026/041",
            "on_time_rate",
            "open_weighted",
            "overdue_count",
            "audit_events",
            "blocker_reason",
            "decision_text",
            "contact",
        ):
            assert forbidden not in pub_text, f"Scene 7 leak check failed: found '{forbidden}'."

        for officer_name in db_session.scalars(select(Officer.name)).all():
            assert officer_name not in pub_text, (
                f"Scene 7 leak check failed: officer name '{officer_name}' leaked publicly."
            )

        # Scene 8: Audit trail is populated and immutable.
        audit_resp = client.get(f"/api/v1/audit?entity=work:{work_code}", headers=auth_h)
        assert audit_resp.status_code == 200, "Scene 8 failed: audit trail unreachable."
        actions = {ev["action"] for ev in audit_resp.json()}
        for expected in ("work.created", "work.proposed", "work.approved", "work.published"):
            assert expected in actions, f"Scene 8 failed: missing audit action '{expected}'."
    finally:
        clock.clear_override()
