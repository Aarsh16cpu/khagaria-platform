"""Swappable prototype auth dependency using HMAC-SHA256 signed demo tokens.

Replace only this module when migrating to real JWT or NIC SSO.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from fastapi import Depends, Header
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.errors import AppError

ROLE_AUTHORITY = "authority"
ROLE_DEPT_HEAD = "dept_head"
ROLE_FIELD_STAFF = "field_staff"
ROLE_COORDINATOR = "coordinator"

VALID_ROLES = (ROLE_AUTHORITY, ROLE_DEPT_HEAD, ROLE_FIELD_STAFF, ROLE_COORDINATOR)


@dataclass(frozen=True)
class CurrentUser:
    id: int
    name: str
    designation: str
    office_id: int
    department_id: int | None
    role: str
    office_name: str
    department_name: str | None


UserLoader = Callable[[Session, int], CurrentUser | None]
_user_loader: UserLoader | None = None


def register_user_loader(loader: UserLoader) -> None:
    """Register the function that resolves an officer_id into CurrentUser."""
    global _user_loader
    _user_loader = loader


def _b64encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64decode(encoded: str) -> bytes:
    padding = "=" * (-len(encoded) % 4)
    return base64.urlsafe_b64decode(encoded + padding)


def _sign(payload_b64: str, secret_key: str) -> str:
    digest = hmac.new(
        secret_key.encode("utf-8"),
        payload_b64.encode("ascii"),
        hashlib.sha256,
    ).digest()
    return _b64encode(digest)


def _wall_now() -> datetime:
    """Real wall-clock UTC time so advancing the demo clock never expires login tokens."""
    return datetime.now(timezone.utc)


def create_demo_token(officer_id: int, ttl_hours: int | None = None) -> tuple[str, int]:
    """Issue a signed demo bearer token and return (token, expires_at_epoch)."""
    settings = get_settings()
    issued_at = _wall_now()
    hours = settings.token_ttl_hours if ttl_hours is None else ttl_hours
    expires_at = issued_at + timedelta(hours=hours)
    payload = {
        "sub": officer_id,
        "iat": int(issued_at.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    payload_b64 = _b64encode(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    signature = _sign(payload_b64, settings.secret_key)
    return f"{payload_b64}.{signature}", int(expires_at.timestamp())


def verify_demo_token(token: str) -> int:
    """Validate token signature and expiration; return officer_id."""
    parts = token.split(".")
    if len(parts) != 2:
        raise AppError(401, "INVALID_TOKEN", "Malformed authentication token.")
    payload_b64, signature = parts
    expected = _sign(payload_b64, get_settings().secret_key)
    if not hmac.compare_digest(signature, expected):
        raise AppError(401, "INVALID_TOKEN", "Invalid authentication token signature.")
    try:
        payload = json.loads(_b64decode(payload_b64).decode("utf-8"))
        officer_id = int(payload["sub"])
        exp = int(payload["exp"])
    except (ValueError, KeyError, json.JSONDecodeError) as exc:
        raise AppError(401, "INVALID_TOKEN", "Unreadable authentication token payload.") from exc

    if int(_wall_now().timestamp()) > exp:
        raise AppError(401, "TOKEN_EXPIRED", "Authentication token has expired.")
    return officer_id


def get_current_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> CurrentUser:
    """FastAPI dependency returning the authenticated officer from Bearer token."""
    if not authorization or not authorization.lower().startswith("bearer "):
        raise AppError(401, "UNAUTHENTICATED", "Bearer token is required.")
    token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise AppError(401, "UNAUTHENTICATED", "Bearer token is empty.")
    officer_id = verify_demo_token(token)
    if _user_loader is None:
        raise AppError(500, "AUTH_NOT_CONFIGURED", "User loader is not registered.")
    user = _user_loader(db, officer_id)
    if user is None:
        raise AppError(401, "USER_NOT_FOUND", "Officer account is missing or inactive.")
    return user


def require_roles(*allowed_roles: str) -> Callable[[CurrentUser], CurrentUser]:
    """Return a dependency enforcing that the caller holds one of allowed_roles."""

    def _checker(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if user.role not in allowed_roles:
            raise AppError(
                403,
                "FORBIDDEN",
                f"Role '{user.role}' is not permitted to perform this action.",
            )
        return user

    return _checker
