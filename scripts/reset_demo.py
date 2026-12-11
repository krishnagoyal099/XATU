#!/usr/bin/env python
"""Reset the KnowBefore workspace: wipe graph data and uploaded files.

Usage:
    python scripts/reset_demo.py [--yes]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import Settings  # noqa: E402
from app.database.initialization import initialize_database  # noqa: E402
from app.demo.seed import reset_workspace  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Reset KnowBefore workspace.")
    parser.add_argument("--yes", action="store_true", help="Skip confirmation.")
    args = parser.parse_args()

    if not args.yes:
        reply = input(
            "This deletes ALL graph data and uploaded files. Type 'reset' to continue: "
        ).strip()
        if reply != "reset":
            print("Aborted.")
            return 1

    settings = Settings()
    db = initialize_database(settings)

    try:
        result = reset_workspace(db, settings.upload_dir)
        print(
            f"Reset complete: {result.nodes_deleted} node(s) and "
            f"{result.uploads_deleted} upload file(s) removed."
        )
    finally:
        db.close()

    return 0


if __name__ == "__main__":
    sys.exit(main())