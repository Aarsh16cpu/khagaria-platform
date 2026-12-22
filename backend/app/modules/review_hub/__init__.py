"""Review hub module (ranked review list, decisions, review actions)."""

from fastapi import FastAPI

from app.core.event_bus import EventBus
from app.modules.review_hub.router import review_router


def register(app: FastAPI, bus: EventBus) -> None:
    """Register review_hub routes."""
    del bus
    app.include_router(review_router)
