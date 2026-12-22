"""Phase 0 tests: health, feature flags, and optional module gating."""

from fastapi.testclient import TestClient

from app.core.config import FeaturesConfig, ModuleFlags
from app.main import create_app


def test_health_endpoint() -> None:
    client = TestClient(create_app())
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_optional_modules_disabled_by_default() -> None:
    client = TestClient(create_app())
    features_resp = client.get("/api/v1/features")
    assert features_resp.status_code == 200
    body = features_resp.json()
    assert body["modules"] == []
    assert body["public"]["show_officer_names"] is False

    assert client.get("/api/v1/assets").status_code == 404
    assert client.get("/api/v1/integrations").status_code == 404


def test_optional_modules_enabled_via_flag() -> None:
    cfg = FeaturesConfig(features=ModuleFlags(assets=True, integrations=True))
    client = TestClient(create_app(features_override=cfg))
    features_resp = client.get("/api/v1/features")
    assert features_resp.status_code == 200
    assert set(features_resp.json()["modules"]) == {"assets", "integrations"}
    assert client.get("/api/v1/assets").status_code == 200
    assert client.get("/api/v1/integrations").status_code == 200
