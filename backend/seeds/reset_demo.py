"""One-command demo database, uploads, and clock reset script.

Safety guarantees:
- Refuses to run unless --yes is passed explicitly.
- Refuses to run unless DATABASE_URL points to SQLite or a database name
  containing 'demo' or 'dev' (case-insensitive).

Note: This script deliberately deletes rows from `audit_events` using SQLAlchemy
Core `delete()` (bypassing the ORM before_delete immutability listener). That
bypass exists ONLY inside this demo reset utility and must never be copied into
application code or API endpoints.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from urllib.parse import urlparse

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import delete

from app.core import clock
from app.core.config import get_settings


def is_safe_demo_database_url(database_url: str) -> bool:
    """Allow only SQLite URLs or database names explicitly marked demo/dev."""
    normalized = database_url.strip().lower()
    if normalized.startswith("sqlite"):
        return True
    parsed = urlparse(database_url)
    db_name = (parsed.path or "").lstrip("/").lower()
    return "demo" in db_name or "dev" in db_name


def clear_uploads_dir(upload_dir: Path) -> int:
    """Delete all files inside upload_dir while preserving the directory itself."""
    if not upload_dir.exists():
        upload_dir.mkdir(parents=True, exist_ok=True)
        return 0
    removed = 0
    for entry in upload_dir.iterdir():
        if entry.is_file() or entry.is_symlink():
            entry.unlink()
            removed += 1
    return removed


def reset_demo() -> tuple[dict[str, int], int]:
    """Wipe all application tables, clear uploads/clock, and re-run seed_all()."""
    settings = get_settings()
    if not is_safe_demo_database_url(settings.database_url):
        raise SystemExit(
            f"REFUSED: DATABASE_URL '{settings.database_url}' does not look like a SQLite, "
            "demo, or dev database. Aborting reset."
        )

    # Import DB session and models only after passing the DATABASE_URL safety check.
    from app.core.audit import AuditEvent
    from app.core.db import SessionLocal
    from app.modules.org_hierarchy.models import Department, Office, Officer
    from app.modules.public_portal.models import CitizenReport, PublicWorkSnapshot
    from app.modules.review_hub.models import ReviewAction
    from app.modules.routing_engine.models import TaskTemplate, TemplateTask
    from app.modules.tracking_sla.models import Evidence, FileReference, Flag
    from app.modules.work_graph.models import Task, TaskDependency, Work
    from seeds.seed import seed_all

    # Child-to-parent order so deletes remain FK-safe on both SQLite and PostgreSQL.
    reset_order = (
        CitizenReport,
        PublicWorkSnapshot,
        ReviewAction,
        Flag,
        FileReference,
        Evidence,
        TaskDependency,
        Task,
        Work,
        TemplateTask,
        TaskTemplate,
        Officer,
        Office,
        Department,
        # Demo-only bypass: raw Core DELETE skips AuditEvent ORM before_delete guard.
        AuditEvent,
    )

    with SessionLocal() as db:
        for model in reset_order:
            # Core DELETE intentionally bypasses ORM event listeners for AuditEvent only here.
            db.execute(delete(model.__table__))
        db.commit()

    removed_files = clear_uploads_dir(settings.upload_dir)
    clock.clear_override()

    with SessionLocal() as db:
        counts = seed_all(db)

    return counts, removed_files


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Reset the Khagaria demo database, uploads, and demo clock."
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="Confirm full deletion of all demo rows and uploaded files.",
    )
    args = parser.parse_args(argv)

    if not args.yes:
        print(
            "REFUSED: pass --yes to confirm resetting the demo database and uploads.",
            file=sys.stderr,
        )
        return 2

    counts, removed_files = reset_demo()
    clock_info = clock.get_status()
    print(f"Uploads removed: {removed_files}")
    print(f"Demo clock: {clock_info['today']} (overridden={clock_info['is_overridden']})")
    print(f"Seeded counts: {counts}")
    print(
        "Note: if a backend server is already running with an in-memory clock override, "
        "restart it or click 'Reset to today' in the top bar."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
