"""Organization hierarchy module (offices, departments, officers)."""

from fastapi import FastAPI

from app.core.auth import register_user_loader
from app.core.event_bus import EventBus
from app.modules.org_hierarchy import service
from app.modules.org_hierarchy.router import auth_router, org_router


def register(app: FastAPI, bus: EventBus) -> None:
    """Register org_hierarchy routes and hook the officer loader into core auth."""
    del bus
    register_user_loader(service.build_current_user)
    app.include_router(auth_router)
    app.include_router(org_router)
