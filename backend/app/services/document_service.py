"""Document lifecycle: listing, detail, content, delete."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from app.config import Settings
from app.database.relate_adapter import CypherStatement, RelateAdapter
from app.models.schemas import (
    DocumentContent,
    DocumentDetail,
    DocumentSummary,
    EvidenceItem,
    ExtractedEntityView,
    ExtractedRelationshipView,
)
from app.services.graph_service import EntityNotFoundError

logger = logging.getLogger(__name__)


class DocumentNotFoundError(Exception):
    """Raised when a document ID is not present in the graph."""


class DocumentService:
    def __init__(self, database: RelateAdapter, settings: Settings) -> None:
        self._db = database
        self._settings = settings

    # ------------------------------------------------------------------
    # Listing
    # ------------------------------------------------------------------

    def list_documents(self) -> list[DocumentSummary]:
        rows = self._db.query(
            "MATCH (d:DOCUMENT) "
            "OPTIONAL MATCH (d)-[:CONTAINS]->(c:CHUNK) "
            "RETURN d.id AS id, d.filename AS filename, "
            "       coalesce(d.file_type, '') AS file_type, "
            "       coalesce(d.upload_date, '') AS upload_date, "
            "       count(c) AS chunk_count "
            "ORDER BY upload_date DESC"
        )
        return [
            DocumentSummary(
                document_id=row["id"],
                filename=row.get("filename") or "(unnamed)",
                file_type=row.get("file_type") or "",
                upload_date=row.get("upload_date") or "",
                chunk_count=int(row.get("chunk_count") or 0),
            )
            for row in rows
        ]

    # ------------------------------------------------------------------
    # Detail
    # ------------------------------------------------------------------

    def get_document_detail(self, document_id: str) -> DocumentDetail:
        doc = self._fetch_document_row(document_id)

        entities = self._extracted_entities(document_id)
        relationships = self._extracted_relationships(document_id)
        chunk_count = self._chunk_count(document_id)

        return DocumentDetail(
            document_id=document_id,
            filename=doc.get("filename") or "(unnamed)",
            file_type=doc.get("file_type") or "",
            upload_date=doc.get("upload_date") or "",
            extraction_method=doc.get("extraction_method") or "",
            chunk_count=chunk_count,
            entities=entities,
            relationships=relationships,
        )

    def _fetch_document_row(self, document_id: str) -> dict[str, Any]:
        rows = self._db.query(
            "MATCH (d:DOCUMENT {id: $id}) "
            "RETURN d.id AS id, d.filename AS filename, "
            "       coalesce(d.file_type, '') AS file_type, "
            "       coalesce(d.upload_date, '') AS upload_date, "
            "       coalesce(d.extraction_method, '') AS extraction_method",
            {"id": document_id},
        )
        if not rows:
            raise DocumentNotFoundError(
                f"Document '{document_id}' was not found."
            )
        return rows[0]

    def _extracted_entities(self, document_id: str) -> list[ExtractedEntityView]:
        rows = self._db.query(
            "MATCH (c:CHUNK {document_id: $did})-[:SUPPORTS]->(e) "
            "RETURN DISTINCT e.id AS id, labels(e)[0] AS label, "
            "       e.name AS name, "
            "       coalesce(e.description, '') AS description "
            "ORDER BY label, name",
            {"did": document_id},
        )
        return [
            ExtractedEntityView(
                id=row["id"],
                label=row.get("label") or "UNKNOWN",
                name=row.get("name") or "",
                description=row.get("description") or "",
            )
            for row in rows
        ]

    def _extracted_relationships(
        self, document_id: str
    ) -> list[ExtractedRelationshipView]:
        # Relationships whose evidence JSON references this document id.
        rows = self._db.query(
            "MATCH (s)-[r]->(t) "
            "WHERE r.evidence IS NOT NULL AND r.evidence CONTAINS $did "
            "RETURN s.id AS source_id, s.name AS source_name, "
            "       t.id AS target_id, t.name AS target_name, "
            "       r.id AS rid, type(r) AS type, "
            "       coalesce(r.confidence, 1.0) AS confidence, "
            "       r.evidence AS evidence",
            {"did": document_id},
        )

        collected: list[ExtractedRelationshipView] = []
        for row in rows:
            raw = row.get("evidence") or "[]"
            evidences: list[EvidenceItem] = []
            if isinstance(raw, str):
                try:
                    for entry in json.loads(raw):
                        if entry.get("document_id") == document_id:
                            evidences.append(EvidenceItem(**entry))
                except (json.JSONDecodeError, TypeError, ValueError):
                    pass

            if not evidences:
                continue  # Not actually supported by this document after all.

            collected.append(
                ExtractedRelationshipView(
                    id=row["rid"],
                    source_id=row["source_id"],
                    source_name=row.get("source_name") or "",
                    target_id=row["target_id"],
                    target_name=row.get("target_name") or "",
                    type=row["type"],
                    confidence=float(row.get("confidence") or 1.0),
                    evidence=evidences,
                )
            )
        return collected

    def _chunk_count(self, document_id: str) -> int:
        rows = self._db.query(
            "MATCH (d:DOCUMENT {id: $id})-[:CONTAINS]->(c:CHUNK) "
            "RETURN count(c) AS total",
            {"id": document_id},
        )
        return int(rows[0]["total"]) if rows else 0

    # ------------------------------------------------------------------
    # Content
    # ------------------------------------------------------------------

    def get_document_content(self, document_id: str) -> DocumentContent:
        doc = self._fetch_document_row(document_id)
        chunks = self._db.query(
            "MATCH (d:DOCUMENT {id: $id})-[:CONTAINS]->(c:CHUNK) "
            "RETURN c.text AS text, c.chunk_index AS idx "
            "ORDER BY idx",
            {"id": document_id},
        )
        content = "\n\n".join(
            str(row.get("text") or "") for row in chunks
        )
        return DocumentContent(
            document_id=document_id,
            filename=doc.get("filename") or "(unnamed)",
            content=content,
        )

    # ------------------------------------------------------------------
    # Delete
    # ------------------------------------------------------------------

    def delete_document(self, document_id: str) -> bool:
        """Remove the document, its chunks, and that document's evidence.

        Entities and relationships supported by other documents are preserved.
        Orphan chunk nodes are removed. Orphan entity nodes are intentionally
        left in place — they may have been created by the seed demo, manual
        entry, or another document whose evidence was already pruned.
        """
        try:
            doc = self._fetch_document_row(document_id)
        except DocumentNotFoundError:
            return False

        # 1. Remove this document's evidence entries from any relationship.
        self._prune_relationship_evidence(document_id)

        # 2. Delete SUPPORTS edges from this document's chunks.
        self._db.write_transaction(
            [
                CypherStatement(
                    "MATCH (c:CHUNK {document_id: $did})-[r:SUPPORTS]->() "
                    "DELETE r",
                    {"did": document_id},
                )
            ]
        )

        # 3. Delete CONTAINS edges from the document to its chunks.
        self._db.write_transaction(
            [
                CypherStatement(
                    "MATCH (d:DOCUMENT {id: $did})-[r:CONTAINS]->(:CHUNK) "
                    "DELETE r",
                    {"did": document_id},
                )
            ]
        )

        # 4. Delete CHUNK nodes belonging to this document.
        self._db.write_transaction(
            [
                CypherStatement(
                    "MATCH (c:CHUNK {document_id: $did}) DETACH DELETE c",
                    {"did": document_id},
                )
            ]
        )

        # 5. Delete the DOCUMENT node.
        self._db.write_transaction(
            [
                CypherStatement(
                    "MATCH (d:DOCUMENT {id: $did}) DETACH DELETE d",
                    {"did": document_id},
                )
            ]
        )

        # 6. Remove the original file from disk.
        storage_path = doc.get("storage_path")
        if isinstance(storage_path, str) and storage_path:
            try:
                Path(storage_path).unlink(missing_ok=True)
            except OSError:
                logger.warning(
                    "Could not delete original file at %s", storage_path
                )

        return True

    def _prune_relationship_evidence(self, document_id: str) -> None:
        rows = self._db.query(
            "MATCH (s)-[r]->(t) "
            "WHERE r.evidence IS NOT NULL AND r.evidence CONTAINS $did "
            "RETURN s.id AS source_id, t.id AS target_id, "
            "       r.id AS rid, r.evidence AS evidence",
            {"did": document_id},
        )

        for row in rows:
            raw = row.get("evidence") or "[]"
            if not isinstance(raw, str):
                continue
            try:
                entries = json.loads(raw)
            except json.JSONDecodeError:
                continue
            if not isinstance(entries, list):
                continue

            remaining = [
                entry
                for entry in entries
                if entry.get("document_id") != document_id
            ]

            if len(remaining) == len(entries):
                continue  # Nothing to prune by ID; the CONTAINS hit was incidental.

            if remaining:
                self._db.write_transaction(
                    [
                        CypherStatement(
                            "MATCH (s {id: $s})-[r {id: $rid}]->(t {id: $t}) "
                            "SET r.evidence = $ev",
                            {
                                "s": row["source_id"],
                                "t": row["target_id"],
                                "rid": row["rid"],
                                "ev": json.dumps(remaining),
                            },
                        )
                    ]
                )
            else:
                self._db.write_transaction(
                    [
                        CypherStatement(
                            "MATCH (s {id: $s})-[r {id: $rid}]->(t {id: $t}) "
                            "DELETE r",
                            {
                                "s": row["source_id"],
                                "t": row["target_id"],
                                "rid": row["rid"],
                            },
                        )
                    ]
                )