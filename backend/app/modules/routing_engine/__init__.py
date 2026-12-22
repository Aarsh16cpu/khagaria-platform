"""Routing engine module (templates, candidate ranking, explanations)."""

from fastapi import FastAPI

from app.core.event_bus import EventBus
from app.modules.routing_engine.router import proposal_router, routing_router


def register(app: FastAPI, bus: EventBus) -> None:
    """Register routing_engine routes."""
    del bus
    app.include_router(routing_router)
    app.include_router(proposal_router)
