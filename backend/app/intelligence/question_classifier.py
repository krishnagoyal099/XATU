"""Deterministic question understanding: entity resolution + intent classification.

No LLM is used for classification. Every decision is a pure function of the
question text and the entities matched in the graph:

1. Entity mentions are matched against real node names in Relate.
2. Keyword patterns score each supported intent.
3. The winning intent is validated against the entity types it requires; if it
   cannot be satisfied, the question is downgraded to UNSUPPORTED.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal

from app.database.relate_adapter import RelateAdapter
from app.models.enums import EntityType, QuestionIntent

# --- Data model -------------------------------------------------------------

@dataclass(frozen=True)
class EntityMention:
    entity_id: str
    entity_type: EntityType
    name: str
    mention: str  # exact substring that matched in the question


@dataclass(frozen=True)
class ClassifiedQuestion:
    intent: QuestionIntent
    entities: list[EntityMention] = field(default_factory=list)
    confidence: float = 0.0
    method: Literal["deterministic"] = "deterministic"


# --- Configuration ----------------------------------------------------------

_MIN_FIRST_WORD_MATCH = 4  # minimum length of a leading token to match on its own

_INTENT_PATTERNS: dict[QuestionIntent, list[str]] = {
    QuestionIntent.PERSON_DEPENDENCIES: [
        r"what knowledge would we lose",
        r"what would we lose",
        r"what would happen if",
        r"\bif\s+\w+\s+(?:left|leaves|leaving)\b",
        r"impact (?:of|if)",
        r"which projects depend on",
        r"what does \w+ (?:know|own|work on|do|lead)",
        r"who depends on",
        r"person(?:'s)? impact",
        r"bus factor",
    ],
    QuestionIntent.PROJECT_OWNERS: [
        r"who owns",
        r"who is the owner",
        r"who(?:'s| is) responsible for the .* project",
        r"project owner",
    ],
    QuestionIntent.SYSTEM_KNOWLEDGE_HOLDERS: [
        r"which systems have (?:only )?one",
        r"single point of failure",
        r"only one (?:known )?(?:person|holder|expert|engineer)",
        r"systems with (?:a )?single",
    ],
    QuestionIntent.UNDOCUMENTED_PROCESSES: [
        r"(?:which |what )?(?:critical )?processes are (?:not |un)documented",
        r"undocumented (?:critical )?process",
        r"process(?:es)? (?:with|without) no document",
        r"missing documentation",
    ],
    QuestionIntent.DECISION_HISTORY: [
        r"what decisions affected",
        r"decisions (?:about|for|regarding)",
        r"decision history",
        r"why did we (?:decide|choose|migrate)",
    ],
    QuestionIntent.ENTITY_NEIGHBORS: [
        r"show (?:me )?(?:all )?(?:connections|neighbors|neighbours)",
        r"what is connected to",
        r"show (?:all |me )?(?:everything )?(?:connected|related) to",
        r"tell me about",
        r"what is .* connected to",
        r"connections (?:for|of)",
    ],
    QuestionIntent.RISK_SUMMARY: [
        r"(?:what|which) risks affect",
        r"critical risks",
        r"risk summary",
        r"top risks",
        r"knowledge risks",
        r"current risks",
    ],
}

_ENTITY_TYPE_HINT: dict[QuestionIntent, dict[EntityType, int]] = {
    QuestionIntent.PERSON_DEPENDENCIES: {
        EntityType.PERSON: 10,
        EntityType.SYSTEM: -15,
        EntityType.PROJECT: -10,
    },
    QuestionIntent.PROJECT_OWNERS: {
        EntityType.PROJECT: 10,
        EntityType.PERSON: -5,
    },
    QuestionIntent.DECISION_HISTORY: {
        EntityType.PROJECT: 10,
        EntityType.DECISION: -5,
    },
    QuestionIntent.ENTITY_NEIGHBORS: {
        EntityType.PERSON: 5,
        EntityType.PROJECT: 5,
        EntityType.SYSTEM: 5,
        EntityType.PROCESS: 5,
    },
}


# --- Entity resolution ------------------------------------------------------

def resolve_entities(question: str, db: RelateAdapter) -> list[EntityMention]:
    """Match entity mentions in the question against actual graph node names."""
    q_lower = question.lower().strip()
    if not q_lower:
        return []

    rows = db.query(
        """
        MATCH (n)
        WHERE n.name IS NOT NULL AND n.name <> ''
        RETURN n.id AS id, labels(n)[0] AS label, n.name AS name
        """
    )

    matches: list[EntityMention] = []
    seen_ids: set[str] = set()

    for row in rows:
        node_id = row.get("id")
        name = (row.get("name") or "").strip()
        label = row.get("label")

        if not node_id or not name or not label or node_id in seen_ids:
            continue

        try:
            entity_type = EntityType(label)
        except ValueError:
            continue  # skip non-domain labels if present

        name_l = name.lower()
        # 1) Full-name word-boundary match
        full_pattern = r"(?<!\w)" + re.escape(name_l) + r"(?!\w)"
        if re.search(full_pattern, q_lower):
            matches.append(
                EntityMention(
                    entity_id=node_id,
                    entity_type=entity_type,
                    name=name,
                    mention=name,
                )
            )
            seen_ids.add(node_id)
            continue

        # 2) First-word match (only for multi-word entity names)
        tokens = name_l.split()
        if len(tokens) < 2:
            continue
        first = tokens[0]
        if (
            len(first) >= _MIN_FIRST_WORD_MATCH
            and re.search(r"(?<!\w)" + re.escape(first) + r"(?!\w)", q_lower)
        ):
            matches.append(
                EntityMention(
                    entity_id=node_id,
                    entity_type=entity_type,
                    name=name,
                    mention=first,
                )
            )
            seen_ids.add(node_id)

    matches.sort(key=lambda m: -len(m.mention))
    return matches


# --- Classification ---------------------------------------------------------

def _score_intent(
    intent: QuestionIntent,
    question_lower: str,
    entities: list[EntityMention],
) -> int:
    score = 0
    for pattern in _INTENT_PATTERNS.get(intent, []):
        if re.search(pattern, question_lower):
            score += 10
            break

    hints = _ENTITY_TYPE_HINT.get(intent, {})
    if hints and entities:
        present = {e.entity_type for e in entities}
        score += sum(delta for etype, delta in hints.items() if etype in present)

    # Provide a small baseline when the intent only needs "any entity".
    if intent == QuestionIntent.ENTITY_NEIGHBORS and entities and score <= 0:
        score = 3

    return score


def classify_question(
    question: str,
    entities: list[EntityMention],
) -> ClassifiedQuestion:
    q = question.lower().strip()
    if not q:
        return ClassifiedQuestion(intent=QuestionIntent.UNSUPPORTED)

    scores: dict[QuestionIntent, int] = {}
    for intent in _INTENT_PATTERNS:
        score = _score_intent(intent, q, entities)
        if score > 0:
            scores[intent] = score

    if not scores:
        return ClassifiedQuestion(
            intent=QuestionIntent.UNSUPPORTED,
            entities=entities,
            confidence=0.0,
        )

    best_intent = max(scores, key=scores.get)
    best_score = scores[best_intent]
    confidence = min(1.0, best_score / 30.0)

    return ClassifiedQuestion(
        intent=best_intent,
        entities=entities,
        confidence=confidence,
    )


# --- Intent / entity validation --------------------------------------------

_REQUIRED_ENTITY_TYPE: dict[QuestionIntent, EntityType | None] = {
    QuestionIntent.PERSON_DEPENDENCIES: EntityType.PERSON,
    QuestionIntent.PROJECT_OWNERS: EntityType.PROJECT,
    QuestionIntent.DECISION_HISTORY: EntityType.PROJECT,
    QuestionIntent.ENTITY_NEIGHBORS: None,  # any entity is fine
    QuestionIntent.GENERAL_GRAPH_LOOKUP: None,
    QuestionIntent.SYSTEM_KNOWLEDGE_HOLDERS: None,
    QuestionIntent.UNDOCUMENTED_PROCESSES: None,
    QuestionIntent.RISK_SUMMARY: None,
    QuestionIntent.UNSUPPORTED: None,
}


def validate_intent(
    classified: ClassifiedQuestion,
) -> tuple[bool, str | None]:
    """Return (ok, reason). When not ok, the question must be treated as unsupported."""
    required = _REQUIRED_ENTITY_TYPE.get(classified.intent)
    if required is None:
        # Requires at least one entity for neighbor-style intents.
        if classified.intent == QuestionIntent.ENTITY_NEIGHBORS and not classified.entities:
            return False, "No known entity was mentioned in the question."
        return True, None

    matching = [e for e in classified.entities if e.entity_type == required]
    if matching:
        return True, None

    return False, (
        f"The question appears to be about a {required.value.lower()}, "
        f"but no matching {required.value.lower()} was found in the workspace."
    )


def pick_primary_entity(
    intent: QuestionIntent,
    entities: list[EntityMention],
) -> EntityMention | None:
    required = _REQUIRED_ENTITY_TYPE.get(intent)
    if required is not None:
        for e in entities:
            if e.entity_type == required:
                return e
        return None
    return entities[0] if entities else None