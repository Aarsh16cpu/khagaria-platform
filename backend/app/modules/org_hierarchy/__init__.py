"""Organization hierarchy module (offices, departments, officers)."""

from fastapi import FastAPI

from app.core.event_bus import EventBus


def register(app: FastAPI, bus: EventBus) -> None:
    """Register org_hierarchy routes and event listeners (implemented in Phase 1)."""
    del app, bus
