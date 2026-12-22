"""Service layer for review-meeting ranking, tracked decisions, and re-approval loops.

Calls tracking_sla.service, work_graph.service, and org_hierarchy.service exclusively.
"""

from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.audit import record_audit_event
from app.core.auth import CurrentUser
from app.core.config import SLAConfig
from app.core.errors import AppError
from app.modules.org_hierarchy import service as org_service
from app.modules.review_hub.models import ReviewAction
from app.modules.tracking_sla import service as sla_service
from app.modules.work_graph import service as wg_service


def _suggest_next_step(reason_code: str, escalation_level: int, blocked_downstream: int) -> str:
    if reason_code == "blocker_raised":
        return "Resolve field blocker or reassign task owner with updated deadline."
    if reason_code == "file_pending":
        return "Clear pending e-Office file decision and record disposal date."
    if reason_code == "finding_unresolved":
        return "Verify citizen finding via field inspection and attach evidence."
    if blocked_downstream > 0:
        return f"Urgent: unblock or revise owner/deadline ({blocked_downstream} downstream task(s) impacted)."
    if escalation_level >= 2:
        return "Escalate in review meeting; set revised deadline and require photo evidence."
    return "Follow up with responsible office and confirm revised completion date."


def get_ranked_review_list(
    db: Session,
    *,
    user: CurrentUser,
    sla_config: SLAConfig,
) -> list[dict[str, Any]]:
    """Return open flags ranked by days overdue, blocked downstream tasks, then priority."""
    sla_service.run_sla_check(db, sla_config, actor_id=user.id)
    flags = sla_service.list_flags(db, user=user, open_only=True)
    today = clock.today()

    items: list[dict[str, Any]] = []
    for flag in flags:
        work = wg_service.get_work(db, flag["work_id"])
        if work is None:
            continue
        task_id = flag["task_id"]
        task = wg_service.get_task(db, task_id) if task_id is not None else None
        if task is not None and task.deadline is not None and flag["reason_code"] == "deadline_missed":
            days_overdue = max(0, (today - task.deadline).days)
        else:
            raised_date = flag["raised_at"].date()
            days_overdue = max(0, (today - raised_date).days)

        blocked_downstream = (
            wg_service.get_downstream_blocked_count(db, task_id) if task_id is not None else 0
        )
        cp_info = (
            wg_service.get_task_critical_path_info(db, task_id) if task_id is not None else None
        )
        items.append(
            {
                "flag_id": flag["id"],
                "work_id": work.id,
                "work_code": work.code,
                "work_title": work.title,
                "work_block": work.block,
                "work_priority": work.priority,
                "work_state": work.state,
                "task_id": task_id,
                "task_title": task.title if task else None,
                "task_deadline": task.deadline if task else None,
                "reason_code": flag["reason_code"],
                "reason_text": flag["reason_text"],
                "responsible_office_id": flag["responsible_office_id"],
                "responsible_office_name": flag["responsible_office_name"],
                "escalation_level": flag["escalation_level"],
                "escalation_label": flag["escalation_label"],
                "days_overdue": days_overdue,
                "blocked_downstream_count": blocked_downstream,
                "on_critical_path": bool(cp_info["is_critical"]) if cp_info else False,
                "slack_days": int(cp_info["slack_days"]) if cp_info else None,
                "suggested_next_step": _suggest_next_step(
                    flag["reason_code"], flag["escalation_level"], blocked_downstream
                ),
                "raised_at": flag["raised_at"],
            }
        )

    # Sort order: days_overdue desc, blocked_downstream desc, priority asc (1 = highest).
    items.sort(
        key=lambda row: (
            -row["days_overdue"],
            -row["blocked_downstream_count"],
            row["work_priority"],
            row["flag_id"],
        )
    )
    return items


