"""Shared pytest fixtures backed by an isolated temporary SQLite database."""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core import clock
from app.core.db import Base, get_db
from app.main import create_app
from seeds.seed import seed_all


@pytest.fixture()
def db_session(tmp_path: Path) -> Generator[Session, None, None]:
    """Yield a fresh migrated schema session seeded with fictional data."""
    db_path = tmp_path / "test.db"
    engine = create_engine(
        f"sqlite:///{db_path}",
        future=True,
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(
        bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
    )
    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()
    try:
        seed_all(session)
        yield session
    finally:
        clock.clear_override()
        session.close()
        engine.dispose()


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    """FastAPI TestClient wired to the isolated test DB session."""
    app = create_app()

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client


def auth_headers(client: TestClient, officer_id: int) -> dict[str, str]:
    """Log in as a seeded officer and return Authorization headers."""
    resp = client.post("/api/v1/auth/demo-login", json={"officer_id": officer_id})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
