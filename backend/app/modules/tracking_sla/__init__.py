"""Tracking and SLA module (status updates, evidence, flags, escalation)."""

from fastapi import FastAPI

from app.core.event_bus import EventBus
from app.modules.tracking_sla.router import admin_clock_router, tracking_router


def register(app: FastAPI, bus: EventBus) -> None:
    """Register tracking_sla and demo clock routes."""
    del bus
    app.include_router(tracking_router)
    app.include_router(admin_clock_router)
