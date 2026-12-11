"""Parameterized Cypher statement templates."""

HEALTH_QUERY = """
MATCH (n)
RETURN count(n) AS node_count
"""

# Check node existence by id
CHECK_NODE_EXISTS = """
MATCH (n {id: $id})
RETURN n.id AS id, labels(n)[0] AS label
"""

# Dynamic template builders for node creation/updating
def build_node_upsert_query(label: str, properties: list[str]) -> str:
    """Build a parameterized MERGE query for a specific validated label."""
    set_clauses = ", ".join(f"n.{prop} = ${prop}" for prop in properties if prop != "id")
    if set_clauses:
        return f"""
        MERGE (n:{label} {{id: $id}})
        SET {set_clauses}
        RETURN n.id AS id
        """
    return f"""
    MERGE (n:{label} {{id: $id}})
    RETURN n.id AS id
    """


def build_relationship_upsert_query(rel_type: str) -> str:
    """Build a parameterized MATCH ... MERGE query for an allowlisted relationship type."""
    return f"""
    MATCH (source {{id: $source_id}})
    MATCH (target {{id: $target_id}})
    MERGE (source)-[r:{rel_type} {{id: $id}}]->(target)
    SET r.confidence = $confidence,
        r.evidence = $evidence,
        r.updated_at = $updated_at
    RETURN r.id AS id
    """


# Graph Retrieval Queries
GET_NODES_BY_TYPE = """
MATCH (n)
WHERE $label IS NULL OR $label = '' OR $label IN labels(n)
RETURN n.id AS id,
       labels(n)[0] AS label,
       n.name AS name,
       coalesce(n.description, '') AS description,
       properties(n) AS properties
LIMIT $limit
"""

GET_CONNECTING_EDGES = """
MATCH (s)-[r]->(t)
WHERE s.id IN $node_ids AND t.id IN $node_ids
RETURN r.id AS id,
       s.id AS source,
       t.id AS target,
       type(r) AS type,
       coalesce(r.confidence, 1.0) AS confidence,
       coalesce(r.evidence, '[]') AS evidence,
       properties(r) AS properties
"""

GET_ENTITY_BY_ID = """
MATCH (n {id: $id})
RETURN n.id AS id,
       labels(n)[0] AS label,
       n.name AS name,
       coalesce(n.description, '') AS description,
       properties(n) AS properties
"""

GET_ENTITY_OUTGOING = """
MATCH (s {id: $id})-[r]->(t)
RETURN r.id AS id,
       s.id AS source,
       t.id AS target,
       type(r) AS type,
       coalesce(r.confidence, 1.0) AS confidence,
       coalesce(r.evidence, '[]') AS evidence,
       properties(r) AS properties,
       t.id AS neighbor_id,
       labels(t)[0] AS neighbor_label,
       t.name AS neighbor_name,
       coalesce(t.description, '') AS neighbor_description,
       properties(t) AS neighbor_properties
"""

GET_ENTITY_INCOMING = """
MATCH (s)-[r]->(t {id: $id})
RETURN r.id AS id,
       s.id AS source,
       t.id AS target,
       type(r) AS type,
       coalesce(r.confidence, 1.0) AS confidence,
       coalesce(r.evidence, '[]') AS evidence,
       properties(r) AS properties,
       s.id AS neighbor_id,
       labels(s)[0] AS neighbor_label,
       s.name AS neighbor_name,
       coalesce(s.description, '') AS neighbor_description,
       properties(s) AS neighbor_properties
"""

SEARCH_ENTITIES = """
MATCH (n)
WHERE toLower(n.name) CONTAINS toLower($query)
RETURN n.id AS id,
       labels(n)[0] AS label,
       n.name AS name,
       coalesce(n.description, '') AS description
LIMIT $limit
"""