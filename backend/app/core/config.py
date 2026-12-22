"""Environment settings and YAML feature-flag loader."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel, Field

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_DIR.parent

# Load backend/.env if present (never override explicit environment variables).
load_dotenv(BACKEND_DIR / ".env", override=False)


class ModuleFlags(BaseModel):
    assets: bool = False
    integrations: bool = False


class RoutingWeights(BaseModel):
    open_tasks: float = 0.35
    overdue_tasks: float = 0.35
    similar_completed: float = 0.15
    on_time_rate: float = 0.15


class RoutingConfig(BaseModel):
    weights: RoutingWeights = Field(default_factory=RoutingWeights)


class SLAConfig(BaseModel):
    file_pending_days: int = 3
    escalation_days_per_level: int = 2


class PublicConfig(BaseModel):
    show_officer_names: bool = False


class FeaturesConfig(BaseModel):
    features: ModuleFlags = Field(default_factory=ModuleFlags)
    routing: RoutingConfig = Field(default_factory=RoutingConfig)
    sla: SLAConfig = Field(default_factory=SLAConfig)
    public: PublicConfig = Field(default_factory=PublicConfig)


class Settings(BaseModel):
    database_url: str
    secret_key: str
    token_ttl_hours: int
    upload_dir: Path
    cors_origins: list[str]
    features_config_path: Path


def _resolve_path(raw: str, base: Path) -> Path:
    path = Path(raw)
    return path if path.is_absolute() else (base / path).resolve()


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return validated application settings loaded from environment variables."""
    raw_origins = os.getenv("CORS_ORIGINS", "http://localhost:5173")
    origins = [origin.strip() for origin in raw_origins.split(",") if origin.strip()]
    return Settings(
        database_url=os.getenv("DATABASE_URL", "sqlite:///./khagaria.db"),
        secret_key=os.getenv("SECRET_KEY", "dev-only-insecure-secret-change-me"),
        token_ttl_hours=int(os.getenv("TOKEN_TTL_HOURS", "12")),
        upload_dir=_resolve_path(os.getenv("UPLOAD_DIR", "./uploads"), BACKEND_DIR),
        cors_origins=origins,
        features_config_path=_resolve_path(
            os.getenv("FEATURES_CONFIG", str(REPO_ROOT / "config" / "features.yaml")),
            BACKEND_DIR,
        ),
    )


def load_features_config(path: Path | None = None) -> FeaturesConfig:
    """Load and validate config/features.yaml."""
    target = path or get_settings().features_config_path
    if not target.exists():
        return FeaturesConfig()
    raw: Any = yaml.safe_load(target.read_text(encoding="utf-8")) or {}
    return FeaturesConfig.model_validate(raw)


@lru_cache(maxsize=1)
def get_features_config() -> FeaturesConfig:
    """Cached startup feature flags and thresholds."""
    return load_features_config()
