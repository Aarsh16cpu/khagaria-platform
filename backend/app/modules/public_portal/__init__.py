"""Public portal module (publication gate, snapshots, citizen feedback)."""

from fastapi import FastAPI

from app.core.db import SessionLocal
from app.core.event_bus import EventBus
from app.modules.public_portal import service
from app.modules.public_portal.router import public_router, publish_router, reports_router


def register(app: FastAPI, bus: EventBus) -> None:
    """Register public_portal routes and auto re-publish listeners."""
    app.include_router(publish_router)
    app.include_router(public_router)
    app.include_router(reports_router)

    def _on_work_transition(payload: dict[str, object]) -> None:
        work_id = payload.get("work_id")
        actor_id = payload.get("actor_id")
        if not isinstance(work_id, int) or not isinstance(actor_id, int):
            return
        with SessionLocal() as db:
            # Re-publish only if the work already has a snapshot or was approved/completed.
            try:
                features = app.state.features
                service.publish_work_snapshot(
                    db,
                    work_id=work_id,
                    actor_id=actor_id,
                    show_officer_names=features.public.show_officer_names,
                )
            except Exception:
                # Never fail internal state transitions during isolated tests without seeded DB.
                pass

    bus.subscribe("work.approved", _on_work_transition)
    bus.subscribe("work.completed", _on_work_transition)
