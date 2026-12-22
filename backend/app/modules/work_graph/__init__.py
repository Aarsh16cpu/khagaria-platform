"""Work graph module (works, tasks, dependencies, critical path)."""

from fastapi import FastAPI

from app.core.event_bus import EventBus
from app.modules.work_graph.router import officers_me_router, tasks_router, works_router


def register(app: FastAPI, bus: EventBus) -> None:
    """Register work_graph routes."""
    del bus
    app.include_router(works_router)
    app.include_router(tasks_router)
    app.include_router(officers_me_router)
