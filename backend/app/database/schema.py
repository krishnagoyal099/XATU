
"""Graph schema rules, allowlists, and topological validation."""

from __future__ import annotations

from app.core.exceptions import KnowBeforeError
from app.models.enums import EntityType, RelationshipType


class SchemaValidationError(KnowBeforeError):
    """Raised when an operation violates the organizational graph schema."""


# Explicit allowable connections: (Source EntityType, Target EntityType)
ALLOWED_RELATIONSHIPS: dict[RelationshipType, set[tuple[EntityType, EntityType]]] = {
    RelationshipType.OWNS: {
        (EntityType.PERSON, EntityType.PROJECT),
    },
    RelationshipType.KNOWS: {
        (EntityType.PERSON, EntityType.SYSTEM),
        (EntityType.PERSON, EntityType.PROCESS),
    },
    RelationshipType.DEPENDS_ON: {
        (EntityType.PROJECT, EntityType.SYSTEM),
    },
    RelationshipType.USES: {
        (EntityType.PROJECT, EntityType.PROCESS),
    },
    RelationshipType.SERVES: {
        (EntityType.PROJECT, EntityType.CLIENT),
    },
    RelationshipType.DECIDED: {
        (EntityType.PERSON, EntityType.DECISION),
    },
    RelationshipType.AFFECTS: {
        (EntityType.DECISION, EntityType.PROJECT),
        (EntityType.KNOWLEDGE_RISK, EntityType.PERSON),
        (EntityType.KNOWLEDGE_RISK, EntityType.PROJECT),
        (EntityType.KNOWLEDGE_RISK, EntityType.SYSTEM),
        (EntityType.KNOWLEDGE_RISK, EntityType.PROCESS),
        (EntityType.KNOWLEDGE_RISK, EntityType.DECISION),  # new
    },
    RelationshipType.DOCUMENTED_IN: {
        (EntityType.PROCESS, EntityType.DOCUMENT),
    },
    RelationshipType.CONTAINS: {
        (EntityType.DOCUMENT, EntityType.CHUNK),
    },
    RelationshipType.SUPPORTS: {
        (EntityType.CHUNK, EntityType.PERSON),
        (EntityType.CHUNK, EntityType.PROJECT),
        (EntityType.CHUNK, EntityType.SYSTEM),
        (EntityType.CHUNK, EntityType.PROCESS),
        (EntityType.CHUNK, EntityType.DECISION),
    },
    RelationshipType.BACKED_UP_BY: {
        (EntityType.PERSON, EntityType.PERSON),
    },
}


def validate_relationship_topology(
    source_type: EntityType,
    rel_type: RelationshipType,
    target_type: EntityType,
) -> None:
    """Validate that a relationship adheres strictly to the defined schema rules."""
    allowed_pairs = ALLOWED_RELATIONSHIPS.get(rel_type, set())
    if (source_type, target_type) not in allowed_pairs:
        raise SchemaValidationError(
            f"Invalid relationship connection: ({source_type.value})-[:{rel_type.value}]->"
            f"({target_type.value}). Permitted: {sorted(f'({s.value})->({t.value})' for s, t in allowed_pairs)}"
        )
