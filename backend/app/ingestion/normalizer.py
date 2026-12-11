"""Deterministic entity identity generation and name normalization.

To prevent creating duplicate nodes without fuzzy-matching errors:
1. Names are normalized by trimming, collapsing spaces, and lowercasing.
2. Identifiers are generated as deterministic UUIDv5 values rooted in a
   fixed KnowBefore namespace and the canonical tuple (entity_type, normalized_name).
3. If two documents mention 'Rahul Sharma' and 'rahul sharma', they deterministically
   resolve to the same stable UUID.
4. 'Rahul Sharma' (PERSON) and 'Rahul Sharma' (PROJECT) produce distinct UUIDs.
"""

from __future__ import annotations

import re
import uuid
from typing import Sequence

from app.models.enums import EntityType

# Fixed namespace UUID for KnowBefore deterministic identity generation
KNOWBEFORE_NAMESPACE = uuid.UUID("a3b4c5d6-e7f8-4a1b-9c2d-3e4f5a6b7c8d")


def normalize_entity_name(name: str) -> str:
    """Normalize whitespace and casing for canonical identity derivation."""
    if not name or not name.strip():
        raise ValueError("Entity name cannot be empty.")

    # Strip and collapse internal multiple spaces
    cleaned = re.sub(r"\s+", " ", name.strip())
    return cleaned.lower()


def generate_entity_id(entity_type: EntityType | str, name: str) -> str:
    """Generate a stable, deterministic UUIDv5 identifier for an entity."""
    type_str = entity_type.value if isinstance(entity_type, EntityType) else str(entity_type)
    canonical_name = normalize_entity_name(name)
    key = f"{type_str.upper()}:{canonical_name}"
    return str(uuid.uuid5(KNOWBEFORE_NAMESPACE, key))


def generate_relationship_id(
    source_id: str,
    rel_type: str,
    target_id: str,
) -> str:
    """Generate a deterministic UUIDv5 for a relationship connection."""
    key = f"{source_id}->{rel_type.upper()}->{target_id}"
    return str(uuid.uuid5(KNOWBEFORE_NAMESPACE, key))


def resolve_aliases(
    canonical_name: str,
    aliases: Sequence[str] | None = None,
) -> list[str]:
    """Clean and deduplicate entity aliases while excluding the canonical name."""
    if not aliases:
        return []

    canonical_norm = normalize_entity_name(canonical_name)
    seen: set[str] = set()
    cleaned: list[str] = []

    for alias in aliases:
        text = alias.strip()
        if not text:
            continue
        norm = normalize_entity_name(text)
        if norm != canonical_norm and norm not in seen:
            seen.add(norm)
            cleaned.append(text)

    return sorted(cleaned)