def serialize_action(db: Session, action: ReviewAction) -> dict[str, Any]:
    work = wg_service.get_work(db, action.work_id)
    task = wg_service.get_task(db, action.task_id) if action.task_id else None
    assignee = org_service.get_officer(db, action.assignee_id) if action.assignee_id else None
    ev_count = sla_service.count_task_evidence(db, action.task_id) if action.task_id else 0
    return {
        "id": action.id,
        "work_id": action.work_id,
        "work_code": work.code if work else "",
        "work_title": work.title if work else "",
        "work_state": work.state if work else "",
        "task_id": action.task_id,
        "task_title": task.title if task else None,
        "flag_id": action.flag_id,
        "decision_text": action.decision_text,
        "assignee_id": action.assignee_id,
        "assignee_name": assignee.name if assignee else None,
        "new_deadline": action.new_deadline,
        "evidence_required": action.evidence_required,
        "evidence_count": ev_count,
        "status": action.status,
        "created_by": action.created_by,
        "created_at": action.created_at,
        "closed_at": action.closed_at,
    }


def record_decision(
    db: Session,
    *,
    work_id: int,
    task_id: int | None,
    flag_id: int | None,
    decision_text: str,
    assignee_id: int | None,
    new_deadline: date | None,
    evidence_required: bool,
    approved_delay_reason: str | None,
    revise_plan: bool,
    actor: CurrentUser,
    sla_config: SLAConfig,
) -> dict[str, Any]:
    """Create a tracked review_action and optionally revise plan back to 'proposed'."""
    work = wg_service.get_work(db, work_id)
    if work is None:
        raise AppError(404, "WORK_NOT_FOUND", f"Work {work_id} not found.")

    action = ReviewAction(
        work_id=work_id,
        task_id=task_id,
        flag_id=flag_id,
        decision_text=decision_text.strip(),
        assignee_id=assignee_id,
        new_deadline=new_deadline,
        evidence_required=evidence_required,
        status="open",
        created_by=actor.id,
        created_at=clock.now(),
    )
    db.add(action)
    db.flush()

    if assignee_id is not None or new_deadline is not None or (approved_delay_reason and approved_delay_reason.strip()):
        wg_service.apply_review_plan_change(
            db,
            work_id=work_id,
            task_id=task_id,
            assignee_id=assignee_id,
            new_deadline=new_deadline,
            approved_delay_reason=approved_delay_reason,
            revise_plan=revise_plan,
            actor=actor,
        )

    record_audit_event(
        db,
        actor_id=actor.id,
        action="review.decision_recorded",
        entity_type="review_action",
        entity_id=action.id,
        after={
            "work_id": work_id,
            "task_id": task_id,
            "assignee_id": assignee_id,
            "new_deadline": new_deadline.isoformat() if new_deadline else None,
            "evidence_required": evidence_required,
        },
        reason=decision_text.strip(),
    )
    db.commit()
    db.refresh(action)

    # Re-run SLA check so any extended deadline updates/resolves its open flag.
    sla_service.run_sla_check(db, sla_config, actor_id=actor.id)
    return serialize_action(db, action)


def list_review_actions(db: Session, *, work_id: int | None = None) -> list[dict[str, Any]]:
    stmt = select(ReviewAction).order_by(ReviewAction.status.asc(), ReviewAction.created_at.desc(), ReviewAction.id.desc())
    if work_id is not None:
        stmt = stmt.where(ReviewAction.work_id == work_id)
    return [serialize_action(db, row) for row in db.scalars(stmt).all()]


def close_review_action(db: Session, *, action_id: int, actor: CurrentUser) -> dict[str, Any]:
    """Close a review action only after required evidence is attached."""
    action = db.get(ReviewAction, action_id)
    if action is None:
        raise AppError(404, "REVIEW_ACTION_NOT_FOUND", f"Review action {action_id} not found.")
    if action.status == "closed":
        return serialize_action(db, action)

    if action.evidence_required:
        ev_count = sla_service.count_task_evidence(db, action.task_id) if action.task_id else 0
        if ev_count < 1:
            raise AppError(
                422,
                "EVIDENCE_REQUIRED",
                "Attach at least one evidence photo or document to the task before closing this review action.",
            )

    action.status = "closed"
    action.closed_at = clock.now()
    record_audit_event(
        db,
        actor_id=actor.id,
        action="review.action_closed",
        entity_type="review_action",
        entity_id=action.id,
        before={"status": "open"},
        after={"status": "closed"},
    )
    db.commit()
    db.refresh(action)
    return serialize_action(db, action)
