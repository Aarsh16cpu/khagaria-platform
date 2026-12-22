"""Work graph module (works, tasks, dependencies, critical path)."""

from fastapi import FastAPI

from app.core.event_bus import EventBus


def register(app: FastAPI, bus: EventBus) -> None:
    """Register work_graph routes and event listeners (implemented in Phase 2)."""
    del app, bus
