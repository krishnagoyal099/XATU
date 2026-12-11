"""Evidence extraction from query results."""

from __future__ import annotations

import json
from typing import Any

from app.intelligence.query_planner import QueryExecution
from app.models.schemas import AskEvidenceReference


def _parse_evidence(raw: Any) -> list[dict[str, Any]]:
    if not raw:
        return []
    if isinstance(raw, list):
        return [item for item in raw if isinstance(item, dict)]
    if isinstance(raw, str):
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            return []
        if isinstance(parsed, list):
            return [item for item in parsed if isinstance(item, dict)]
    return []


def collect_evidence(execution: QueryExecution) -> list[AskEvidenceReference]:
    seen: set[tuple[str, str, str]] = set()
    result: list[AskEvidenceReference] = []

    for section in execution.sections:
        for row in section.rows:
            relationship_id = str(row.get("relationship_id", "") or "")
            for item in _parse_evidence(row.get("evidence")):
                text = str(item.get("text", "") or "")
                dedupe_key = (
                    relationship_id,
                    str(item.get("document_id", "")),
                    text[:120],
                )
                if dedupe_key in seen:
                    continue
                seen.add(dedupe_key)

                try:
                    confidence = float(item.get("confidence", 1.0))
                except (TypeError, ValueError):
                    confidence = 1.0

                result.append(
                    AskEvidenceReference(
                        relationship_id=relationship_id,
                        document_id=str(item.get("document_id", "")),
                        document_name=str(item.get("document_name", "")),
                        chunk_id=str(item.get("chunk_id", "")),
                        text=text,
                        confidence=max(0.0, min(1.0, confidence)),
                    )
                )

    return result