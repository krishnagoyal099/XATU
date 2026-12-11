"""Deterministic severity and completeness scoring.

No AI involvement. Severity rules are transcribed from the spec:
- CRITICAL : critical system or process with one known holder + no verified backup
- HIGH     : critical process or project with one known owner or holder
- MEDIUM   : process lacks connected documentation, or decision lacks evidence
- LOW      : non-critical entity lacks metadata / documentation
"""

from __future__ import annotations

from dataclasses import dataclass

from app.models.enums import EntityType, RiskSeverity, RiskType


@dataclass(frozen=True)
class RiskContext:
    entity_type: EntityType
    criticality: str | None = None
    holder_count: int = 0
    owner_count: int = 0
    has_backup: bool = False
    has_documentation: bool = False
    has_supporting_evidence: bool = False


def determine_severity(risk_type: RiskType, ctx: RiskContext) -> RiskSeverity:
    crit = (ctx.criticality or "").upper()

    if risk_type == RiskType.CRITICAL_SYSTEM_NO_BACKUP:
        return RiskSeverity.CRITICAL

    if risk_type == RiskType.SINGLE_PERSON_KNOWLEDGE:
        if crit == "CRITICAL":
            return RiskSeverity.CRITICAL
        if crit == "HIGH":
            return RiskSeverity.HIGH
        return RiskSeverity.MEDIUM

    if risk_type == RiskType.SINGLE_OWNER_PROJECT:
        return RiskSeverity.HIGH

    if risk_type == RiskType.UNDOCUMENTED_PROCESS:
        if crit in ("CRITICAL", "HIGH"):
            return RiskSeverity.MEDIUM
        return RiskSeverity.LOW

    if risk_type == RiskType.UNSUPPORTED_DECISION:
        return RiskSeverity.MEDIUM

    return RiskSeverity.MEDIUM


def compute_completeness(ctx: RiskContext) -> float:
    """Evidence completeness indicator (0.0-1.0). Missing metadata lowers confidence."""
    score = 1.0
    if not ctx.criticality:
        score -= 0.15
    if ctx.holder_count == 0 and ctx.owner_count == 0:
        score -= 0.25
    return max(0.0, min(1.0, score))