"""Optional integrations module (disabled by default via config/features.yaml)."""

from fastapi import APIRouter, FastAPI

from app.core.event_bus import EventBus

router = APIRouter(prefix="/api/v1/integrations", tags=["integrations"])


@router.get("")
def list_integrations_placeholder() -> dict[str, list[object]]:
    return {"items": []}


def register(app: FastAPI, bus: EventBus) -> None:
    """Register optional integrations routes when feature flag is enabled."""
    del bus
    app.include_router(router)
