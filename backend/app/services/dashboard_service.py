"""Real aggregates computed from the current Relate graph. No cached counters."""

from __future__ import annotations

from app.database.relate_adapter import RelateAdapter
from app.models.schemas import (
    ConcentrationRow,
    DashboardSummary,
    RiskBucket,
    RiskDistribution,
)

_LABEL_COUNT_QUERIES: dict[str, str] = {
    "people": "MATCH (n:PERSON) RETURN count(n) AS c",
    "projects": "MATCH (n:PROJECT) RETURN count(n) AS c",
    "clients": "MATCH (n:CLIENT) RETURN count(n) AS c",
    "systems": "MATCH (n:SYSTEM) RETURN count(n) AS c",
    "processes": "MATCH (n:PROCESS) RETURN count(n) AS c",
    "decisions": "MATCH (n:DECISION) RETURN count(n) AS c",
    "vendors": "MATCH (n:VENDOR) RETURN count(n) AS c",
    "documents": "MATCH (n:DOCUMENT) RETURN count(n) AS c",
    "risks": "MATCH (n:KNOWLEDGE_RISK) RETURN count(n) AS c",
}


class DashboardService:
    def __init__(self, db: RelateAdapter) -> None:
        self._db = db

    def summary(self) -> DashboardSummary:
        counts: dict[str, int] = {}
        for name, cypher in _LABEL_COUNT_QUERIES.items():
            rows = self._db.query(cypher)
            counts[name] = int(rows[0]["c"]) if rows else 0

        edge_rows = self._db.query(
            "MATCH ()-[r]->() RETURN count(r) AS c"
        )
        counts["relationships"] = int(edge_rows[0]["c"]) if edge_rows else 0

        return DashboardSummary(**counts)

    def risk_distribution(self) -> RiskDistribution:
        severity_rows = self._db.query(
            "MATCH (r:KNOWLEDGE_RISK) "
            "RETURN r.severity AS label, count(r) AS count "
            "ORDER BY label"
        )
        type_rows = self._db.query(
            "MATCH (r:KNOWLEDGE_RISK) "
            "RETURN r.risk_type AS label, count(r) AS count "
            "ORDER BY count DESC, label"
        )
        return RiskDistribution(
            by_severity=[
                RiskBucket(label=r["label"] or "UNKNOWN", count=int(r["count"]))
                for r in severity_rows
            ],
            by_type=[
                RiskBucket(label=r["label"] or "UNKNOWN", count=int(r["count"]))
                for r in type_rows
            ],
        )

    def concentration(self) -> list[ConcentrationRow]:
        rows = self._db.query(
            """
            MATCH (p:PERSON)
            OPTIONAL MATCH (p)-[:KNOWS]->(s:SYSTEM)
            WHERE s.criticality IN ['CRITICAL', 'HIGH']
            WITH p, count(DISTINCT s) AS critical_systems
            OPTIONAL MATCH (p)-[:KNOWS]->(pr:PROCESS)
            WHERE pr.criticality IN ['CRITICAL', 'HIGH']
            WITH p, critical_systems, count(DISTINCT pr) AS critical_processes
            WITH p, critical_systems, critical_processes,
                 critical_systems + critical_processes AS total
            WHERE total > 0
            RETURN p.id AS person_id,
                   p.name AS person_name,
                   critical_systems,
                   critical_processes,
                   total AS total_critical
            ORDER BY total DESC, p.name
            LIMIT 20
            """
        )
        return [
            ConcentrationRow(
                person_id=r["person_id"],
                person_name=r["person_name"],
                critical_systems=int(r["critical_systems"]),
                critical_processes=int(r["critical_processes"]),
                total_critical=int(r["total_critical"]),
            )
            for r in rows
        ]