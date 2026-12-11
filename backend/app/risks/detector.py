"""Deterministic detection of the five canonical knowledge risk types.

Every detection query is a read-only Cypher statement executed through the
Relate adapter. No LLM is involved. Risks are keyed by a deterministic UUIDv5
derived from (risk_type, affected_entity_id), so recomputation is idempotent.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from typing import Any

from app.database.relate_adapter import RelateAdapter
from app.ingestion.normalizer import KNOWBEFORE_NAMESPACE
from app.models.enums import EntityType, RiskSeverity, RiskType
from app.risks.explanations import build_description, build_mitigation
from app.risks.scoring import (
    RiskContext,
    compute_completeness,
    determine_severity,
)


@dataclass(frozen=True)
class DetectedRisk:
    risk_id: str
    risk_type: RiskType
    severity: RiskSeverity
    affected_entity_id: str
    affected_entity_type: EntityType
    affected_entity_name: str
    description: str
    mitigation: str
    supporting_relationship_ids: list[str]
    evidence_references: list[dict[str, Any]]
    completeness: float


def _generate_risk_id(risk_type: RiskType, entity_id: str) -> str:
    key = f"RISK:{risk_type.value}:{entity_id}"
    return str(uuid.uuid5(KNOWBEFORE_NAMESPACE, key))


def _parse_evidence(raw: Any) -> list[dict[str, Any]]:
    if not raw:
        return []
    if isinstance(raw, list):
        return raw
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                return parsed
        except (json.JSONDecodeError, TypeError):
            pass
    return []


# --- Detection queries -------------------------------------------------------

_QUERY_SYSTEMS_SINGLE_HOLDER = """
MATCH (p:PERSON)-[knows:KNOWS]->(s:SYSTEM)
WITH s, collect(DISTINCT p) AS people, collect(DISTINCT knows) AS rels
WHERE size(people) = 1
WITH s, people[0] AS sole_person, rels[0] AS sole_rel
OPTIONAL MATCH (sole_person)-[:BACKED_UP_BY]->(backup:PERSON)
WITH s, sole_person, sole_rel, collect(DISTINCT backup) AS backups
RETURN s.id AS entity_id,
       s.name AS entity_name,
       coalesce(s.criticality, '') AS criticality,
       sole_person.id AS holder_id,
       sole_person.name AS holder_name,
       sole_rel.id AS relationship_id,
       coalesce(sole_rel.evidence, '') AS evidence,
       [b IN backups WHERE b IS NOT NULL | b.id] AS backup_ids
"""

_QUERY_PROCESSES_SINGLE_HOLDER = """
MATCH (p:PERSON)-[knows:KNOWS]->(pr:PROCESS)
WITH pr, collect(DISTINCT p) AS people, collect(DISTINCT knows) AS rels
WHERE size(people) = 1
WITH pr, people[0] AS sole_person, rels[0] AS sole_rel
OPTIONAL MATCH (sole_person)-[:BACKED_UP_BY]->(backup:PERSON)
WITH pr, sole_person, sole_rel, collect(DISTINCT backup) AS backups
RETURN pr.id AS entity_id,
       pr.name AS entity_name,
       coalesce(pr.criticality, '') AS criticality,
       sole_person.id AS holder_id,
       sole_person.name AS holder_name,
       sole_rel.id AS relationship_id,
       coalesce(sole_rel.evidence, '') AS evidence,
       [b IN backups WHERE b IS NOT NULL | b.id] AS backup_ids
"""

_QUERY_PROJECTS_SINGLE_OWNER = """
MATCH (p:PERSON)-[owns:OWNS]->(proj:PROJECT)
WITH proj, collect(DISTINCT p) AS people, collect(DISTINCT owns) AS rels
WHERE size(people) = 1
WITH proj, people[0] AS sole_owner, rels[0] AS sole_rel
RETURN proj.id AS entity_id,
       proj.name AS entity_name,
       coalesce(proj.status, '') AS status,
       sole_owner.id AS owner_id,
       sole_owner.name AS owner_name,
       sole_rel.id AS relationship_id,
       coalesce(sole_rel.evidence, '') AS evidence
