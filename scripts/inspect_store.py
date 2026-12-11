#!/usr/bin/env python
"""Inspect the persistent Relate graph directory in read-only mode.

Usage:
    python scripts/inspect_store.py [--path data/relate_store]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = PROJECT_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import relate  # noqa: E402
from app.config import Settings  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Inspect the persistent XATU Relate directory store (read-only)."
    )
    parser.add_argument(
        "--path",
        type=Path,
        default=None,
        help="Path to Relate store directory (defaults to RELATE_STORE_PATH / data/relate_store).",
    )
    args = parser.parse_args()

    settings = Settings()
    store_path = (
        args.path.expanduser().resolve()
        if args.path is not None
        else settings.relate_store_path
    )

    if not store_path.is_dir():
        print(f"Relate store directory not found: {store_path}", file=sys.stderr)
        return 1

    print(f"Store path : {store_path}")
    print("Store mode : directory (read-only inspection)")

    files = sorted(p for p in store_path.rglob("*") if p.is_file())
    total_bytes = sum(p.stat().st_size for p in files)
    print(f"Store files: {len(files)} file(s), {total_bytes:,} bytes total")

    conn = relate.connect(str(store_path), read_only=True)
    try:
        node_rows = conn.execute(
            "MATCH (n) RETURN labels(n) AS labels, count(n) AS cnt ORDER BY cnt DESC"
        ).fetchall()
        rel_rows = conn.execute(
            "MATCH ()-[r]->() RETURN type(r) AS rel, count(r) AS cnt ORDER BY cnt DESC"
        ).fetchall()
        risk_rows = conn.execute(
            "MATCH (k:KNOWLEDGE_RISK) "
            "RETURN k.severity AS severity, k.risk_type AS risk_type, "
            "k.affected_entity_name AS entity, k.status AS status "
            "ORDER BY k.severity, k.risk_type"
        ).fetchall()
    finally:
        conn.close()

    total_nodes = sum(int(r["cnt"]) for r in node_rows)
    total_rels = sum(int(r["cnt"]) for r in rel_rows)

    print(f"\nNodes ({total_nodes} total):")
    if not node_rows:
        print("  (empty)")
    for row in node_rows:
        labels = ":".join(row["labels"]) if row["labels"] else "UNLABELED"
        print(f"  {labels:<18} {row['cnt']}")

    print(f"\nRelationships ({total_rels} total):")
    if not rel_rows:
        print("  (empty)")
    for row in rel_rows:
        print(f"  {row['rel']:<18} {row['cnt']}")

    print(f"\nKnowledge Risks ({len(risk_rows)} total):")
    if not risk_rows:
        print("  (none)")
    for row in risk_rows:
        print(
            f"  [{row['severity']:<8}] {row['risk_type']} -> "
            f"{row['entity']} ({row['status']})"
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
