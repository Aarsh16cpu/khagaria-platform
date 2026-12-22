"""Review hub module (ranked review list, decisions, review actions)."""

from fastapi import FastAPI

from app.core.event_bus import EventBus


def register(app: FastAPI, bus: EventBus) -> None:
    """Register review_hub routes and event listeners (implemented in Phase 5)."""
    del app, bus
