"""End-to-end document ingestion orchestration."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from app.config import Settings
from app.ingestion.chunker import chunk_text
from app.ingestion.entity_extractor import (
    LLMExtraction,
    LLMExtractor,
    MentionLinker,
)
from app.ingestion.extractors import ExtractionError, extract_text
from app.ingestion.normalizer import generate_entity_id
from app.ingestion.upload import (
    UploadValidationError,
    deterministic_document_id,
    save_original,
    validate_upload,
)
from app.models.enums import EntityType, RelationshipType
from app.models.schemas import EvidenceItem, ImportReportItem
from app.services.graph_service import EntityNotFoundError, GraphService

logger = logging.getLogger(__name__)

DOCUMENT_LABEL = EntityType.DOCUMENT.value
CHUNK_LABEL = EntityType.CHUNK.value


@dataclass
class _ChunkWork:
    index: int
    text: str
    chunk_id: str
    entities_created: int = 0
    entities_linked: int = 0
    relationships_created: int = 0
    warnings: list[str] = field(default_factory=list)


class IngestionPipeline:
    """Validated, reportable, evidence-aware ingestion pipeline."""

    def __init__(self, settings: Settings, graph: GraphService) -> None:
        self._settings = settings
        self._graph = graph

    def ingest(self, filename: str, content: bytes) -> ImportReportItem:
        document_id = ""
        saved_path: Path | None = None

        try:
            # 1. Validate: extension, size, non-empty.
            safe_filename, extension = validate_upload(filename, content)

            # 2. Duplicate check: same bytes → same deterministic ID.
            document_id = deterministic_document_id(content)
            if self._document_exists(document_id):
                return ImportReportItem(
                    document_id=document_id,
                    filename=safe_filename,
                    status="skipped_duplicate",
                    warnings=["A document with identical content already exists."],
                )

            # 3. Extract text BEFORE we touch the store or disk.
            try:
                extracted = extract_text(safe_filename, content)
            except ExtractionError as exc:
                return ImportReportItem(
                    document_id=document_id,
                    filename=safe_filename,
                    status="failed",
                    error=str(exc),
                )

            # 4. Chunk text. Empty → extraction produced useless content.
            chunks = chunk_text(extracted)
            if not chunks:
                return ImportReportItem(
                    document_id=document_id,
                    filename=safe_filename,
                    status="failed",
                    error="Document contained no usable text chunks.",
                )

            # 5. Persist original file. This is a "point of no return" for
            #    the file on disk. If subsequent store operations fail, the
            #    file remains in uploads/ — a warning, not corruption.
            try:
                saved_path = save_original(
                    self._settings.upload_dir,
                    document_id,
                    extension,
                    content,
                )
            except OSError as exc:
                return ImportReportItem(
                    document_id=document_id,
                    filename=safe_filename,
                    status="failed",
                    error=f"Could not save the original file: {exc}",
                )

            # 6. Create DOCUMENT + CHUNK nodes and CONTAINS edges in one
            #    transaction, so a partially-inserted document cannot occur.
            upload_date = datetime.now(timezone.utc).isoformat()
            chunk_works = self._prepare_chunk_works(
                document_id=document_id, chunks=chunks
            )
            self._persist_document_and_chunks(
                document_id=document_id,
                safe_filename=safe_filename,
                extension=extension,
                upload_date=upload_date,
                storage_path=str(saved_path),
                chunk_works=chunk_works,
            )

            # 7. Knowledge extraction per chunk.
            extractor, method_label, fallback_reason = self._build_extractor()

            total_entities = 0
            total_linked = 0
            total_relationships = 0
            aggregate_warnings: list[str] = []
            if fallback_reason:
                aggregate_warnings.append(fallback_reason)

            for work in chunk_works:
                try:
                    chunk_entities, chunk_linked, chunk_rels, warns = (
                        self._process_chunk(
                            document_id=document_id,
                            document_filename=safe_filename,
                            work=work,
                            extractor=extractor,
                            method_label=method_label,
                            use_llm=(fallback_reason is None),
                        )
                    )
                    work.entities_created = chunk_entities
                    work.entities_linked = chunk_linked
                    work.relationships_created = chunk_rels
                    work.warnings = warns
                    total_entities += chunk_entities
                    total_linked += chunk_linked
                    total_relationships += chunk_rels
                    for warning in warns:
                        aggregate_warnings.append(f"chunk {work.index}: {warning}")
                except Exception as exc:  # noqa: BLE001 — per-chunk isolation
                    logger.exception(
                        "Chunk-level extraction failed for document %s chunk %d",
                        document_id,
                        work.index,
                    )
                    aggregate_warnings.append(
                        f"chunk {work.index}: extraction error: {exc}"
                    )

            # Record the extraction method on the DOCUMENT node for evidence attribution.
            self._annotate_document_method(document_id, method_label)

            return ImportReportItem(
                document_id=document_id,
                filename=safe_filename,
                status="succeeded",
                extracted_entity_count=total_entities,
                linked_entity_count=total_linked,
                extracted_relationship_count=total_relationships,
                chunk_count=len(chunks),
                extraction_method=method_label,
                warnings=aggregate_warnings,
            )

        except UploadValidationError as exc:
            return ImportReportItem(
                document_id=document_id or "",
                filename=filename or "",
                status="failed",
                error=str(exc),
            )
        except Exception as exc:  # noqa: BLE001 — surface in report, never crash the endpoint
            logger.exception("Ingestion failed for '%s'", filename)
            return ImportReportItem(
                document_id=document_id or "",
                filename=filename or "",
                status="failed",
                error=f"Unexpected ingestion error: {exc}",
            )

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _document_exists(self, document_id: str) -> bool:
        rows = self._graph._db.query(
            "MATCH (d:DOCUMENT {id: $id}) RETURN d.id AS id",
            {"id": document_id},
        )
        return bool(rows)

    def _prepare_chunk_works(self, document_id: str, chunks: list[str]) -> list[_ChunkWork]:
        return [
            _ChunkWork(
                index=index,
                text=text,
                chunk_id=generate_entity_id(
                    EntityType.CHUNK, f"{document_id}:{index}"
                ),
            )
            for index, text in enumerate(chunks)
        ]

    def _persist_document_and_chunks(
        self,
        document_id: str,
        safe_filename: str,
        extension: str,
        upload_date: str,
        storage_path: str,
        chunk_works: list[_ChunkWork],
    ) -> None:
        from app.database.relate_adapter import CypherStatement

        statements: list[CypherStatement] = [
            CypherStatement(
                "MERGE (d:DOCUMENT {id: $id}) "
                "SET d.name = $name, d.description = $description, "
                "    d.filename = $filename, d.file_type = $file_type, "
                "    d.upload_date = $upload_date, d.storage_path = $storage_path",
                {
                    "id": document_id,
                    "name": safe_filename,
                    "description": f"Uploaded document {safe_filename}",
                    "filename": safe_filename,
                    "file_type": extension.lstrip("."),
                    "upload_date": upload_date,
                    "storage_path": storage_path,
                },
            )
        ]
        for work in chunk_works:
            statements.append(
                CypherStatement(
                    "MERGE (c:CHUNK {id: $id}) "
                    "SET c.name = $name, c.description = $description, "
                    "    c.document_id = $document_id, "
                    "    c.chunk_index = $chunk_index, c.text = $text",
                    {
                        "id": work.chunk_id,
                        "name": f"chunk {work.index} of {safe_filename}",
                        "description": f"Chunk {work.index}",
                        "document_id": document_id,
                        "chunk_index": work.index,
                        "text": work.text,
                    },
                )
            )
            statements.append(
                CypherStatement(
                    "MATCH (d:DOCUMENT {id: $did}), (c:CHUNK {id: $cid}) "
                    "MERGE (d)-[r:CONTAINS {id: $rid}]->(c)",
                    {
                        "did": document_id,
                        "cid": work.chunk_id,
                        "rid": f"{document_id}-CONTAINS-{work.chunk_id}",
                    },
                )
            )

        self._graph._db.write_transaction(statements)

    def _build_extractor(self):
        """Return (extractor, method_label, fallback_reason_or_none)."""
        if self._settings.llm_configured:
            return (
                LLMExtractor(self._settings),
                f"llm:{self._settings.llm_provider}:{self._settings.llm_model}",
                None,
            )

        known = self._graph._db.query(
            "MATCH (n) WHERE n.name IS NOT NULL AND NOT n:CHUNK AND NOT n:DOCUMENT "
            "RETURN n.id AS id, labels(n)[0] AS label, n.name AS name"
        )
        return (
            MentionLinker(known),
            "fallback:mentions",
            "LLM is not configured. Fallback links mentions of existing entities only; "
            "no new entities or relationships are created.",
        )

    def _process_chunk(
        self,
        document_id: str,
        document_filename: str,
        work: _ChunkWork,
        extractor,
        method_label: str,
        use_llm: bool,
    ) -> tuple[int, int, int, list[str]]:
        warnings: list[str] = []
        entities_created = 0
        entities_linked = 0
        relationships_created = 0

        if use_llm:
            try:
                extraction: LLMExtraction = extractor.extract(work.text)
            except Exception as exc:  # noqa: BLE001 — LLM failure: honest fallback
                warnings.append(
                    f"LLM extraction failed ({exc}); falling back to mention linking."
                )
                known = self._graph._db.query(
                    "MATCH (n) WHERE n.name IS NOT NULL "
                    "AND NOT n:CHUNK AND NOT n:DOCUMENT "
                    "RETURN n.id AS id, labels(n)[0] AS label, n.name AS name"
                )
                linker = MentionLinker(known)
                mentions = linker.find_mentions(work.text)
                linked = self._link_mentions(
                    work, mentions, document_id, document_filename, method_label
                )
                return 0, linked, 0, warnings

            warnings.extend(extraction.warnings)

            # ---- Create entities ----
            name_to_id: dict[str, str] = {}
            for entity in extraction.entities:
                try:
                    node = self._graph.create_or_get_entity(
                        entity_type=EntityType(entity.type),
                        name=entity.name,
                        description=entity.description,
                    )
                    name_to_id[entity.name] = node.id
                    entities_created += 1
                    # Provenance: this chunk supports this entity.
                    self._add_supports_edge(
                        work.chunk_id, node.id, document_id, work.index
                    )
                except Exception as exc:  # noqa: BLE001
                    warnings.append(
                        f"Entity '{entity.name}' could not be persisted: {exc}"
                    )

            # ---- Create relationships ----
            for rel in extraction.relationships:
                source_id = name_to_id.get(rel.source)
                target_id = name_to_id.get(rel.target)
                if not source_id or not target_id:
                    warnings.append(
                        f"Skipped relationship {rel.source}->{rel.target}: "
                        "entity missing from this chunk's extraction."
                    )
                    continue
                try:
                    evidence = EvidenceItem(
                        id=f"ev-{work.chunk_id}-{rel.source}-{rel.type}-{rel.target}",
                        document_id=document_id,
                        document_name=document_filename,
                        chunk_id=work.chunk_id,
                        text=rel.evidence,
                        confidence=rel.confidence,
                        extraction_method=method_label,
                        created_at=datetime.now(timezone.utc).isoformat(),
                    )
                    self._graph.add_relationship(
                        source_id=source_id,
                        rel_type=RelationshipType(rel.type),
                        target_id=target_id,
                        evidence=evidence,
                        confidence=rel.confidence,
                    )
                    relationships_created += 1
                    # Both endpoints also supported by this chunk.
                    self._add_supports_edge(
                        work.chunk_id, source_id, document_id, work.index
                    )
                    self._add_supports_edge(
                        work.chunk_id, target_id, document_id, work.index
                    )
                except EntityNotFoundError as exc:
                    warnings.append(
                        f"Skipped relationship {rel.source}->{rel.target}: {exc}"
                    )
                except Exception as exc:  # noqa: BLE001
                    warnings.append(
                        f"Relationship {rel.source}->{rel.target} failed: {exc}"
                    )

            return entities_created, entities_linked, relationships_created, warnings

        # ---- Fallback path: mention linking only ----
        mentions = extractor.find_mentions(work.text)
        linked = self._link_mentions(
            work, mentions, document_id, document_filename, method_label
        )
        return 0, linked, 0, warnings

    def _link_mentions(
        self,
        work: _ChunkWork,
        mentions: list[dict],
        document_id: str,
        document_filename: str,
        method_label: str,
    ) -> int:
        linked = 0
        for entity in mentions:
            try:
                self._add_supports_edge(
                    work.chunk_id, entity["id"], document_id, work.index
                )
                linked += 1
            except Exception:
                logger.exception(
                    "SUPPORTS edge failed for chunk %s → %s",
                    work.chunk_id,
                    entity.get("id"),
                )
        return linked

    def _add_supports_edge(
        self,
        chunk_id: str,
        entity_id: str,
        document_id: str,
        chunk_index: int,
    ) -> None:
        from app.database.relate_adapter import CypherStatement

        supports_id = f"{chunk_id}-SUPPORTS-{entity_id}"
        self._graph._db.write_transaction(
            [
                CypherStatement(
                    "MATCH (c:CHUNK {id: $cid}), (e {id: $eid}) "
                    "MERGE (c)-[r:SUPPORTS {id: $rid}]->(e) "
                    "SET r.document_id = $doc_id, r.chunk_index = $idx",
                    {
                        "cid": chunk_id,
                        "eid": entity_id,
                        "rid": supports_id,
                        "doc_id": document_id,
                        "idx": chunk_index,
                    },
                )
            ]
        )

    def _annotate_document_method(self, document_id: str, method_label: str) -> None:
        from app.database.relate_adapter import CypherStatement

        self._graph._db.write_transaction(
            [
                CypherStatement(
                    "MATCH (d:DOCUMENT {id: $id}) SET d.extraction_method = $method",
                    {"id": document_id, "method": method_label},
                )
            ]
        )