"""

_QUERY_UNDOCUMENTED_PROCESSES = """
MATCH (pr:PROCESS)
OPTIONAL MATCH (pr)-[:DOCUMENTED_IN]->(doc:DOCUMENT)
WITH pr, count(DISTINCT doc) AS doc_count
WHERE doc_count = 0
RETURN pr.id AS entity_id,
       pr.name AS entity_name,
       coalesce(pr.criticality, '') AS criticality
"""

_QUERY_UNSUPPORTED_DECISIONS = """
MATCH (d:DECISION)
OPTIONAL MATCH (c:CHUNK)-[:SUPPORTS]->(d)
WITH d, count(DISTINCT c) AS support_count
WHERE support_count = 0
RETURN d.id AS entity_id,
       coalesce(d.title, d.name) AS entity_name
"""


# --- Detection rules ---------------------------------------------------------

def _detect_single_holder_systems(db: RelateAdapter) -> list[DetectedRisk]:
    """Rules 1 & 4: single known holder, split by criticality & backup presence."""
    risks: list[DetectedRisk] = []
    for row in db.query(_QUERY_SYSTEMS_SINGLE_HOLDER):
        if row.get("backup_ids"):
            continue  # A verified backup prevents this risk (see spec §D).

        crit = (row.get("criticality") or "").upper()
        ctx = RiskContext(
            entity_type=EntityType.SYSTEM,
            criticality=crit or None,
            holder_count=1,
            has_backup=False,
        )

        risk_type = (
            RiskType.CRITICAL_SYSTEM_NO_BACKUP
            if crit == "CRITICAL"
            else RiskType.SINGLE_PERSON_KNOWLEDGE
        )
        severity = determine_severity(risk_type, ctx)
        description = build_description(
            risk_type,
            row["entity_name"],
            "System",
            holder_name=row.get("holder_name"),
        )

        risks.append(
            DetectedRisk(
                risk_id=_generate_risk_id(risk_type, row["entity_id"]),
                risk_type=risk_type,
                severity=severity,
                affected_entity_id=row["entity_id"],
                affected_entity_type=EntityType.SYSTEM,
                affected_entity_name=row["entity_name"],
                description=description,
                mitigation=build_mitigation(risk_type),
                supporting_relationship_ids=[row["relationship_id"]],
                evidence_references=_parse_evidence(row.get("evidence")),
                completeness=compute_completeness(ctx),
            )
        )
    return risks


def _detect_single_holder_processes(db: RelateAdapter) -> list[DetectedRisk]:
    """Rule 1: only one PERSON-KNOWS-> PROCESS."""
    risks: list[DetectedRisk] = []
    for row in db.query(_QUERY_PROCESSES_SINGLE_HOLDER):
        if row.get("backup_ids"):
            continue

        crit = (row.get("criticality") or "").upper()
        ctx = RiskContext(
            entity_type=EntityType.PROCESS,
            criticality=crit or None,
            holder_count=1,
            has_backup=False,
        )
        risk_type = RiskType.SINGLE_PERSON_KNOWLEDGE
        severity = determine_severity(risk_type, ctx)
        description = build_description(
            risk_type,
            row["entity_name"],
            "Process",
            holder_name=row.get("holder_name"),
        )

        risks.append(
            DetectedRisk(
                risk_id=_generate_risk_id(risk_type, row["entity_id"]),
                risk_type=risk_type,
                severity=severity,
                affected_entity_id=row["entity_id"],
                affected_entity_type=EntityType.PROCESS,
                affected_entity_name=row["entity_name"],
                description=description,
                mitigation=build_mitigation(risk_type),
                supporting_relationship_ids=[row["relationship_id"]],
                evidence_references=_parse_evidence(row.get("evidence")),
                completeness=compute_completeness(ctx),
            )
        )
    return risks


def _detect_single_owner_projects(db: RelateAdapter) -> list[DetectedRisk]:
    """Rule 2: PROJECT with exactly one PERSON-OWNS->."""
    risks: list[DetectedRisk] = []
    for row in db.query(_QUERY_PROJECTS_SINGLE_OWNER):
        ctx = RiskContext(
            entity_type=EntityType.PROJECT,
            owner_count=1,
        )
        risk_type = RiskType.SINGLE_OWNER_PROJECT
        severity = determine_severity(risk_type, ctx)
        description = build_description(
            risk_type,
            row["entity_name"],
            "Project",
            holder_name=row.get("owner_name"),
        )

        risks.append(
            DetectedRisk(
                risk_id=_generate_risk_id(risk_type, row["entity_id"]),
                risk_type=risk_type,
                severity=severity,
                affected_entity_id=row["entity_id"],
                affected_entity_type=EntityType.PROJECT,
                affected_entity_name=row["entity_name"],
                description=description,
                mitigation=build_mitigation(risk_type),
                supporting_relationship_ids=[row["relationship_id"]],
                evidence_references=_parse_evidence(row.get("evidence")),
                completeness=compute_completeness(ctx),
            )
        )
    return risks


def _detect_undocumented_processes(db: RelateAdapter) -> list[DetectedRisk]:
    """Rule 3: PROCESS without any PROCESS-DOCUMENTED_IN-> DOCUMENT."""
    risks: list[DetectedRisk] = []
    for row in db.query(_QUERY_UNDOCUMENTED_PROCESSES):
        crit = (row.get("criticality") or "").upper()
        ctx = RiskContext(
            entity_type=EntityType.PROCESS,
            criticality=crit or None,
            has_documentation=False,
        )
        risk_type = RiskType.UNDOCUMENTED_PROCESS
        severity = determine_severity(risk_type, ctx)
        description = build_description(risk_type, row["entity_name"], "Process")

        risks.append(
            DetectedRisk(
                risk_id=_generate_risk_id(risk_type, row["entity_id"]),
                risk_type=risk_type,
                severity=severity,
                affected_entity_id=row["entity_id"],
                affected_entity_type=EntityType.PROCESS,
                affected_entity_name=row["entity_name"],
                description=description,
                mitigation=build_mitigation(risk_type),
                supporting_relationship_ids=[],
                evidence_references=[],
                completeness=compute_completeness(ctx),
            )
        )
    return risks


def _detect_unsupported_decisions(db: RelateAdapter) -> list[DetectedRisk]:
    """Rule 5: DECISION with no incoming CHUNK-SUPPORTS->."""
    risks: list[DetectedRisk] = []
    for row in db.query(_QUERY_UNSUPPORTED_DECISIONS):
        ctx = RiskContext(
            entity_type=EntityType.DECISION,
            has_supporting_evidence=False,
        )
        risk_type = RiskType.UNSUPPORTED_DECISION
        severity = determine_severity(risk_type, ctx)
        description = build_description(risk_type, row["entity_name"], "Decision")

        risks.append(
            DetectedRisk(
                risk_id=_generate_risk_id(risk_type, row["entity_id"]),
                risk_type=risk_type,
                severity=severity,
                affected_entity_id=row["entity_id"],
                affected_entity_type=EntityType.DECISION,
                affected_entity_name=row["entity_name"],
                description=description,
                mitigation=build_mitigation(risk_type),
                supporting_relationship_ids=[],
                evidence_references=[],
                completeness=compute_completeness(ctx),
            )
        )
    return risks


def detect_all_risks(db: RelateAdapter) -> list[DetectedRisk]:
    """Run every rule and return a deterministic, deduplicated result set."""
    all_risks: list[DetectedRisk] = []
    all_risks.extend(_detect_single_holder_systems(db))
    all_risks.extend(_detect_single_holder_processes(db))
    all_risks.extend(_detect_single_owner_projects(db))
    all_risks.extend(_detect_undocumented_processes(db))
    all_risks.extend(_detect_unsupported_decisions(db))

    deduped: dict[str, DetectedRisk] = {}
    for risk in all_risks:
        deduped[risk.risk_id] = risk
    return list(deduped.values())