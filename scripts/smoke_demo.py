"""Thin runner that resets the demo DB and executes the full demo scenario smoke test."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"


def main() -> int:
    python = sys.executable

    print("1/2 Resetting demo database, uploads, and clock...")
    reset_rc = subprocess.call(
        [python, str(BACKEND_DIR / "seeds" / "reset_demo.py"), "--yes"],
        cwd=str(BACKEND_DIR),
    )
    if reset_rc != 0:
        print(f"FAILED: reset_demo.py exited with status {reset_rc}.", file=sys.stderr)
        return reset_rc

    print("2/2 Running scripted demo scenario smoke test...")
    test_rc = subprocess.call(
        [python, "-m", "pytest", "tests/test_demo_scenario.py", "-v"],
        cwd=str(BACKEND_DIR),
    )
    if test_rc != 0:
        print(f"FAILED: test_demo_scenario.py exited with status {test_rc}.", file=sys.stderr)
        return test_rc

    print("OK: Full demo smoke test passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
