"""Service layer for publication gate, isolated snapshots, and citizen feedback.

Public read functions query ONLY public_work_snapshots — never join internal tables.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.audit import record_audit_event
from app.core.auth import CurrentUser
from app.core.errors import AppError
from app.modules.org_hierarchy import service as org_service
from app.modules.public_portal.models import CitizenReport, PublicWorkSnapshot
from app.modules.tracking_sla import service as sla_service
from app.modules.work_graph import service as wg_service

PUBLIC_STATUS_MAP = {
    "not_started": "Scheduled",
    "in_progress": "In Progress",
    "blocked": "Delayed / Under Review",
    "done": "Completed",
}

STAGE_MAP = {
    "draft": "Draft",
    "proposed": "Under Review",
    "approved": "Approved",
    "in_progress": "In Progress",
    "completed": "Completed",
    "closed": "Closed",
}


def publish_work_snapshot(
    db: Session,
    *,
    work_id: int,
    actor_id: int,
    show_officer_names: bool,
    approved_delay_reason: str | None = None,
) -> PublicWorkSnapshot:
    """Copy ONLY cleared public fields into public_work_snapshots."""
    work = wg_service.get_work(db, work_id)
    if work is None:
        raise AppError(404, "WORK_NOT_FOUND", f"Work {work_id} not found.")

    if approved_delay_reason is not None and approved_delay_reason.strip():
        work.approved_delay_reason = approved_delay_reason.strip()
        db.flush()

    detail = wg_service.serialize_work_detail(db, work)
    office_names: list[str] = []
    dept_names: list[str] = []
    public_tasks: list[dict[str, Any]] = []

    for task in detail["tasks"]:
        dept_name = task["department_name"] or ""
        if dept_name and dept_name not in dept_names:
            dept_names.append(dept_name)

        # Respect public.show_officer_names flag (defaults to False).
        if show_officer_names and task["owner_name"]:
            office_label = f"{task['owner_name']} ({task['owner_office_name'] or dept_name})"
        else:
            office_label = task["owner_office_name"] or f"{dept_name} Office"
            if not office_label:
                office_label = "District Office"

        if office_label not in office_names:
            office_names.append(office_label)

        deadline_val = task["deadline"]
        public_tasks.append(
            {
                "title": task["title"],
                "office": office_label,
                "department": dept_name,
                "deadline": deadline_val.isoformat() if deadline_val else None,
                "public_status": PUBLIC_STATUS_MAP.get(task["status"], task["status"]),
                "summary": task["public_summary"] or task["title"],
            }
        )

    # Also ensure an office is listed if work has tasks with unassigned owners.
    if not office_names:
        auth_office_id = org_service.get_authority_office_id(db)
        if auth_office_id is not None:
            auth_office = org_service.get_office(db, auth_office_id)
            if auth_office is not None:
                office_names.append(auth_office.name)

    deadline_date = detail["projected_finish_date"] or work.target_date
    snapshot = db.get(PublicWorkSnapshot, work.id)
    now_dt = clock.now()
    if snapshot is None:
        snapshot = PublicWorkSnapshot(
            work_id=work.id,
            code=work.code,
            title=work.title,
            block=work.block,
            latitude=work.latitude,
            longitude=work.longitude,
            stage=STAGE_MAP.get(work.state, work.state),
            department_names=sorted(dept_names),
            responsible_office_names=sorted(office_names),
            tasks_public=public_tasks,
            deadline=deadline_date,
            approved_delay_reason=work.approved_delay_reason,
            published_by=actor_id,
            published_at=now_dt,
        )
        db.add(snapshot)
    else:
        snapshot.code = work.code
        snapshot.title = work.title
        snapshot.block = work.block
        snapshot.latitude = work.latitude
        snapshot.longitude = work.longitude
        snapshot.stage = STAGE_MAP.get(work.state, work.state)
        snapshot.department_names = sorted(dept_names)
        snapshot.responsible_office_names = sorted(office_names)
        snapshot.tasks_public = public_tasks
        snapshot.deadline = deadline_date
        snapshot.approved_delay_reason = work.approved_delay_reason
        snapshot.published_by = actor_id
        snapshot.published_at = now_dt

    record_audit_event(
        db,
        actor_id=actor_id,
        action="work.published",
        entity_type="work",
        entity_id=work.code,
        after={
            "stage": snapshot.stage,
            "deadline": snapshot.deadline.isoformat() if snapshot.deadline else None,
            "approved_delay_reason": snapshot.approved_delay_reason,
        },
    )
    db.commit()
    db.refresh(snapshot)
    return snapshot


def list_public_works(
    db: Session,
    *,
    block: str | None = None,
    department: str | None = None,
    stage: str | None = None,
) -> list[PublicWorkSnapshot]:
    """Read-only browse of public_work_snapshots (no joins to internal tables)."""
    stmt = select(PublicWorkSnapshot).order_by(PublicWorkSnapshot.published_at.desc(), PublicWorkSnapshot.code.asc())
    if block:
        stmt = stmt.where(PublicWorkSnapshot.block == block)
    if stage:
        stmt = stmt.where(PublicWorkSnapshot.stage == stage)

    rows = list(db.scalars(stmt).all())
    if department:
        dept_lower = department.strip().lower()
        rows = [
            r for r in rows if any(d.lower() == dept_lower for d in (r.department_names or []))
        ]
    return rows


def get_public_work_by_code(db: Session, code: str) -> PublicWorkSnapshot:
    """Read-only fetch of one published work snapshot by permanent code."""
    snapshot = db.scalar(select(PublicWorkSnapshot).where(PublicWorkSnapshot.code == code))
    if snapshot is None:
        raise AppError(404, "PUBLIC_WORK_NOT_FOUND", f"No published work found for code '{code}'.")
    return snapshot


def submit_citizen_feedback(
    db: Session,
    *,
    code: str,
    message: str,
    contact: str | None,
) -> CitizenReport:
    """Store unverified citizen feedback referencing a published snapshot only."""
    snapshot = get_public_work_by_code(db, code)
    report = CitizenReport(
        work_id=snapshot.work_id,
        work_code=snapshot.code,
        message=message.strip(),
        contact=contact.strip() if contact and contact.strip() else None,
        status="unverified_citizen_report",
        created_at=clock.now(),
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return report


def list_citizen_reports(db: Session) -> list[CitizenReport]:
    """Internal-only listing of citizen reports including contact details."""
    return list(
        db.scalars(select(CitizenReport).order_by(CitizenReport.created_at.desc(), CitizenReport.id.desc())).all()
    )


def triage_citizen_report(
    db: Session,
    *,
    report_id: int,
    new_status: str,
    actor: CurrentUser,
) -> CitizenReport:
    """Verify or dismiss a citizen report; verified findings raise a flag."""
    report = db.get(CitizenReport, report_id)
    if report is None:
        raise AppError(404, "REPORT_NOT_FOUND", f"Citizen report {report_id} not found.")
    before_status = report.status
    report.status = new_status
    record_audit_event(
        db,
        actor_id=actor.id,
        action="citizen_report.triaged",
        entity_type="citizen_report",
        entity_id=report.id,
        before={"status": before_status},
        after={"status": new_status},
    )
    db.commit()
    db.refresh(report)

    if new_status == "verified_finding" and before_status != "verified_finding":
        sla_service.create_finding_flag(
            db,
            work_id=report.work_id,
            reason_text=f"Verified citizen finding on {report.work_code}: {report.message}",
            actor_id=actor.id,
        )
    return report
