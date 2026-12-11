"""Seeding, reset, and the add-backup-evidence demo step.

All operations go through GraphService and RiskService — the schema is never
bypassed. Deterministic IDs come from the Phase 3 normalizer.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.core.exceptions import KnowBeforeError
from app.database.relate_adapter import CypherStatement, RelateAdapter
from app.demo import sample_data
from app.models.enums import EntityType, RelationshipType
from app.models.schemas import (
    DemoAddBackupResult,
    DemoResetResult,
    DemoSeedResult,
    EvidenceItem,
)
from app.services.graph_service import GraphService
from app.services.risk_service import RiskService

logger = logging.getLogger(__name__)


class WorkspaceNotReadyError(KnowBeforeError):
    """Raised when a demo operation cannot proceed from the current state."""


def _count_nodes(db: RelateAdapter) -> int:
    rows = db.query("MATCH (n) RETURN count(n) AS c")
    return int(rows[0]["c"]) if rows else 0


def _write_sample_files(uploads_dir: Path, sample_docs_dir: Path) -> list[str]:
    uploads_dir.mkdir(parents=True, exist_ok=True)
    sample_docs_dir.mkdir(parents=True, exist_ok=True)

    written: list[str] = []
    for filename, content in sample_data.SAMPLE_DOCUMENTS.items():
        sample_path = sample_docs_dir / filename
        upload_path = uploads_dir / filename
        sample_path.write_text(content, encoding="utf-8")
        upload_path.write_text(content, encoding="utf-8")
        written.append(filename)
    return written


def seed_demo_workspace(
    db: RelateAdapter,
    uploads_dir: Path,
    sample_docs_dir: Path,
    require_empty: bool = True,
) -> DemoSeedResult:
    existing = _count_nodes(db)
    if require_empty and existing > 0:
        raise WorkspaceNotReadyError(
            f"Workspace is not empty ({existing} node(s) present). "
            "Reset first, or call seed with force=True."
        )

    if not require_empty and existing > 0:
        reset_workspace(db, uploads_dir)

    gs = GraphService(db)
    rs = RiskService(db)

    now = datetime.now(timezone.utc).isoformat()
    written_files = _write_sample_files(uploads_dir, sample_docs_dir)

    # --- People ---------------------------------------------------------
    people_by_name: dict[str, Any] = {}
    for name, role, department in sample_data.PEOPLE:
        people_by_name[name] = gs.create_or_get_entity(
            EntityType.PERSON,
            name=name,
            role=role,
            department=department,
            description=f"{role} in {department} at Northstar Software Solutions.",
        )

    # --- Projects -------------------------------------------------------
    projects_by_name: dict[str, Any] = {}
    for name, status, description in sample_data.PROJECTS:
        projects_by_name[name] = gs.create_or_get_entity(
            EntityType.PROJECT,
            name=name,
            status=status,
            description=description,
        )

    # --- Clients --------------------------------------------------------
    clients_by_name: dict[str, Any] = {}
    for name, description in sample_data.CLIENTS:
        clients_by_name[name] = gs.create_or_get_entity(
            EntityType.CLIENT, name=name, description=description
        )

    # --- Systems --------------------------------------------------------
    systems_by_name: dict[str, Any] = {}
    for name, criticality, description in sample_data.SYSTEMS:
        systems_by_name[name] = gs.create_or_get_entity(
            EntityType.SYSTEM,
            name=name,
            criticality=criticality,
            description=description,
        )

    # --- Processes ------------------------------------------------------
    processes_by_name: dict[str, Any] = {}
    for name, criticality, documented in sample_data.PROCESSES:
        processes_by_name[name] = gs.create_or_get_entity(
            EntityType.PROCESS,
            name=name,
            criticality=criticality,
            documented=documented,
            description=f"Operational process: {name}.",
        )

    # --- Decisions ------------------------------------------------------
    decisions_by_name: dict[str, Any] = {}
    for title, date, description in sample_data.DECISIONS:
        decisions_by_name[title] = gs.create_or_get_entity(
            EntityType.DECISION,
            name=title,
            title=title,
            date=date,
            description=description,
        )

    # --- Vendors --------------------------------------------------------
    for name, description in sample_data.VENDORS:
        gs.create_or_get_entity(EntityType.VENDOR, name=name, description=description)

    # --- Documents and chunks -------------------------------------------
    doc_by_filename: dict[str, Any] = {}
    chunk_by_filename: dict[str, Any] = {}
    for filename, content in sample_data.SAMPLE_DOCUMENTS.items():
        upload_path = uploads_dir / filename
        doc = gs.create_or_get_entity(
            EntityType.DOCUMENT,
            name=filename,
            description=f"Sample document: {filename}",
            filename=filename,
            file_type=filename.rsplit(".", 1)[-1],
            upload_date=now,
            storage_path=str(upload_path),
        )
        doc_by_filename[filename] = doc

        chunk = gs.create_or_get_entity(
            EntityType.CHUNK,
            name=f"{filename} chunk 1",
            description="",
            document_id=doc.id,
            chunk_index=0,
            text=content,
        )
        chunk_by_filename[filename] = chunk

        # Document CONTAINS Chunk
        gs.add_relationship(
            doc.id, RelationshipType.CONTAINS, chunk.id
        )

    # --- Chunk SUPPORTS primary entities (visualization + traceability) --
    chunk_supports = [
        ("payment_migration_notes.md", "Payment Migration", EntityType.PROJECT),
        ("payment_migration_notes.md", "Rahul Sharma", EntityType.PERSON),
        ("payment_migration_notes.md", "Payment API", EntityType.SYSTEM),
        ("deployment_runbook.md", "Deployment Pipeline", EntityType.SYSTEM),
        ("deployment_runbook.md", "Arjun Verma", EntityType.PERSON),
        ("payment_reconciliation.md", "Payment Reconciliation", EntityType.PROCESS),
        ("payment_reconciliation.md", "Rahul Sharma", EntityType.PERSON),
        ("architecture_overview.md", "Payment API", EntityType.SYSTEM),
        ("architecture_overview.md", "PostgreSQL Database", EntityType.SYSTEM),
        ("architecture_overview.md", "Authentication Service", EntityType.SYSTEM),
        ("incident_response.md", "Incident Response", EntityType.PROCESS),
    ]

    def _resolve(name: str, etype: EntityType) -> Any:
        if etype == EntityType.PERSON:
            return people_by_name[name]
        if etype == EntityType.PROJECT:
            return projects_by_name[name]
        if etype == EntityType.SYSTEM:
            return systems_by_name[name]
        if etype == EntityType.PROCESS:
            return processes_by_name[name]
        return None

    for filename, entity_name, etype in chunk_supports:
        entity = _resolve(entity_name, etype)
        if entity is None:
            continue
        gs.add_relationship(
            chunk_by_filename[filename].id,
            RelationshipType.SUPPORTS,
            entity.id,
        )

    # --- Domain relationships with evidence -----------------------------
    by_name_and_type: dict[tuple[str, str], Any] = {}
    for name, node in people_by_name.items():
        by_name_and_type[(name, "PERSON")] = node
    for name, node in projects_by_name.items():
        by_name_and_type[(name, "PROJECT")] = node
    for name, node in clients_by_name.items():
        by_name_and_type[(name, "CLIENT")] = node
    for name, node in systems_by_name.items():
        by_name_and_type[(name, "SYSTEM")] = node
    for name, node in processes_by_name.items():
        by_name_and_type[(name, "PROCESS")] = node
    for name, node in decisions_by_name.items():
        by_name_and_type[(name, "DECISION")] = node

    for (
        src_name, src_type, rel_type, tgt_name, tgt_type,
        evidence_text, doc_filename, chunk_index,
    ) in sample_data.RELATIONSHIPS:
        src = by_name_and_type.get((src_name, src_type))
        tgt = by_name_and_type.get((tgt_name, tgt_type))
        if src is None or tgt is None:
            logger.warning(
                "Skipping relationship %s -%s-> %s: unresolved entity",
                src_name, rel_type, tgt_name,
            )
            continue

        doc = doc_by_filename.get(doc_filename)
        chunk = chunk_by_filename.get(doc_filename)

        evidence = EvidenceItem(
            id=f"ev-{rel_type.lower()}-{src.id[:8]}-{tgt.id[:8]}",
            document_id=doc.id if doc else "",
            document_name=doc_filename,
            chunk_id=chunk.id if chunk else "",
            text=evidence_text,
            confidence=0.95,
        )

        gs.add_relationship(
            src.id,
            RelationshipType(rel_type),
            tgt.id,
            evidence=evidence,
            confidence=0.95,
        )

    # --- DOCUMENTED_IN --------------------------------------------------
    for process_name, doc_filename in sample_data.DOCUMENTED_PROCESSES.items():
        process = processes_by_name[process_name]
        doc = doc_by_filename[doc_filename]
        gs.add_relationship(
            process.id,
            RelationshipType.DOCUMENTED_IN,
            doc.id,
            evidence=EvidenceItem(
                id=f"ev-doc-{process.id[:8]}",
                document_id=doc.id,
                document_name=doc_filename,
                chunk_id=chunk_by_filename[doc_filename].id,
                text=f"'{doc_filename}' contains the canonical procedure for {process_name}.",
                confidence=0.95,
            ),
        )

    # --- Risk detection --------------------------------------------------
    recalc = rs.recalculate()

    # --- Final counts ---------------------------------------------------
    def _count_label(label: EntityType) -> int:
        rows = db.query(
            f"MATCH (n:{label.value}) RETURN count(n) AS c"
        )
        return int(rows[0]["c"]) if rows else 0

    edge_rows = db.query("MATCH ()-[r]->() RETURN count(r) AS c")

    logger.info(
        "Seeded demo workspace: %d nodes, %d relationships, %d risks detected.",
        _count_nodes(db),
        int(edge_rows[0]["c"]) if edge_rows else 0,
        recalc.total_detected,
    )

    return DemoSeedResult(
        seeded=True,
        people=_count_label(EntityType.PERSON),
        projects=_count_label(EntityType.PROJECT),
        clients=_count_label(EntityType.CLIENT),
        systems=_count_label(EntityType.SYSTEM),
        processes=_count_label(EntityType.PROCESS),
        decisions=_count_label(EntityType.DECISION),
        vendors=_count_label(EntityType.VENDOR),
        documents=_count_label(EntityType.DOCUMENT),
        chunks=_count_label(EntityType.CHUNK),
        relationships=int(edge_rows[0]["c"]) if edge_rows else 0,
        risks_detected=recalc.total_detected,
        sample_doc_files=written_files,
    )


def reset_workspace(
    db: RelateAdapter,
    uploads_dir: Path,
) -> DemoResetResult:
    nodes_before = _count_nodes(db)

    if nodes_before > 0:
        db.write_transaction([CypherStatement("MATCH (n) DETACH DELETE n")])

    uploads_deleted = 0
    if uploads_dir.exists():
        for entry in uploads_dir.iterdir():
            if entry.is_file():
                try:
                    entry.unlink()
                    uploads_deleted += 1
                except OSError as exc:
                    logger.warning(
                        "Could not delete upload file %s: %s", entry, exc
                    )

    logger.info(
        "Reset workspace: removed %d nodes and %d upload file(s).",
        nodes_before,
        uploads_deleted,
    )

    return DemoResetResult(
        reset=True,
        nodes_deleted=nodes_before,
        uploads_deleted=uploads_deleted,
    )


def add_backup_evidence(
    db: RelateAdapter,
    uploads_dir: Path,
) -> DemoAddBackupResult:
    """The live demo upgrade: add Karan as a verified backup for Rahul on
    Payment Reconciliation, then recalculate risks to show the risk disappear.
    """
    gs = GraphService(db)
    rs = RiskService(db)

    # --- Verify the workspace is currently seeded ----------------------
    necessary_checks = [
        ("PERSON", "Rahul Sharma"),
        ("PERSON", "Karan Patel"),
        ("PROCESS", "Payment Reconciliation"),
    ]
    ids: dict[tuple[str, str], str] = {}
    for label, name in necessary_checks:
        rows = db.query(
            f"MATCH (n:{label} {{name: $name}}) RETURN n.id AS id",
            {"name": name},
        )
        if not rows:
            raise WorkspaceNotReadyError(
                f"{label} '{name}' not found. Seed the demo workspace first."
            )
        ids[(label, name)] = rows[0]["id"]

    rahul_id = ids[("PERSON", "Rahul Sharma")]
    karan_id = ids[("PERSON", "Karan Patel")]
    recon_id = ids[("PROCESS", "Payment Reconciliation")]

    # --- Write the backup evidence document to disk --------------------
    doc_spec = sample_data.BACKUP_EVIDENCE_DOCUMENT
    uploads_dir.mkdir(parents=True, exist_ok=True)
    doc_path = uploads_dir / doc_spec["filename"]
    doc_path.write_text(doc_spec["content"], encoding="utf-8")

    # --- Create DOCUMENT + CHUNK nodes --------------------------------
    now = datetime.now(timezone.utc).isoformat()
    doc = gs.create_or_get_entity(
        EntityType.DOCUMENT,
        name=doc_spec["filename"],
        description="Backup knowledge-holder evidence.",
        filename=doc_spec["filename"],
        file_type="md",
        upload_date=now,
        storage_path=str(doc_path),
    )
    chunk = gs.create_or_get_entity(
        EntityType.CHUNK,
        name=f"{doc_spec['filename']} chunk 1",
        description="",
        document_id=doc.id,
        chunk_index=0,
        text=doc_spec["content"],
    )
    gs.add_relationship(doc.id, RelationshipType.CONTAINS, chunk.id)

    # --- Chunk supports the participants and the process ---------------
    gs.add_relationship(chunk.id, RelationshipType.SUPPORTS, karan_id)
    gs.add_relationship(chunk.id, RelationshipType.SUPPORTS, rahul_id)
    gs.add_relationship(chunk.id, RelationshipType.SUPPORTS, recon_id)

    # --- Use the ingestion-style evidence item ------------------------
    evidence = EvidenceItem(
        id=f"ev-backup-{karan_id[:8]}-{recon_id[:8]}",
        document_id=doc.id,
        document_name=doc_spec["filename"],
        chunk_id=chunk.id,
        text=doc_spec["evidence_text"],
        confidence=0.95,
    )

    # --- KNOWS: Karan → Payment Reconciliation ------------------------
    knows_edge = gs.add_relationship(
        karan_id,
        RelationshipType.KNOWS,
        recon_id,
        evidence=evidence,
        confidence=0.95,
    )

    # --- BACKED_UP_BY: Rahul → Karan ----------------------------------
    backup_edge = gs.add_relationship(
        rahul_id,
        RelationshipType.BACKED_UP_BY,
        karan_id,
        evidence=EvidenceItem(
            id=f"ev-backed-up-{rahul_id[:8]}-{karan_id[:8]}",
            document_id=doc.id,
            document_name=doc_spec["filename"],
            chunk_id=chunk.id,
            text=(
                f"{doc_spec['backup_person']} is the verified backup "
                f"knowledge holder for {doc_spec['primary_person']} on "
                f"{doc_spec['process']}."
            ),
            confidence=0.95,
        ),
        confidence=0.95,
    )

    # --- Recalculate and observe the risk disappearing ----------------
    before = len(rs.list_risks())
    recalc = rs.recalculate()
    after = len(rs.list_risks())

    logger.info(
        "Add-backup demo: risks %d → %d (removed %d)",
        before,
        after,
        recalc.removed,
    )

    return DemoAddBackupResult(
        added=True,
        document_id=doc.id,
        knows_relationship_id=knows_edge.id,
        backed_up_by_relationship_id=backup_edge.id,
        risks_before=before,
        risks_after=after,
        risks_removed=recalc.removed,
    )