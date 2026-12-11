"""Deterministic template answers (default) with optional LLM augmentation.

The template path is fully tested. When LLM_API_KEY is set, we try an
OpenAI-compatible chat completion first; any failure falls back to the
template path and is honestly reported via answer_method="template" plus a note.
"""

from __future__ import annotations

import json
import logging
import os

import httpx

from app.intelligence.query_planner import QueryExecution
from app.models.enums import QuestionIntent

logger = logging.getLogger(__name__)


# --- Template answers -------------------------------------------------------

def _union_names(rows: list[dict], key: str = "name") -> list[str]:
    names: list[str] = []
    for row in rows:
        value = str(row.get(key) or "").strip()
        if value and value not in names:
            names.append(value)
    return names


def _bullet_list(items: list[str]) -> str:
    return "\n".join(f"- {item}" for item in items)


def generate_template_answer(
    intent: QuestionIntent,
    entities,
    execution: QueryExecution,
) -> str:
    sections = {s.category: s.rows for s in execution.sections}

    if intent == QuestionIntent.PERSON_DEPENDENCIES and entities:
        person = entities[0].name
        parts = [
            f"If {person} left the organization, the following areas would be "
            f"affected according to the current graph:"
        ]
        projects = _union_names(sections.get("owned_projects", []))
        systems = _union_names(sections.get("known_systems", []))
        processes = _union_names(sections.get("known_processes", []))
        decisions = _union_names(sections.get("decisions_made", []))

        if projects:
            parts.append("\nProjects they own:\n" + _bullet_list(projects))
        if systems:
            parts.append("\nSystems they know:\n" + _bullet_list(systems))
        if processes:
            parts.append("\nProcesses they know:\n" + _bullet_list(processes))
        if decisions:
            parts.append("\nDecisions they made:\n" + _bullet_list(decisions))

        related_risks = sections.get("related_risks", [])
        if related_risks:
            risk_lines = [
                f"[{r.get('severity', 'UNKNOWN')}] {r.get('affected_entity_name', '')}: "
                f"{r.get('risk_type', '')}"
                for r in related_risks
            ]
            parts.append(
                "\nIdentified risks on those areas:\n" + _bullet_list(risk_lines)
            )
        else:
            parts.append(
                "\nNo risks are currently recorded against the associated entities."
            )

        if not (projects or systems or processes or decisions):
            return f"No identified dependencies were found for {person} in the current graph."

        return "\n".join(parts)

    if intent == QuestionIntent.PROJECT_OWNERS and entities:
        project = entities[0].name
        rows = sections.get("owners", [])
        if not rows:
            return f"No owner is recorded for project '{project}' in the current graph."
        owners = [
            f"{r.get('name', 'Unknown')} ({r.get('role', 'no role recorded')})"
            for r in rows
        ]
        return (
            f"Recorded owner(s) of the project '{project}':\n" + _bullet_list(owners)
        )

    if intent == QuestionIntent.SYSTEM_KNOWLEDGE_HOLDERS:
        rows = sections.get("single_holder_systems", [])
        if not rows:
            return (
                "No systems with zero or one identified knowledge holder were found "
                "in the current graph."
            )
        lines = []
        for r in rows:
            holders = r.get("holder_names") or []
            criticality = r.get("criticality", "UNKNOWN")
            holder_text = (
                ", ".join(holders) if holders else "no identified holder"
            )
            lines.append(
                f"{r.get('name', 'Unnamed system')} ({criticality}) — {holder_text}"
            )
        return (
            f"{len(rows)} system(s) have only one identified knowledge holder:\n"
            + _bullet_list(lines)
            + "\n\nNo backup knowledge holder is identified in available records "
            "for these systems."
        )

    if intent == QuestionIntent.UNDOCUMENTED_PROCESSES:
        rows = sections.get("undocumented_processes", [])
        if not rows:
            return "No undocumented processes were found in the current graph."
        lines = [
            f"{r.get('name', 'Unnamed process')} ({r.get('criticality', 'UNKNOWN')})"
            for r in rows
        ]
        return (
            f"{len(rows)} process(es) have no connected source documentation:\n"
            + _bullet_list(lines)
            + "\n\nNo supporting document is identified in available records."
        )

    if intent == QuestionIntent.DECISION_HISTORY and entities:
        project = entities[0].name
        rows = sections.get("decisions", [])
        if not rows:
            return (
                f"No decisions affecting '{project}' were found in the current graph."
            )
        lines = []
        for r in rows:
            date = r.get("date") or "no date"
            decided_by = r.get("decided_by") or "no identified decider"
            lines.append(
                f"[{date}] {r.get('title', 'Untitled')} — recorded by {decided_by}"
            )
        return (
            f"Decisions affecting '{project}':\n" + _bullet_list(lines)
        )

    if intent in (
        QuestionIntent.ENTITY_NEIGHBORS,
        QuestionIntent.GENERAL_GRAPH_LOOKUP,
    ) and entities:
        entity = entities[0].name
        outgoing = sections.get("outgoing_relationships", [])
        incoming = sections.get("incoming_relationships", [])
        if not outgoing and not incoming:
            return (
                f"No relationships were found for '{entity}' in the current graph."
            )
        parts = [f"'{entity}' is connected to:"]
        if outgoing:
            out_lines = [
                f"→ {r.get('rel_type', '?')} → {r.get('neighbor_name', 'Unknown')} "
                f"({r.get('neighbor_label', 'UNKNOWN')})"
                for r in outgoing
            ]
            parts.append("\nOutgoing:\n" + _bullet_list(out_lines))
        if incoming:
            in_lines = [
                f"← {r.get('rel_type', '?')} ← {r.get('neighbor_name', 'Unknown')} "
                f"({r.get('neighbor_label', 'UNKNOWN')})"
                for r in incoming
            ]
            parts.append("\nIncoming:\n" + _bullet_list(in_lines))
        return "\n".join(parts)

    if intent == QuestionIntent.RISK_SUMMARY:
        rows = sections.get("risks", [])
        if not rows:
            return "No risks are currently recorded in the graph."
        by_severity: dict[str, list[dict]] = {}
        for row in rows:
            by_severity.setdefault(row.get("severity", "UNKNOWN"), []).append(row)

        parts = [f"{len(rows)} risk(s) currently recorded:"]
        for level in ("CRITICAL", "HIGH", "MEDIUM", "LOW", "UNKNOWN"):
            if level not in by_severity:
                continue
            bucket = by_severity[level]
            parts.append(f"\n{level} ({len(bucket)}):")
            for row in bucket:
                target = row.get("affected_entity_name", "")
                rtype = str(row.get("risk_type", "")).replace("_", " ").title()
                parts.append(f"- {rtype} on {target}")
        return "\n".join(parts)

    return (
        "I could not find enough connected information in the current workspace "
        "to answer that reliably."
    )


