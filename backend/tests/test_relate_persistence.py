"""Cross-process persistence test using the real Relate engine.

No mocks. No shared connection. No application graph cached in Python.
The writer closes and exits before an independent reader starts.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]

CHILD_PROGRAM = r"""
import json
import sys
from pathlib import Path

from app.database.relate_adapter import CypherStatement, RelateAdapter

store = Path(sys.argv[1])
mode = sys.argv[2]

if mode not in {"write", "read"}:
    raise ValueError("Invalid child mode")

if mode == "read" and not store.is_dir():
    raise RuntimeError("The writer's persistent directory is missing")

person_id = "11111111-1111-4111-8111-111111111111"
system_id = "22222222-2222-4222-8222-222222222222"
relationship_id = "33333333-3333-4333-8333-333333333333"
evidence = "Rahul Sharma maintains the Payment API."

database = RelateAdapter(store)

try:
    database.open()

    if mode == "write":
        database.write_transaction([
            CypherStatement(
                "CREATE (p:PERSON {id: $id, name: $name})",
                {"id": person_id, "name": "Rahul Sharma"},
            ),
            CypherStatement(
                "CREATE (s:SYSTEM {id: $id, name: $name})",
                {"id": system_id, "name": "Payment API"},
            ),
            CypherStatement(
                "MATCH (p:PERSON {id: $person_id}), "
                "(s:SYSTEM {id: $system_id}) "
                "CREATE (p)-[:KNOWS {id: $id, evidence: $evidence}]->(s)",
                {
                    "person_id": person_id,
                    "system_id": system_id,
                    "id": relationship_id,
                    "evidence": evidence,
                },
            ),
        ])

    rows = database.query(
        "MATCH (p:PERSON)-[r:KNOWS]->(s:SYSTEM) "
        "RETURN p.id AS person_id, p.name AS person_name, "
        "r.id AS relationship_id, r.evidence AS evidence, "
        "s.id AS system_id, s.name AS system_name"
    )

    node_count = database.health_check()
    relationship_count = database.query(
        "MATCH ()-[r:KNOWS]->() RETURN count(r) AS total"
    )[0]["total"]

    payload = {
        "mode": mode,
        "rows": rows,
        "node_count": node_count,
        "relationship_count": relationship_count,
    }
finally:
    database.close()

# Printing after close also ensures shutdown succeeded before reporting success.
print(json.dumps(payload))
"""


def run_child(store: Path, mode: str) -> dict:
    environment = os.environ.copy()
    environment["PYTHONUTF8"] = "1"
    existing_path = environment.get("PYTHONPATH", "")
    environment["PYTHONPATH"] = (
        str(BACKEND_DIR)
        + (os.pathsep + existing_path if existing_path else "")
    )

    completed = subprocess.run(
        [sys.executable, "-c", CHILD_PROGRAM, str(store), mode],
        cwd=BACKEND_DIR,
        env=environment,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
        check=False,
    )

    assert completed.returncode == 0, (
        f"{mode} process failed.\n"
        f"STDOUT:\n{completed.stdout}\n"
        f"STDERR:\n{completed.stderr}"
    )

    lines = completed.stdout.strip().splitlines()
    assert lines, f"{mode} process produced no verification result"
    return json.loads(lines[-1])


@pytest.mark.integration
def test_graph_survives_a_process_restart(tmp_path: Path):
    store = tmp_path / "persistent-relate-store"

    writer = run_child(store, "write")

    assert writer["mode"] == "write"
    assert writer["node_count"] == 2
    assert writer["relationship_count"] == 1
    assert store.is_dir()
    assert any(path.is_file() for path in store.rglob("*"))

    # A new process now opens the existing store.
    reader = run_child(store, "read")

    expected_rows = [
        {
            "person_id": "11111111-1111-4111-8111-111111111111",
            "person_name": "Rahul Sharma",
            "relationship_id": "33333333-3333-4333-8333-333333333333",
            "evidence": "Rahul Sharma maintains the Payment API.",
            "system_id": "22222222-2222-4222-8222-222222222222",
            "system_name": "Payment API",
        }
    ]

    assert reader["mode"] == "read"
    assert reader["node_count"] == 2
    assert reader["relationship_count"] == 1
    assert writer["rows"] == expected_rows
    assert reader["rows"] == expected_rows