
"""Orchestration for risk recalculation, listing, retrieval and status updates.

Deterministic recomputation preserves manually set statuses for still-detected
risks. Risks whose underlying condition no longer exists are removed (not marked
resolved automatically — users manage lifecycle via PATCH).
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any

from app.ingestion.normalizer import generate_relationship_id
from app.core.exceptions import KnowBeforeError
from app.database.relate_adapter import CypherStatement, RelateAdapter
from app.models.enums import RiskStatus
from app.models.schemas import (
    RiskDetail,
    RiskRecalculateResult,
    RiskSummary,
)
from app.risks.detector import DetectedRisk, detect_all_risks

logger = logging.getLogger(__name__)


class RiskNotFoundError(KnowBeforeError):
    """Raised when a risk ID does not exist in the graph."""


_LIST_FIELDS_CYPHER = (
    "r.id AS id, r.risk_type AS risk_type, r.severity AS severity,"
    " r.description AS description, r.status AS status,"
    " r.affected_entity_id AS affected_entity_id,"
    " r.affected_entity_name AS affected_entity_name,"
    " r.affected_entity_type AS affected_entity_type,"
    " r.detected_at AS detected_at, r.mitigation AS mitigation,"
    " coalesce(r.completeness, 1.0) AS completeness"
)


class RiskService:
    def __init__(self, db: RelateAdapter) -> None:
        self._db = db

    # --- Read API ---------------------------------------------------------
    def list_risks(
        self,
        severity: str | None = None,
        status: str | None = None,
        risk_type: str | None = None,
    ) -> list[RiskSummary]:
        cypher = "MATCH (r:KNOWLEDGE_RISK)"
        clauses: list[str] = []
        params: dict[str, Any] = {}

        if severity:
            clauses.append("r.severity = $severity")
            params["severity"] = severity.upper()
        if status:
            clauses.append("r.status = $status")
            params["status"] = status.upper()
        if risk_type:
            clauses.append("r.risk_type = $risk_type")
            params["risk_type"] = risk_type.upper()

        if clauses:
            cypher += " WHERE " + " AND ".join(clauses)

        cypher += f" RETURN {_LIST_FIELDS_CYPHER}"
        rows = self._db.query(cypher, params)
        return [self._row_to_summary(row) for row in rows]

    def get_risk(self, risk_id: str) -> RiskDetail:
        rows = self._db.query(
            "MATCH (r:KNOWLEDGE_RISK {id: $id})"
            f" RETURN {_LIST_FIELDS_CYPHER},"
            " r.supporting_relationship_ids AS supporting_relationship_ids,"
            " r.evidence_references AS evidence_references",
            {"id": risk_id},
        )
        if not rows:
            raise RiskNotFoundError(f"Risk '{risk_id}' not found.")

        row = rows[0]
        summary = self._row_to_summary(row)
        return RiskDetail(
            **summary.model_dump(),
            supporting_relationship_ids=self._load_json_list(
                row.get("supporting_relationship_ids")
            ),
            evidence_references=self._load_json_list(row.get("evidence_references")),
        )

    # --- Mutations --------------------------------------------------------
    def recalculate(self) -> RiskRecalculateResult:
        detected = detect_all_risks(self._db)
        detected_ids = {r.risk_id for r in detected}

        existing_rows = self._db.query(
            "MATCH (r:KNOWLEDGE_RISK) RETURN r.id AS id, r.status AS status"
        )
        existing_map = {row["id"]: row.get("status") for row in existing_rows}
        existing_ids = set(existing_map.keys())

        removed = existing_ids - detected_ids
        created = detected_ids - existing_ids
        updated = detected_ids & existing_ids

        if removed:
            self._db.write_transaction(
                [
                    CypherStatement(
                        "MATCH (r:KNOWLEDGE_RISK) WHERE r.id IN $ids DETACH DELETE r",
                        {"ids": list(removed)},
                    )
                ]
            )

        now = datetime.now(timezone.utc).isoformat()
        for risk in detected:
            preserved_status = existing_map.get(
                risk.risk_id, RiskStatus.OPEN.value
            )
            self._persist_risk(risk, preserved_status, now)

        logger.info(
            "Recalculated risks: created=%d updated=%d removed=%d total=%d",
            len(created),
            len(updated),
            len(removed),
            len(detected),
        )

        return RiskRecalculateResult(
            created=len(created),
            updated=len(updated),
            removed=len(removed),
            total_detected=len(detected),
            recalculated_at=now,
        )

    def update_status(self, risk_id: str, new_status: str) -> RiskDetail:
        status_enum = RiskStatus(new_status.upper())

        exists = self._db.query(
            "MATCH (r:KNOWLEDGE_RISK {id: $id}) RETURN r.id AS id",
            {"id": risk_id},
        )
        if not exists:
            raise RiskNotFoundError(f"Risk '{risk_id}' not found.")

        self._db.write_transaction(
            [
                CypherStatement(
                    "MATCH (r:KNOWLEDGE_RISK {id: $id}) SET r.status = $status",
                    {"id": risk_id, "status": status_enum.value},
                )
            ]
        )
        return self.get_risk(risk_id)

    # --- Internal helpers -------------------------------------------------
    def _persist_risk(
        self, risk: DetectedRisk, status: str, detected_at: str
    ) -> None:
        props = {
            "id": risk.risk_id,
            "name": risk.risk_type.value.replace("_", " ").title(),
            "risk_type": risk.risk_type.value,
            "severity": risk.severity.value,
            "description": risk.description,
            "status": status,
            "mitigation": risk.mitigation,
            "completeness": risk.completeness,
            "detected_at": detected_at,
            "affected_entity_id": risk.affected_entity_id,
            "affected_entity_type": risk.affected_entity_type.value,
            "affected_entity_name": risk.affected_entity_name,
            "supporting_relationship_ids": json.dumps(
                risk.supporting_relationship_ids
            ),
            "evidence_references": json.dumps(risk.evidence_references),
        }

        # Deterministic relationship id for the AFFECTS edge — matches the
        # convention used by GraphService.add_relationship so it is written
        # with the same provenance guarantees.
        affects_edge_id = generate_relationship_id(
            risk.risk_id, "AFFECTS", risk.affected_entity_id
        )

        self._db.write_transaction(
            [
                CypherStatement(
                    """
                    MERGE (r:KNOWLEDGE_RISK {id: $id})
                    SET r.name = $name,
                        r.risk_type = $risk_type,
                        r.severity = $severity,
                        r.description = $description,
                        r.status = $status,
                        r.mitigation = $mitigation,
                        r.completeness = $completeness,
                        r.detected_at = $detected_at,
                        r.affected_entity_id = $affected_entity_id,
                        r.affected_entity_type = $affected_entity_type,
                        r.affected_entity_name = $affected_entity_name,
                        r.supporting_relationship_ids = $supporting_relationship_ids,
                        r.evidence_references = $evidence_references
                    """,
                    props,
                ),
                CypherStatement(
                    "MATCH (r:KNOWLEDGE_RISK {id: $id})-[a:AFFECTS]->() DELETE a",
                    {"id": risk.risk_id},
                ),
                CypherStatement(
                    """
                    MATCH (r:KNOWLEDGE_RISK {id: $risk_id})
                    MATCH (e {id: $entity_id})
                    MERGE (r)-[a:AFFECTS]->(e)
                    SET a.id = $edge_id,
                        a.updated_at = $now,
                        a.confidence = 1.0,
                        a.evidence = '[]'
                    """,
                    {
                        "risk_id": risk.risk_id,
                        "entity_id": risk.affected_entity_id,
                        "edge_id": affects_edge_id,
                        "now": detected_at,
                    },
                ),
            ]
        )

    @staticmethod
    def _row_to_summary(row: dict[str, Any]) -> RiskSummary:
        return RiskSummary(
            id=row["id"],
            risk_type=row["risk_type"],
            severity=row["severity"],
            description=row.get("description", ""),
            status=row.get("status", "OPEN"),
            affected_entity_id=row.get("affected_entity_id", ""),
            affected_entity_name=row.get("affected_entity_name", ""),
            affected_entity_type=row.get("affected_entity_type", ""),
            detected_at=row.get("detected_at", ""),
            mitigation=row.get("mitigation", ""),
            completeness=float(row.get("completeness", 1.0)),
        )

    @staticmethod
    def _load_json_list(raw: Any) -> list:
        if isinstance(raw, list):
            return raw
        if isinstance(raw, str) and raw.strip():
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, list):
                    return parsed
            except json.JSONDecodeError:
                return []
        return []