# --- Optional LLM augmentation ---------------------------------------------

def _build_llm_prompt(
    question: str,
    intent: QuestionIntent,
    execution: QueryExecution,
) -> str:
    serializable = {
        "intent": intent.value,
        "sections": [
            {"category": section.category, "label": section.label, "rows": section.rows}
            for section in execution.sections
        ],
        "notes": execution.notes,
    }
    return (
        "You are an assistant that answers questions about an organizational "
        "knowledge graph. Use ONLY the data provided below. Do not invent "
        "entities, relationships, or evidence. If the data is empty, say so.\n\n"
        f"Question: {question}\n"
        f"Detected intent: {intent.value}\n\n"
        "Graph data (JSON):\n"
        f"{json.dumps(serializable, default=str, indent=2)}\n\n"
        "Write a concise, factual answer in 2-6 sentences. Reference entity "
        "names from the graph data only."
    )


async def try_llm_generate(
    question: str,
    intent: QuestionIntent,
    execution: QueryExecution,
) -> tuple[str | None, str | None]:
    """Return (answer_text, error_reason). If not configured, (None, reason)."""
    api_key = os.getenv("LLM_API_KEY", "").strip()
    if not api_key:
        return None, "LLM_API_KEY is not set."

    model = os.getenv("LLM_MODEL", "gpt-4o-mini").strip() or "gpt-4o-mini"
    base_url = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/")

    payload = {
        "model": model,
        "temperature": 0,
        "messages": [
            {
                "role": "user",
                "content": _build_llm_prompt(question, intent, execution),
            }
        ],
    }

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.post(
                f"{base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )
            response.raise_for_status()
            data = response.json()
    except httpx.HTTPError as exc:
        logger.warning("LLM request failed: %s", exc)
        return None, f"LLM request failed ({type(exc).__name__})."

    try:
        content = data["choices"][0]["message"]["content"].strip()
    except (KeyError, IndexError, AttributeError, TypeError) as exc:
        logger.warning("LLM response shape invalid: %s", exc)
        return None, "LLM response was malformed."

    if not content:
        return None, "LLM returned an empty answer."

    return content, None