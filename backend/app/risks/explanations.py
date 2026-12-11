"""Rule-based risk descriptions and mitigation suggestions.

All wording uses "No backup identified in available records" / "No supporting
document is identified". Missing data is never presented as proof of absence.
"""

from __future__ import annotations

from app.models.enums import RiskType


def build_description(
    risk_type: RiskType,
    entity_name: str,
    entity_type_label: str,
    holder_name: str | None = None,
) -> str:
    if risk_type == RiskType.SINGLE_PERSON_KNOWLEDGE:
        holder = holder_name or "one identified holder"
        return (
            f"{entity_type_label} '{entity_name}' is connected to only one "
            f"knowledgeable person ({holder}). No backup knowledge holder is "
            f"identified in available records."
        )

    if risk_type == RiskType.SINGLE_OWNER_PROJECT:
        owner = holder_name or "one identified owner"
        return (
            f"Project '{entity_name}' has only one identified owner ({owner}). "
            f"Ownership concentration creates a continuity risk if that person "
            f"leaves or is unavailable."
        )

    if risk_type == RiskType.UNDOCUMENTED_PROCESS:
        return (
            f"Process '{entity_name}' has no connected source documentation. "
            f"No supporting document is identified in available records."
        )

    if risk_type == RiskType.CRITICAL_SYSTEM_NO_BACKUP:
        holder = holder_name or "one identified holder"
        return (
            f"Critical system '{entity_name}' has only one known knowledge "
            f"holder ({holder}) and no verified backup. The organization "
            f"depends on a single point of knowledge for this system."
        )

    if risk_type == RiskType.UNSUPPORTED_DECISION:
        return (
            f"Decision '{entity_name}' has no source document or supporting "
            f"evidence in available records. Traceability of the decision's "
            f"rationale is missing."
        )

    return f"Risk detected on '{entity_name}'."


def build_mitigation(risk_type: RiskType) -> str:
    if risk_type == RiskType.SINGLE_PERSON_KNOWLEDGE:
        return (
            "Assign a second verified knowledge holder, record the required "
            "knowledge transfer, and link the new holder to the entity."
        )

    if risk_type == RiskType.SINGLE_OWNER_PROJECT:
        return (
            "Establish backup project ownership and document the "
            "responsibility handoff."
        )

    if risk_type == RiskType.UNDOCUMENTED_PROCESS:
        return (
            "Document the process in the knowledge base and link the process "
            "to the corresponding source document."
        )

    if risk_type == RiskType.CRITICAL_SYSTEM_NO_BACKUP:
        return (
            "Identify a second verified knowledge holder for this critical "
            "system and record an explicit backup relationship. Document "
            "system operation details."
        )

    if risk_type == RiskType.UNSUPPORTED_DECISION:
        return (
            "Record the rationale behind the decision, attach source "
            "documents, and link supporting evidence to the decision."
        )

    return "Review the risk and record mitigation."