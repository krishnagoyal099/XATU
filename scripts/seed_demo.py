#!/usr/bin/env python
"""Seed the Northstar demo workspace from the command line.

Usage:
    python scripts/seed_demo.py [--force]

--force : reset the workspace before seeding (removes ALL graph data and uploads).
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
from app.demo.seed import seed_demo_workspace  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed KnowBefore demo workspace.")
    parser.add_argument(
        "--force",
        action="store_true",
        help="Reset the workspace before seeding.",
    )
    args = parser.parse_args()

    settings = Settings()
    db = initialize_database(settings)

    try:
        result = seed_demo_workspace(
            db,
            settings.upload_dir,
            settings.sample_docs_dir,
            require_empty=not args.force,
        )
        print("Seeded demo workspace:")
        print(f"  people        : {result.people}")
        print(f"  projects      : {result.projects}")
        print(f"  clients       : {result.clients}")
        print(f"  systems       : {result.systems}")
        print(f"  processes     : {result.processes}")
        print(f"  decisions     : {result.decisions}")
        print(f"  vendors       : {result.vendors}")
        print(f"  documents     : {result.documents}")
        print(f"  chunks        : {result.chunks}")
        print(f"  relationships : {result.relationships}")
        print(f"  risks detected: {result.risks_detected}")
        print(f"  sample files  : {', '.join(result.sample_doc_files)}")
    finally:
        db.close()

    return 0


if __name__ == "__main__":
    sys.exit(main())