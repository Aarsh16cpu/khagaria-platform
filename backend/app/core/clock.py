"""Central clock abstraction with an optional demo override."""

from __future__ import annotations

from datetime import date, datetime, timezone
from threading import Lock

_lock = Lock()
_override_dt: datetime | None = None


def now() -> datetime:
    """Return the current UTC datetime, or the demo override when set."""
    with _lock:
        if _override_dt is not None:
            return _override_dt
    return datetime.now(timezone.utc)


def today() -> date:
    """Return the current UTC date, or the demo override date when set."""
    return now().date()


def set_override(target: datetime | date) -> datetime:
    """Override the platform clock (used by coordinator role for demos/tests)."""
    global _override_dt
    if isinstance(target, datetime):
        resolved = target if target.tzinfo is not None else target.replace(tzinfo=timezone.utc)
    else:
        resolved = datetime(target.year, target.month, target.day, 9, 0, tzinfo=timezone.utc)
    with _lock:
        _override_dt = resolved
    return resolved


def clear_override() -> None:
    """Clear the demo clock override and return to real wall time."""
    global _override_dt
    with _lock:
        _override_dt = None


def get_status() -> dict[str, object]:
    """Return clock status for inspection in API/UI."""
    with _lock:
        is_overridden = _override_dt is not None
        current = _override_dt if _override_dt is not None else datetime.now(timezone.utc)
    return {
        "is_overridden": is_overridden,
        "now": current.isoformat(),
        "today": current.date().isoformat(),
    }
