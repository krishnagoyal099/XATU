
"""Organizational knowledge graph operations: CRUD, normalization, traversal."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from app.core.exceptions import DatabaseQueryError, KnowBeforeError
from app.database.queries import (
    CHECK_NODE_EXISTS,
    GET_CONNECTING_EDGES,
    GET_ENTITY_BY_ID,
    GET_ENTITY_INCOMING,
    GET_ENTITY_OUTGOING,
    GET_NODES_BY_TYPE,
    SEARCH_ENTITIES,
    build_node_upsert_query,
    build_relationship_upsert_query,
)
from app.database.relate_adapter import CypherStatement, RelateAdapter
from app.database.schema import validate_relationship_topology
from app.ingestion.normalizer import (
    generate_entity_id,
    generate_relationship_id,
    normalize_entity_name,
    resolve_aliases,
)
from app.models.entities import BaseEntityNode
from app.models.enums import EntityType, RelationshipType
from app.models.schemas import (
    EntityDetail,
    EntitySearchResult,
    EvidenceItem,
    GraphData,
    GraphEdge,
    GraphNode,
)


def _safe_edge_id(row: dict[str, Any], prefix: str = "") -> str:
    """Return the edge's stored id or build a deterministic fallback.

    Some historical relationships (e.g. AFFECTS edges created before the
    persistence fix) may not carry their own `id` property. Fall back to
    a deterministic composite of the topology so React Flow still gets a
    unique key and the endpoint returns successfully.
    """
    raw = row.get("id")
    if raw:
        return str(raw)
    source = str(row.get("source") or row.get("neighbor_id") or "?")
    rel_type = str(row.get("type") or "REL")
    target = str(row.get("target") or row.get("neighbor_id") or "?")
    return f"{prefix}{source}-{rel_type}-{target}"


class EntityNotFoundError(KnowBeforeError):
    """Raised when an entity ID is not present in the graph."""


class GraphService:
    """Service providing graph mutations and queries backed strictly by Relate."""

    def __init__(self, database: RelateAdapter) -> None:
        self._db = database

    def upsert_entity(self, entity: BaseEntityNode) -> GraphNode:
        """Persist or update an entity node with deterministic identity."""
        props = entity.to_properties()
        label = entity.entity_type.value

        # Normalize aliases if entity is a Person
        if hasattr(entity, "aliases"):
            props["aliases"] = resolve_aliases(entity.name, getattr(entity, "aliases", []))

        query = build_node_upsert_query(label, list(props.keys()))
        statement = CypherStatement(query, props)
        self._db.write_transaction([statement])

        return GraphNode(
            id=entity.id,
            label=label,
            name=entity.name,
            description=entity.description,
            properties=props,
        )

    def create_or_get_entity(
        self,
        entity_type: EntityType,
        name: str,
        description: str = "",
        **extra_properties: Any,
    ) -> GraphNode:
        """Create or return an entity using deterministic UUIDv5 identity."""
        normalized_name = normalize_entity_name(name)
        stable_id = generate_entity_id(entity_type, normalized_name)

        props: dict[str, Any] = {
            "id": stable_id,
            "name": name.strip(),
            "description": description.strip(),
        }

        # Flatten extra properties (e.g. role, department, criticality)
        for k, v in extra_properties.items():
            if isinstance(v, (str, int, float, bool)):
                props[k] = v
            elif isinstance(v, list):
                props[k] = [str(x) for x in v]

        query = build_node_upsert_query(entity_type.value, list(props.keys()))
        statement = CypherStatement(query, props)
        self._db.write_transaction([statement])

        return GraphNode(
            id=stable_id,
            label=entity_type.value,
            name=props["name"],
            description=props["description"],
            properties=props,
        )

    def add_relationship(
        self,
        source_id: str,
        rel_type: RelationshipType,
        target_id: str,
        evidence: EvidenceItem | None = None,
        confidence: float = 1.0,
    ) -> GraphEdge:
        """Connect two entities, validating schema topology and appending evidence."""
        # 1. Verify existence & fetch labels
        source_res = self._db.query(CHECK_NODE_EXISTS, {"id": source_id})
        if not source_res:
            raise EntityNotFoundError(f"Source entity '{source_id}' does not exist.")

        target_res = self._db.query(CHECK_NODE_EXISTS, {"id": target_id})
        if not target_res:
            raise EntityNotFoundError(f"Target entity '{target_id}' does not exist.")

        source_label = EntityType(source_res[0]["label"])
        target_label = EntityType(target_res[0]["label"])

        # 2. Strict topology validation
        validate_relationship_topology(source_label, rel_type, target_label)

        # 3. Deterministic relationship ID
        rel_id = generate_relationship_id(source_id, rel_type.value, target_id)

        # 4. Manage multi-document evidence list
        existing_evidence: list[dict[str, Any]] = []
        check_rel = self._db.query(
            f"MATCH (s {{id: $s}})-[r:{rel_type.value} {{id: $id}}]->(t {{id: $t}}) RETURN r.evidence AS evidence",
            {"s": source_id, "id": rel_id, "t": target_id},
        )
        if check_rel and check_rel[0].get("evidence"):
            raw_ev = check_rel[0]["evidence"]
            if isinstance(raw_ev, str) and raw_ev.strip():
                try:
                    existing_evidence = json.loads(raw_ev)
                except Exception:
                    existing_evidence = []

        if evidence is not None:
            ev_dict = evidence.model_dump()
            if not ev_dict.get("created_at"):
                ev_dict["created_at"] = datetime.now(timezone.utc).isoformat()

            # Dedupe on (document_id, chunk_id, text) so the same excerpt
            # from different chunks is preserved with full provenance.
            ev_key = (
                ev_dict.get("document_id"),
                ev_dict.get("chunk_id"),
                ev_dict.get("text"),
            )
            if not any(
                (e.get("document_id"), e.get("chunk_id"), e.get("text")) == ev_key
                for e in existing_evidence
            ):
                existing_evidence.append(ev_dict)

        evidence_json = json.dumps(existing_evidence)
        now_iso = datetime.now(timezone.utc).isoformat()

        # 5. Persist
        query = build_relationship_upsert_query(rel_type.value)
        statement = CypherStatement(
            query,
            {
                "source_id": source_id,
                "target_id": target_id,
                "id": rel_id,
                "confidence": max(0.0, min(1.0, float(confidence))),
                "evidence": evidence_json,
                "updated_at": now_iso,
            },
        )
        self._db.write_transaction([statement])

        parsed_items = [EvidenceItem(**e) for e in existing_evidence]
        return GraphEdge(
            id=rel_id,
            source=source_id,
            target=target_id,
            type=rel_type.value,
            confidence=confidence,
            evidence=parsed_items,
            properties={"updated_at": now_iso},
        )

    def get_graph(
        self,
        node_type: str | None = None,
        search: str | None = None,
        limit: int = 150,
    ) -> GraphData:
        """Fetch nodes and their connecting edges with neighborhood limits."""
        limit = max(1, min(limit, 500))
        label_filter = node_type.upper().strip() if node_type else None

        node_rows = self._db.query(
            GET_NODES_BY_TYPE,
            {"label": label_filter, "limit": limit},
        )

        nodes: list[GraphNode] = []
        node_ids: list[str] = []

        for row in node_rows:
            name = row.get("name", "")
            # Filter in-memory if free-text search is passed
            if search and search.lower() not in name.lower():
                continue

            node_id = row["id"]
            node_ids.append(node_id)
            nodes.append(
                GraphNode(
                    id=node_id,
                    label=row.get("label") or "UNKNOWN",
                    name=name,
                    description=row.get("description", ""),
                    properties=row.get("properties", {}),
                )
            )

        edges: list[GraphEdge] = []
        if node_ids:
            edge_rows = self._db.query(
                GET_CONNECTING_EDGES,
                {"node_ids": node_ids},
            )
            for er in edge_rows:
                raw_ev = er.get("evidence", "[]")
                ev_items: list[EvidenceItem] = []
                if isinstance(raw_ev, str):
                    try:
                        ev_items = [EvidenceItem(**e) for e in json.loads(raw_ev)]
                    except Exception:
                        pass

                edges.append(
                    GraphEdge(
                        id=_safe_edge_id(er),
                        source=str(er["source"]),
                        target=str(er["target"]),
                        type=str(er["type"]),
                        confidence=float(er.get("confidence", 1.0) or 1.0),
                        evidence=ev_items,
                        properties=er.get("properties", {}) or {},
                    )
                )

        return GraphData(
            nodes=nodes,
            edges=edges,
            total_nodes=len(nodes),
            total_edges=len(edges),
        )

    def get_entity_neighborhood(self, entity_id: str) -> EntityDetail:
        """Retrieve full details of an entity and its 1-hop connected subgraph."""
        node_rows = self._db.query(GET_ENTITY_BY_ID, {"id": entity_id})
        if not node_rows:
            raise EntityNotFoundError(f"Entity '{entity_id}' not found.")

        target_row = node_rows[0]
        center_node = GraphNode(
            id=target_row["id"],
            label=target_row.get("label", "UNKNOWN"),
            name=target_row.get("name", ""),
            description=target_row.get("description", ""),
            properties=target_row.get("properties", {}),
        )

        outgoing_rows = self._db.query(GET_ENTITY_OUTGOING, {"id": entity_id})
        incoming_rows = self._db.query(GET_ENTITY_INCOMING, {"id": entity_id})

        outgoing_edges: list[GraphEdge] = []
        incoming_edges: list[GraphEdge] = []
        neighbors_map: dict[str, GraphNode] = {}

        def parse_evidence(raw_ev: Any) -> list[EvidenceItem]:
            if isinstance(raw_ev, str):
                try:
                    return [EvidenceItem(**e) for e in json.loads(raw_ev)]
                except Exception:
                    return []
            return []

        for row in outgoing_rows:
            outgoing_edges.append(
                GraphEdge(
                    id=_safe_edge_id(row, prefix="out:"),
                    source=str(row["source"]),
                    target=str(row["target"]),
                    type=str(row["type"]),
                    confidence=float(row.get("confidence", 1.0) or 1.0),
                    evidence=parse_evidence(row.get("evidence")),
                    properties=row.get("properties", {}) or {},
                )
            )
            nid = row["neighbor_id"]
            if nid not in neighbors_map:
                neighbors_map[nid] = GraphNode(
                    id=nid,
                    label=row.get("neighbor_label") or "UNKNOWN",
                    name=row.get("neighbor_name") or "",
                    description=row.get("neighbor_description") or "",
                    properties=row.get("neighbor_properties", {}) or {},
                )

        for row in incoming_rows:
            incoming_edges.append(
                GraphEdge(
                    id=_safe_edge_id(row, prefix="in:"),
                    source=str(row["source"]),
                    target=str(row["target"]),
                    type=str(row["type"]),
                    confidence=float(row.get("confidence", 1.0) or 1.0),
                    evidence=parse_evidence(row.get("evidence")),
                    properties=row.get("properties", {}) or {},
                )
            )
            nid = row["neighbor_id"]
            if nid not in neighbors_map:
                neighbors_map[nid] = GraphNode(
                    id=nid,
                    label=row.get("neighbor_label") or "UNKNOWN",
                    name=row.get("neighbor_name") or "",
                    description=row.get("neighbor_description") or "",
                    properties=row.get("neighbor_properties", {}) or {},
                )

        return EntityDetail(
            node=center_node,
            incoming_edges=incoming_edges,
            outgoing_edges=outgoing_edges,
            neighbors=list(neighbors_map.values()),
        )

    def search_entities(self, query_str: str, limit: int = 20) -> list[EntitySearchResult]:
        """Search graph entities by partial name match."""
        if not query_str or not query_str.strip():
            return []

        rows = self._db.query(
            SEARCH_ENTITIES,
            {"query": query_str.strip(), "limit": max(1, min(limit, 100))},
        )
        return [
            EntitySearchResult(
                id=r["id"],
                label=r.get("label", "UNKNOWN"),
                name=r.get("name", ""),
                description=r.get("description", ""),
            )
            for r in rows
        ]
