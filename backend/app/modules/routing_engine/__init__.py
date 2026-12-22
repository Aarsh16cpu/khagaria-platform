"""Routing engine module (templates, candidate ranking, explanations)."""

from fastapi import FastAPI

from app.core.event_bus import EventBus


def register(app: FastAPI, bus: EventBus) -> None:
    """Register routing_engine routes and event listeners (implemented in Phase 3)."""
    del app, bus
