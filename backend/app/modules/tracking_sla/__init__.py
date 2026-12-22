"""Tracking and SLA module (status updates, evidence, flags, escalation)."""

from fastapi import FastAPI

from app.core.event_bus import EventBus


def register(app: FastAPI, bus: EventBus) -> None:
    """Register tracking_sla routes and event listeners (implemented in Phase 4)."""
    del app, bus
