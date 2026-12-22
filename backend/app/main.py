"""FastAPI application factory registering enabled domain modules."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.audit import router as audit_router
from app.core.config import FeaturesConfig, get_features_config, get_settings
from app.core.errors import register_exception_handlers
from app.core.event_bus import EventBus
from app.modules import (
    assets,
    integrations,
    org_hierarchy,
    public_portal,
    review_hub,
    routing_engine,
    tracking_sla,
    work_graph,
)


def create_app(features_override: FeaturesConfig | None = None) -> FastAPI:
    """Construct the modular monolith FastAPI application."""
    settings = get_settings()
    features = features_override or get_features_config()

    app = FastAPI(
        title="Khagaria District Work Orchestration Platform",
        version="0.1.0",
        openapi_url="/openapi.json",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_exception_handlers(app)

    bus = EventBus()
    app.state.event_bus = bus
    app.state.features = features

    @app.get("/health", tags=["system"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    enabled_optional: list[str] = []

    @app.get("/api/v1/features", tags=["system"])
    def get_features() -> dict[str, object]:
        return {
            "modules": enabled_optional,
            "public": {
                "show_officer_names": features.public.show_officer_names,
            },
        }

    # Core audit read-only API.
    app.include_router(audit_router)

    # Core modules are always enabled.
    for mod in (
        org_hierarchy,
        work_graph,
        routing_engine,
        tracking_sla,
        review_hub,
        public_portal,
    ):
        mod.register(app, bus)

    # Optional modules register routes only when enabled in config/features.yaml.
    if features.features.assets:
        assets.register(app, bus)
        enabled_optional.append("assets")
    if features.features.integrations:
        integrations.register(app, bus)
        enabled_optional.append("integrations")

    return app


app = create_app()
