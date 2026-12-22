"""Service functions for evidence uploads, SLA flagging, and hierarchy escalation.

Uses org_hierarchy.service and work_graph.service — never queries their tables directly.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from pathlib import Path
from typing import Any

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.audit import record_audit_event
from app.core.auth import ROLE_AUTHORITY, ROLE_COORDINATOR, ROLE_DEPT_HEAD, CurrentUser
from app.core.config import SLAConfig, get_settings
from app.core.errors import AppError
from app.modules.org_hierarchy import service as org_service
from app.modules.tracking_sla.models import Evidence, FileReference, Flag
from app.modules.work_graph import service as wg_service

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".pdf", ".txt"}
MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB

ESCALATION_LABELS = {
    0: "Owner Office",
    1: "Supervisor Office",
    2: "Department Head",
    3: "District Authority",
}


def escalation_label(level: int) -> str:
    return ESCALATION_LABELS.get(level, f"Level {level}")


def _resolve_office_for_level(
    db: Session,
    *,
    owner_office_id: int,
    department_id: int,
    level: int,
) -> int:
    """Resolve responsible office at the given escalation level (0..3)."""
    if level <= 0:
        return owner_office_id
    if level == 1:
        sup = org_service.get_supervisor_office_id(db, owner_office_id)
        return sup if sup is not None else owner_office_id
    if level == 2:
        dh = org_service.get_dept_head_office_id(db, department_id)
        return dh if dh is not None else owner_office_id
    auth_office = org_service.get_authority_office_id(db)
    return auth_office if auth_office is not None else owner_office_id


def _owner_or_dept_office_id(db: Session, owner_id: int | None, department_id: int) -> int:
    if owner_id is not None:
        officer = org_service.get_officer(db, owner_id)
        if officer is not None:
            return officer.office_id
    dept_office = org_service.get_dept_head_office_id(db, department_id)
    if dept_office is not None:
        return dept_office
    auth_office = org_service.get_authority_office_id(db)
    if auth_office is not None:
        return auth_office
    raise AppError(500, "NO_OFFICE_CONFIGURED", "No responsible office found in hierarchy.")


def save_evidence(
    db: Session,
    *,
    task_id: int,
    kind: str,
    upload: UploadFile,
    actor: CurrentUser,
    latitude: float | None = None,
    longitude: float | None = None,
) -> Evidence:
    """Validate and persist uploaded photo/document evidence on local disk."""
    if kind not in ("photo", "document"):
        raise AppError(422, "INVALID_EVIDENCE_KIND", "Kind must be 'photo' or 'document'.")
    wg_service.ensure_task_access(db, task_id, actor)

    orig_name = Path(upload.filename or "upload.bin").name
    ext = Path(orig_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise AppError(
            422,
            "UNSUPPORTED_FILE_TYPE",
            f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}.",
        )

    content = upload.file.read()
    if not content:
        raise AppError(422, "EMPTY_FILE", "Uploaded file is empty.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise AppError(422, "FILE_TOO_LARGE", "File exceeds the 10 MB prototype upload limit.")

    upload_dir = get_settings().upload_dir
    upload_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}{ext}"
    (upload_dir / stored_name).write_bytes(content)

    row = Evidence(
        task_id=task_id,
        kind=kind,
        file_path=stored_name,
        original_filename=orig_name[:200],
        mime_type=upload.content_type or "application/octet-stream",
        uploaded_by=actor.id,
        captured_at=clock.now(),
        latitude=latitude,
        longitude=longitude,
    )
    db.add(row)
    db.flush()
    record_audit_event(
        db,
        actor_id=actor.id,
        action="evidence.uploaded",
        entity_type="task",
        entity_id=task_id,
        after={
            "evidence_id": row.id,
            "kind": kind,
            "original_filename": row.original_filename,
        },
    )
    db.commit()
    db.refresh(row)
    return row


def list_task_evidence(db: Session, task_id: int, user: CurrentUser) -> list[dict[str, Any]]:
    """Return evidence metadata for a task after checking role scope."""
    wg_service.ensure_task_access(db, task_id, user)
    rows = list(
        db.scalars(
            select(Evidence).where(Evidence.task_id == task_id).order_by(Evidence.captured_at.desc())
        ).all()
    )
    results: list[dict[str, Any]] = []
    for row in rows:
        officer = org_service.get_officer(db, row.uploaded_by)
        results.append(
            {
                "id": row.id,
                "task_id": row.task_id,
                "kind": row.kind,
                "original_filename": row.original_filename,
                "mime_type": row.mime_type,
                "uploaded_by": row.uploaded_by,
                "uploaded_by_name": officer.name if officer else f"Officer #{row.uploaded_by}",
                "captured_at": row.captured_at,
                "latitude": row.latitude,
                "longitude": row.longitude,
            }
        )
    return results


def get_evidence_file_for_download(db: Session, evidence_id: int, user: CurrentUser) -> tuple[Evidence, Path]:
    """Return Evidence row and verified absolute disk path after checking permissions."""
    row = db.get(Evidence, evidence_id)
    if row is None:
        raise AppError(404, "EVIDENCE_NOT_FOUND", f"Evidence {evidence_id} not found.")
    wg_service.ensure_task_access(db, row.task_id, user)
    target = (get_settings().upload_dir / Path(row.file_path).name).resolve()
    if not target.exists():
        raise AppError(404, "FILE_MISSING", "Evidence file is missing from storage.")
    return row, target


def count_task_evidence(db: Session, task_id: int) -> int:
    """Count attached evidence items for a task (used by review_hub)."""
    return db.query(Evidence).filter(Evidence.task_id == task_id).count()


def add_file_reference(
    db: Session,
    *,
    work_id: int,
    task_id: int | None,
    efile_number: str,
    pending_since: date,
    decision_required: str,
    actor: CurrentUser,
) -> FileReference:
    """Link an e-Office file reference to a work or task."""
    work = wg_service.get_work(db, work_id)
    if work is None:
        raise AppError(404, "WORK_NOT_FOUND", f"Work {work_id} not found.")
    if task_id is not None:
        task = wg_service.get_task(db, task_id)
        if task is None or task.work_id != work_id:
            raise AppError(422, "INVALID_TASK", "Referenced task does not belong to this work.")
    row = FileReference(
        work_id=work_id,
        task_id=task_id,
        efile_number=efile_number.strip(),
        pending_since=pending_since,
        decision_required=decision_required.strip(),
    )
    db.add(row)
    db.flush()
    record_audit_event(
        db,
        actor_id=actor.id,
        action="file_reference.created",
        entity_type="work",
        entity_id=work.code,
        after={"efile_number": row.efile_number, "pending_since": row.pending_since.isoformat()},
    )
    db.commit()
    db.refresh(row)
    return row


def resolve_file_reference(db: Session, *, ref_id: int, actor: CurrentUser) -> FileReference:
    """Mark an e-Office file reference as resolved."""
    row = db.get(FileReference, ref_id)
    if row is None:
        raise AppError(404, "FILE_REF_NOT_FOUND", f"File reference {ref_id} not found.")
    if row.resolved_at is None:
        row.resolved_at = clock.now()
        record_audit_event(
            db,
            actor_id=actor.id,
            action="file_reference.resolved",
            entity_type="file_reference",
            entity_id=row.id,
            after={"efile_number": row.efile_number},
        )
        db.commit()
        db.refresh(row)
    return row


def list_file_references(db: Session, work_id: int, user: CurrentUser) -> list[FileReference]:
    """List e-Office file references linked to a work."""
    wg_service.ensure_work_visible(db, work_id, user)
    return list(
        db.scalars(
            select(FileReference)
            .where(FileReference.work_id == work_id)
            .order_by(FileReference.pending_since.asc(), FileReference.id.asc())
        ).all()
    )


def create_finding_flag(
    db: Session,
    *,
    work_id: int,
    reason_text: str,
    actor_id: int | None,
) -> Flag:
    """Create a finding_unresolved flag (called when citizen feedback is verified)."""
    work = wg_service.get_work(db, work_id)
    if work is None:
        raise AppError(404, "WORK_NOT_FOUND", f"Work {work_id} not found.")
    auth_office = org_service.get_authority_office_id(db)
    if auth_office is None:
        raise AppError(500, "NO_OFFICE_CONFIGURED", "Authority office not found.")
    flag = Flag(
        work_id=work_id,
        task_id=None,
        reason_code="finding_unresolved",
        reason_text=reason_text,
        responsible_office_id=auth_office,
        raised_at=clock.now(),
        escalation_level=0,
    )
    db.add(flag)
    db.flush()
    record_audit_event(
        db,
        actor_id=actor_id,
        action="flag.raised",
        entity_type="flag",
        entity_id=flag.id,
        after={"reason_code": flag.reason_code, "work_id": work_id},
    )
    db.commit()
    db.refresh(flag)
    return flag


def run_sla_check(
    db: Session,
    sla_config: SLAConfig,
    *,
    actor_id: int | None = None,
) -> dict[str, Any]:
    """Scan active tasks and pending files to raise, resolve, and escalate SLA flags."""
    now_dt = clock.now()
    today = now_dt.date()
    created = 0
    resolved = 0
    escalated = 0

    open_flags = list(db.scalars(select(Flag).where(Flag.resolved_at.is_(None))).all())
    by_key: dict[tuple[int | None, int, str], Flag] = {
        (f.task_id, f.work_id, f.reason_code): f for f in open_flags
    }
    active_task_ids: set[int] = set()

    for task, work in wg_service.list_active_tasks_for_sla(db):
        active_task_ids.add(task.id)
        base_office_id = _owner_or_dept_office_id(db, task.owner_id, task.department_id)

        # 1. Deadline missed check.
        dm_key = (task.id, work.id, "deadline_missed")
        if task.status != "done" and task.deadline is not None and task.deadline < today:
            days_late = (today - task.deadline).days
            reason = (
                f"Task '{task.title}' is {days_late} day(s) past its deadline "
                f"({task.deadline.isoformat()})."
            )
            flag = by_key.get(dm_key)
            if flag is None:
                # Back-date raised_at to deadline + 1 day so demo clock jumps escalate naturally.
                raised = datetime(
                    task.deadline.year,
                    task.deadline.month,
                    task.deadline.day,
                    9,
                    0,
                    tzinfo=now_dt.tzinfo,
                )
                flag = Flag(
                    task_id=task.id,
                    work_id=work.id,
                    reason_code="deadline_missed",
                    reason_text=reason,
                    responsible_office_id=base_office_id,
                    raised_at=raised,
                    escalation_level=0,
                )
                db.add(flag)
                db.flush()
                by_key[dm_key] = flag
                open_flags.append(flag)
                created += 1
                record_audit_event(
                    db,
                    actor_id=actor_id,
                    action="flag.raised",
                    entity_type="flag",
                    entity_id=flag.id,
                    after={"reason_code": "deadline_missed", "task_id": task.id, "reason_text": reason},
                )
            else:
                flag.reason_text = reason
        elif dm_key in by_key:
            flag = by_key[dm_key]
            flag.resolved_at = now_dt
            resolved += 1
            record_audit_event(
                db,
                actor_id=actor_id,
                action="flag.resolved",
                entity_type="flag",
                entity_id=flag.id,
                after={"reason_code": "deadline_missed", "task_id": task.id},
            )

        # 2. Blocker raised check.
        bl_key = (task.id, work.id, "blocker_raised")
        if task.status == "blocked":
            reason = f"Blocker raised on '{task.title}': {task.blocker_reason or 'No details provided.'}"
            flag = by_key.get(bl_key)
            if flag is None:
                flag = Flag(
                    task_id=task.id,
                    work_id=work.id,
                    reason_code="blocker_raised",
                    reason_text=reason,
                    responsible_office_id=base_office_id,
                    raised_at=now_dt,
                    escalation_level=0,
                )
                db.add(flag)
                db.flush()
                by_key[bl_key] = flag
                open_flags.append(flag)
                created += 1
                record_audit_event(
                    db,
                    actor_id=actor_id,
                    action="flag.raised",
                    entity_type="flag",
                    entity_id=flag.id,
                    after={"reason_code": "blocker_raised", "task_id": task.id, "reason_text": reason},
                )
            else:
                flag.reason_text = reason
        elif bl_key in by_key:
            flag = by_key[bl_key]
            flag.resolved_at = now_dt
            resolved += 1
            record_audit_event(
                db,
                actor_id=actor_id,
                action="flag.resolved",
                entity_type="flag",
                entity_id=flag.id,
                after={"reason_code": "blocker_raised", "task_id": task.id},
            )

    # 3. Pending file references check.
    file_refs = list(db.scalars(select(FileReference)).all())
    for ref in file_refs:
        fp_key = (ref.task_id, ref.work_id, "file_pending")
        days_pending = (today - ref.pending_since).days
        if ref.resolved_at is None and days_pending >= sla_config.file_pending_days:
            reason = (
                f"File {ref.efile_number} pending for {days_pending} day(s): "
                f"{ref.decision_required}"
            )
            flag = by_key.get(fp_key)
            if flag is None:
                work = wg_service.get_work(db, ref.work_id)
                if work is None:
                    continue
                if ref.task_id is not None:
                    task = wg_service.get_task(db, ref.task_id)
                    office_id = (
                        _owner_or_dept_office_id(db, task.owner_id, task.department_id)
                        if task
                        else org_service.get_authority_office_id(db) or 1
                    )
                else:
                    office_id = org_service.get_authority_office_id(db) or 1
                raised = datetime(
                    ref.pending_since.year,
                    ref.pending_since.month,
                    ref.pending_since.day,
                    9,
                    0,
                    tzinfo=now_dt.tzinfo,
                )
                flag = Flag(
                    task_id=ref.task_id,
                    work_id=ref.work_id,
                    reason_code="file_pending",
                    reason_text=reason,
                    responsible_office_id=office_id,
                    raised_at=raised,
                    escalation_level=0,
                )
                db.add(flag)
                db.flush()
                by_key[fp_key] = flag
                open_flags.append(flag)
                created += 1
                record_audit_event(
                    db,
                    actor_id=actor_id,
                    action="flag.raised",
                    entity_type="flag",
                    entity_id=flag.id,
                    after={"reason_code": "file_pending", "efile_number": ref.efile_number},
                )
            else:
                flag.reason_text = reason
        elif ref.resolved_at is not None and fp_key in by_key:
            flag = by_key[fp_key]
            flag.resolved_at = now_dt
            resolved += 1

    # 4. Escalation pass across all currently open flags.
    step_days = max(1, sla_config.escalation_days_per_level)
    for flag in open_flags:
        if flag.resolved_at is not None:
            continue
        days_open = max(0, (today - flag.raised_at.date()).days)
        target_level = min(3, days_open // step_days)
        if target_level > flag.escalation_level:
            old_level = flag.escalation_level
            old_office = flag.responsible_office_id
            if flag.task_id is not None:
                task = wg_service.get_task(db, flag.task_id)
                if task is not None:
                    base_office = _owner_or_dept_office_id(db, task.owner_id, task.department_id)
                    new_office = _resolve_office_for_level(
                        db,
                        owner_office_id=base_office,
                        department_id=task.department_id,
                        level=target_level,
                    )
                    flag.responsible_office_id = new_office
            else:
                auth_office = org_service.get_authority_office_id(db)
                if auth_office is not None:
                    flag.responsible_office_id = auth_office
            flag.escalation_level = target_level
            flag.last_escalated_at = now_dt
            escalated += 1
            record_audit_event(
                db,
                actor_id=actor_id,
                action="flag.escalated",
                entity_type="flag",
                entity_id=flag.id,
                before={"escalation_level": old_level, "responsible_office_id": old_office},
                after={
                    "escalation_level": target_level,
                    "responsible_office_id": flag.responsible_office_id,
                },
            )

    db.commit()
    open_total = db.query(Flag).filter(Flag.resolved_at.is_(None)).count()
    return {
        "checked_at": now_dt.isoformat(),
        "flags_created": created,
        "flags_resolved": resolved,
        "flags_escalated": escalated,
        "open_flags_total": open_total,
    }


def list_flags(
    db: Session,
    *,
    user: CurrentUser,
    open_only: bool = True,
    work_id: int | None = None,
) -> list[dict[str, Any]]:
    """List flags enriched with work, task, and office names, scoped by role."""
    stmt = select(Flag).order_by(Flag.escalation_level.desc(), Flag.raised_at.asc(), Flag.id.asc())
    if open_only:
        stmt = stmt.where(Flag.resolved_at.is_(None))
    if work_id is not None:
        stmt = stmt.where(Flag.work_id == work_id)

    rows = list(db.scalars(stmt).all())
    offices = {o.id: o.name for o in org_service.list_offices(db)}
    results: list[dict[str, Any]] = []
    for flag in rows:
        work = wg_service.get_work(db, flag.work_id)
        if work is None:
            continue
        task = wg_service.get_task(db, flag.task_id) if flag.task_id else None
        if user.role == ROLE_DEPT_HEAD and task is not None and task.department_id != user.department_id:
            continue
        if user.role not in (ROLE_AUTHORITY, ROLE_COORDINATOR, ROLE_DEPT_HEAD):
            if task is None or task.owner_id != user.id:
                continue
        results.append(
            {
                "id": flag.id,
                "task_id": flag.task_id,
                "task_title": task.title if task else None,
                "work_id": flag.work_id,
                "work_code": work.code,
                "work_title": work.title,
                "reason_code": flag.reason_code,
                "reason_text": flag.reason_text,
                "responsible_office_id": flag.responsible_office_id,
                "responsible_office_name": offices.get(flag.responsible_office_id, ""),
                "raised_at": flag.raised_at,
                "resolved_at": flag.resolved_at,
                "escalation_level": flag.escalation_level,
                "escalation_label": escalation_label(flag.escalation_level),
            }
        )
    return results
