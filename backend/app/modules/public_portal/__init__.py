"""Public portal module (publication gate, snapshots, citizen feedback)."""

from fastapi import FastAPI

from app.core.event_bus import EventBus


def register(app: FastAPI, bus: EventBus) -> None:
    """Register public_portal routes and event listeners (implemented in Phase 6)."""
    del app, bus
