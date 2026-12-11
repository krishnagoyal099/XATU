"""Real transaction tests and one clearly separated installation-error unit test."""

import pytest

from app.core.exceptions import DatabaseQueryError, DatabaseUnavailableError
from app.database import relate_adapter as adapter_module
from app.database.relate_adapter import CypherStatement, RelateAdapter


@pytest.mark.integration
def test_parameterized_values_and_record_normalization(database: RelateAdapter):
    # If interpolated into Cypher, this value would be dangerous.
    # Here it must round-trip as literal data.
    name = "Rahul '); MATCH (n) DETACH DELETE n; // Sharma"
    entity_id = "11111111-1111-4111-8111-111111111111"

    database.write_transaction(
        [
            CypherStatement(
                "CREATE (p:PERSON {id: $id, name: $name})",
                {"id": entity_id, "name": name},
            )
        ]
    )

    rows = database.query(
        "MATCH (p:PERSON {id: $id}) RETURN p.id AS id, p.name AS name",
        {"id": entity_id},
    )

    assert rows == [{"id": entity_id, "name": name}]
    assert type(rows[0]) is dict
    assert database.health_check() == 1


@pytest.mark.integration
def test_failed_transaction_rolls_back_all_its_statements(database: RelateAdapter):
    database.write_transaction(
        [
            CypherStatement(
                "CREATE (p:PERSON {id: $id})",
                {"id": "already-committed"},
            )
        ]
    )

    with pytest.raises(DatabaseQueryError):
        database.write_transaction(
            [
                CypherStatement(
                    "CREATE (p:PERSON {id: $id})",
                    {"id": "must-be-rolled-back"},
                ),
                CypherStatement("THIS IS NOT VALID CYPHER"),
            ]
        )

    committed = database.query(
        "MATCH (p:PERSON {id: $id}) RETURN count(p) AS total",
        {"id": "already-committed"},
    )
    rolled_back = database.query(
        "MATCH (p:PERSON {id: $id}) RETURN count(p) AS total",
        {"id": "must-be-rolled-back"},
    )

    assert committed == [{"total": 1}]
    assert rolled_back == [{"total": 0}]


@pytest.mark.unit
def test_missing_native_package_has_actionable_error(monkeypatch, settings):
    def missing_module(name: str):
        raise ModuleNotFoundError(f"No module named {name!r}", name=name)

    # Simulates import failure only. This is not an integration success test.
    monkeypatch.setattr(adapter_module, "import_module", missing_module)

    database = RelateAdapter(settings.relate_store_path)
    try:
        with pytest.raises(DatabaseUnavailableError, match="requirements.txt"):
            database.open()
    finally:
        database.close()