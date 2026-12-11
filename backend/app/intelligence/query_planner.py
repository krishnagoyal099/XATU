"""Allowlisted, parameterized query templates per intent.

Every template is a fixed backend-owned string. Callers supply only validated
parameters (entity IDs resolved from the graph). No user text is ever spliced
into Cypher — patterns are matched in Python and entities are identified by ID.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.database.relate_adapter import RelateAdapter
from app.intelligence.question_classifier import EntityMention, pick_primary_entity
from app.models.enums import EntityType, QuestionIntent


@dataclass
class QuerySection:
    category: str
    label: str
    rows: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class QueryExecution:
    intent: QuestionIntent
    sections: list[QuerySection] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    affected_entity_ids: list[str] = field(default_factory=list)


def _rows_empty_ok(rows: list[dict] | None) -> list[dict]:
    return rows or []


# --- Individual intent executors --------------------------------------------

def _execute_person_dependencies(
    db: RelateAdapter, entities: list[EntityMention]
) -> QueryExecution:
    person = pick_primary_entity(QuestionIntent.PERSON_DEPENDENCIES, entities)
    assert person is not None  # guarded by validate_intent upstream

    sections: list[QuerySection] = []
    affected: list[str] = []

    projects = _rows_empty_ok(
        db.query(
            """
            MATCH (p:PERSON {id: $pid})-[r:OWNS]->(proj:PROJECT)
            RETURN proj.id AS id,
                   proj.name AS name,
                   proj.status AS status,
                   r.id AS relationship_id,
                   coalesce(r.evidence, '') AS evidence
            """,
            {"pid": person.entity_id},
        )
    )
    sections.append(QuerySection("owned_projects", "Projects owned", projects))
    affected.extend(p["id"] for p in projects if p.get("id"))

    systems = _rows_empty_ok(
        db.query(
            """
            MATCH (p:PERSON {id: $pid})-[r:KNOWS]->(s:SYSTEM)
            RETURN s.id AS id,
                   s.name AS name,
                   s.criticality AS criticality,
                   r.id AS relationship_id,
                   coalesce(r.evidence, '') AS evidence
            """,
            {"pid": person.entity_id},
        )
    )
    sections.append(QuerySection("known_systems", "Systems known", systems))
    affected.extend(s["id"] for s in systems if s.get("id"))

    processes = _rows_empty_ok(
        db.query(
            """
            MATCH (p:PERSON {id: $pid})-[r:KNOWS]->(pr:PROCESS)
            RETURN pr.id AS id,
                   pr.name AS name,
                   pr.criticality AS criticality,
                   pr.documented AS documented,
                   r.id AS relationship_id,
                   coalesce(r.evidence, '') AS evidence
            """,
            {"pid": person.entity_id},
        )
    )
    sections.append(QuerySection("known_processes", "Processes known", processes))
    affected.extend(p["id"] for p in processes if p.get("id"))

    decisions = _rows_empty_ok(
        db.query(
            """
            MATCH (p:PERSON {id: $pid})-[r:DECIDED]->(d:DECISION)
            RETURN d.id AS id,
                   coalesce(d.title, d.name) AS name,
                   d.date AS date,
                   r.id AS relationship_id,
                   coalesce(r.evidence, '') AS evidence
            """,
            {"pid": person.entity_id},
        )
    )
    sections.append(QuerySection("decisions_made", "Decisions made", decisions))
    affected.extend(d["id"] for d in decisions if d.get("id"))

    if affected:
        risks = _rows_empty_ok(
            db.query(
                """
                MATCH (k:KNOWLEDGE_RISK)-[:AFFECTS]->(e)
                WHERE e.id IN $ids
                RETURN k.id AS id,
                       k.risk_type AS risk_type,
                       k.severity AS severity,
                       k.status AS status,
                       k.description AS description,
                       e.id AS affected_entity_id,
                       e.name AS affected_entity_name
                ORDER BY k.severity
                """,
                {"ids": affected},
            )
        )
        sections.append(QuerySection("related_risks", "Related risks", risks))

    notes: list[str] = []
    if not any(s.rows for s in sections if s.category != "related_risks"):
        notes.append(f"No dependencies found for {person.name} in the current graph.")

    return QueryExecution(
        intent=QuestionIntent.PERSON_DEPENDENCIES,
        sections=sections,
        notes=notes,
        affected_entity_ids=affected,
    )


def _execute_project_owners(
    db: RelateAdapter, entities: list[EntityMention]
) -> QueryExecution:
    project = pick_primary_entity(QuestionIntent.PROJECT_OWNERS, entities)
    assert project is not None

    owners = _rows_empty_ok(
        db.query(
            """
            MATCH (p:PERSON)-[r:OWNS]->(proj:PROJECT {id: $pid})
            RETURN p.id AS id,
                   p.name AS name,
                   p.role AS role,
                   p.department AS department,
                   r.id AS relationship_id,
                   coalesce(r.evidence, '') AS evidence
            """,
            {"pid": project.entity_id},
        )
    )

    notes: list[str] = []
    if not owners:
        notes.append(
            f"No owner has been recorded for project '{project.name}' in the current graph."
        )

    return QueryExecution(
        intent=QuestionIntent.PROJECT_OWNERS,
        sections=[QuerySection("owners", "Project owners", owners)],
        notes=notes,
        affected_entity_ids=[project.entity_id],
    )


def _execute_system_knowledge_holders(db: RelateAdapter) -> QueryExecution:
    rows = _rows_empty_ok(
        db.query(
            """
            MATCH (s:SYSTEM)
            OPTIONAL MATCH (p:PERSON)-[:KNOWS]->(s)
            WITH s, collect(DISTINCT p) AS holders
            WHERE size(holders) <= 1
            RETURN s.id AS id,
                   s.name AS name,
                   s.criticality AS criticality,
                   [h IN holders | h.name] AS holder_names
            ORDER BY s.criticality DESC, s.name
            """
        )
    )

    notes: list[str] = []
    if not rows:
        notes.append(
            "No systems with zero or one identified knowledge holder were found "
            "in the current graph."
        )

    return QueryExecution(
        intent=QuestionIntent.SYSTEM_KNOWLEDGE_HOLDERS,
        sections=[QuerySection("single_holder_systems", "Systems with one holder", rows)],
        notes=notes,
        affected_entity_ids=[r["id"] for r in rows if r.get("id")],
    )


def _execute_undocumented_processes(db: RelateAdapter) -> QueryExecution:
    rows = _rows_empty_ok(
        db.query(
            """
            MATCH (pr:PROCESS)
            OPTIONAL MATCH (pr)-[:DOCUMENTED_IN]->(doc:DOCUMENT)
            WITH pr, count(DISTINCT doc) AS doc_count
            WHERE doc_count = 0
            RETURN pr.id AS id,
                   pr.name AS name,
                   pr.criticality AS criticality
            ORDER BY pr.criticality DESC, pr.name
            """
        )
    )

    notes: list[str] = []
    if not rows:
        notes.append("No undocumented processes were found in the current graph.")

    return QueryExecution(
        intent=QuestionIntent.UNDOCUMENTED_PROCESSES,
        sections=[QuerySection("undocumented_processes", "Undocumented processes", rows)],
        notes=notes,
        affected_entity_ids=[r["id"] for r in rows if r.get("id")],
    )


def _execute_decision_history(
    db: RelateAdapter, entities: list[EntityMention]
) -> QueryExecution:
    project = pick_primary_entity(QuestionIntent.DECISION_HISTORY, entities)
    assert project is not None

    rows = _rows_empty_ok(
        db.query(
            """
            MATCH (d:DECISION)-[r:AFFECTS]->(proj:PROJECT {id: $pid})
            OPTIONAL MATCH (p:PERSON)-[:DECIDED]->(d)
            RETURN d.id AS id,
                   coalesce(d.title, d.name) AS title,
                   d.date AS date,
                   p.name AS decided_by,
                   r.id AS relationship_id,
                   coalesce(r.evidence, '') AS evidence
            ORDER BY d.date
            """,
            {"pid": project.entity_id},
        )
    )

    notes: list[str] = []
    if not rows:
        notes.append(
            f"No decisions affecting '{project.name}' were found in the current graph."
        )

    return QueryExecution(
        intent=QuestionIntent.DECISION_HISTORY,
        sections=[QuerySection("decisions", "Decisions affecting project", rows)],
        notes=notes,
        affected_entity_ids=[project.entity_id, *(r["id"] for r in rows)],
    )


def _execute_entity_neighbors(
    db: RelateAdapter, entities: list[EntityMention]
) -> QueryExecution:
    primary = pick_primary_entity(QuestionIntent.ENTITY_NEIGHBORS, entities)
    if primary is None:
        return QueryExecution(
            intent=QuestionIntent.ENTITY_NEIGHBORS,
            notes=["No known entity was mentioned in the question."],
        )

    outgoing = _rows_empty_ok(
        db.query(
            """
            MATCH (n {id: $eid})-[r]->(m)
            RETURN 'outgoing' AS direction,
                   type(r) AS rel_type,
                   m.id AS neighbor_id,
                   m.name AS neighbor_name,
                   labels(m)[0] AS neighbor_label,
                   r.id AS relationship_id,
                   coalesce(r.evidence, '') AS evidence
            """,
            {"eid": primary.entity_id},
        )
    )
    incoming = _rows_empty_ok(
        db.query(
            """
            MATCH (n {id: $eid})<-[r]-(m)
            RETURN 'incoming' AS direction,
                   type(r) AS rel_type,
                   m.id AS neighbor_id,
                   m.name AS neighbor_name,
                   labels(m)[0] AS neighbor_label,
                   r.id AS relationship_id,
                   coalesce(r.evidence, '') AS evidence
            """,
            {"eid": primary.entity_id},
        )
    )

    sections = [
        QuerySection("outgoing_relationships", "Outgoing relationships", outgoing),
        QuerySection("incoming_relationships", "Incoming relationships", incoming),
    ]

    notes: list[str] = []
    if not outgoing and not incoming:
        notes.append(
            f"No relationships were found for '{primary.name}' in the current graph."
        )

    affected = {primary.entity_id}
    for row in outgoing + incoming:
        if row.get("neighbor_id"):
            affected.add(row["neighbor_id"])

    return QueryExecution(
        intent=QuestionIntent.ENTITY_NEIGHBORS,
        sections=sections,
        notes=notes,
        affected_entity_ids=list(affected),
    )


def _execute_risk_summary(
    db: RelateAdapter, severity_filter: str | None
) -> QueryExecution:
    if severity_filter:
        rows = _rows_empty_ok(
            db.query(
                """
                MATCH (k:KNOWLEDGE_RISK {severity: $sev})
                RETURN k.id AS id,
                       k.risk_type AS risk_type,
                       k.severity AS severity,
                       k.status AS status,
                       k.description AS description,
                       k.affected_entity_name AS affected_entity_name,
                       k.completeness AS completeness
                ORDER BY k.status, k.description
                """,
                {"sev": severity_filter},
            )
        )
    else:
        rows = _rows_empty_ok(
            db.query(
                """
                MATCH (k:KNOWLEDGE_RISK)
                RETURN k.id AS id,
                       k.risk_type AS risk_type,
                       k.severity AS severity,
                       k.status AS status,
                       k.description AS description,
                       k.affected_entity_name AS affected_entity_name,
                       k.completeness AS completeness
                ORDER BY
                    CASE k.severity
                        WHEN 'CRITICAL' THEN 0
                        WHEN 'HIGH' THEN 1
                        WHEN 'MEDIUM' THEN 2
                        WHEN 'LOW' THEN 3
                        ELSE 4
                    END,
                    k.affected_entity_name
                """
            )
        )

    notes: list[str] = []
    if not rows:
        scope = f"{severity_filter} " if severity_filter else ""
        notes.append(f"No {scope}risks are currently recorded.")

    return QueryExecution(
        intent=QuestionIntent.RISK_SUMMARY,
        sections=[QuerySection("risks", "Detected risks", rows)],
        notes=notes,
        affected_entity_ids=[],
    )


# --- Public entrypoint ------------------------------------------------------

def execute_plan(
    db: RelateAdapter,
    intent: QuestionIntent,
    entities: list[EntityMention],
    question_text: str = "",
) -> QueryExecution:
    if intent == QuestionIntent.PERSON_DEPENDENCIES:
        return _execute_person_dependencies(db, entities)
    if intent == QuestionIntent.PROJECT_OWNERS:
        return _execute_project_owners(db, entities)
    if intent == QuestionIntent.SYSTEM_KNOWLEDGE_HOLDERS:
        return _execute_system_knowledge_holders(db)
    if intent == QuestionIntent.UNDOCUMENTED_PROCESSES:
        return _execute_undocumented_processes(db)
    if intent == QuestionIntent.DECISION_HISTORY:
        return _execute_decision_history(db, entities)
    if intent in (QuestionIntent.ENTITY_NEIGHBORS, QuestionIntent.GENERAL_GRAPH_LOOKUP):
        return _execute_entity_neighbors(db, entities)
    if intent == QuestionIntent.RISK_SUMMARY:
        sev = "CRITICAL" if "critical" in question_text.lower() else None
        return _execute_risk_summary(db, sev)

    return QueryExecution(
        intent=intent,
        notes=["This intent does not have an approved query template."],
    )