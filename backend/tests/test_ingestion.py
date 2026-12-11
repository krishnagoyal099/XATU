"""Real integration tests for the ingestion pipeline (no LLM required)."""

from __future__ import annotations

import io

import pytest
from fastapi.testclient import TestClient

from app.ingestion.chunker import chunk_text
from app.ingestion.extractors import ExtractionError, extract_text
from app.ingestion.normalizer import generate_entity_id
from app.models.enums import EntityType
from app.services.document_service import DocumentNotFoundError, DocumentService
from app.services.graph_service import GraphService


# ---------------------------------------------------------------- extractors

def test_extract_txt_preserves_paragraphs():
    raw = b"Hello world.\r\n\r\nSecond paragraph.\r\n\r\n\r\nThird."
    text = extract_text("notes.txt", raw)
    assert "Hello world." in text
    assert "Second paragraph." in text
    assert "Third." in text
    # Excessive whitespace collapsed to a paragraph boundary.
    assert "\n\n\n" not in text


def test_extract_markdown():
    text = extract_text(
        "doc.md",
        b"# Title\n\nSome body text.\n\n- item a\n- item b\n",
    )
    assert "# Title" in text
    assert "item a" in text


def test_extract_csv():
    csv_bytes = b"name,role\nRahul,Engineer\nPriya,Manager\n"
    text = extract_text("team.csv", csv_bytes)
    assert "name | role" in text
    assert "Rahul | Engineer" in text
    assert "Priya | Manager" in text


def test_extract_json():
    text = extract_text(
        "config.json",
        b'{"service": "Payment API", "owner": "Rahul"}',
    )
    assert '"service": "Payment API"' in text
    assert '"owner": "Rahul"' in text


def test_empty_document_rejected():
    with pytest.raises(ExtractionError, match="No extractable text"):
        extract_text("empty.txt", b"   \n\n   \n")


# ---------------------------------------------------------------- chunker

def test_chunk_text_respects_size_and_overlap():
    unit = "This is a paragraph with some reasonable length for the test. "
    text = "\n\n".join([unit.strip() for _ in range(20)])

    chunks = chunk_text(text, chunk_size=300, overlap=50)
    assert len(chunks) > 1
    for chunk in chunks:
        assert len(chunk) <= 300 + 50  # Some slack for overlap junction.


def test_chunk_preserves_paragraph_boundaries_when_possible():
    text = (
        "Paragraph A is short and unique.\n\n"
        "Paragraph B is also short and unique.\n\n"
        "Paragraph C closes with a distinct token zzz."
    )
    chunks = chunk_text(text, chunk_size=80, overlap=10)
    joined = "\n".join(chunks)
    for phrase in ("Paragraph A", "Paragraph B", "Paragraph C"):
        assert phrase in joined


# ---------------------------------------------------------------- pipeline

def _seed_system(database, name: str, criticality: str = "HIGH"):
    service = GraphService(database)
    return service.create_or_get_entity(
        entity_type=EntityType.SYSTEM,
        name=name,
        description=f"{name} subsystem",
        criticality=criticality,
    )


@pytest.mark.integration
def test_upload_rejects_invalid_type(client: TestClient):
    response = client.post(
        "/api/documents/upload",
        files={"files": ("malware.exe", b"\x00\x01\x02", "application/octet-stream")},
    )
    assert response.status_code == 200  # The endpoint returns per-file reports.
    report = response.json()[0]
    assert report["status"] == "failed"
    assert "not allowed" in report["error"].lower()


@pytest.mark.integration
def test_upload_rejects_empty_file(client: TestClient):
    response = client.post(
        "/api/documents/upload",
        files={"files": ("empty.txt", b"", "text/plain")},
    )
    report = response.json()[0]
    assert report["status"] == "failed"
    assert "empty" in (report["error"] or "").lower()


@pytest.mark.integration
def test_upload_rejects_oversized_file(client: TestClient):
    oversize = b"x" * (10 * 1024 * 1024 + 1)
    response = client.post(
        "/api/documents/upload",
        files={"files": ("huge.txt", oversize, "text/plain")},
    )
    report = response.json()[0]
    assert report["status"] == "failed"
    assert "10 MB" in (report["error"] or "") or "exceeds" in (report["error"] or "").lower()


@pytest.mark.integration
def test_upload_and_fallback_extraction_reports_are_honest(client: TestClient):
    """Without LLM, ingestion must not claim AI extraction occurred."""
    # Seed a single entity so the fallback has something to link to.
    database = client.app.state.database
    _seed_system(database, "Payment API")

    body = (
        b"Our on-call runbook for Payment API.\n\n"
        b"Escalation path: ping the platform team.\n"
    )
    response = client.post(
        "/api/documents/upload",
        files={"files": ("runbook.txt", body, "text/plain")},
    )
    assert response.status_code == 200
    report = response.json()[0]

    assert report["status"] == "succeeded"
    assert report["extraction_method"] == "fallback:mentions"
    assert report["chunk_count"] >= 1
    assert report["extracted_entity_count"] == 0  # Fallback did not fabricate entities.
    assert report["linked_entity_count"] >= 1     # Linked the pre-existing system.
    assert report["extracted_relationship_count"] == 0
    assert any("LLM is not configured" in w for w in report["warnings"])


@pytest.mark.integration
def test_document_listing_and_detail(client: TestClient):
    database = client.app.state.database
    _seed_system(database, "Payment API")

    response = client.post(
        "/api/documents/upload",
        files={
            "files": (
                "architecture.md",
                b"# Architecture\n\nPayment API is a critical service.\n",
                "text/markdown",
            )
        },
    )
    assert response.status_code == 200
    doc_id = response.json()[0]["document_id"]

    listing = client.get("/api/documents")
    assert listing.status_code == 200
    names = [item["filename"] for item in listing.json()]
    assert "architecture.md" in names

    detail = client.get(f"/api/documents/{doc_id}")
    assert detail.status_code == 200
    body = detail.json()
    assert body["filename"] == "architecture.md"
    assert body["extraction_method"] == "fallback:mentions"
    entity_names = {e["name"] for e in body["entities"]}
    assert "Payment API" in entity_names

    content = client.get(f"/api/documents/{doc_id}/content")
    assert content.status_code == 200
    assert "Payment API" in content.json()["content"]


@pytest.mark.integration
def test_duplicate_upload_reports_skipped_duplicate(client: TestClient):
    body = b"Some bytes for dedupe.\n"
    first = client.post(
        "/api/documents/upload",
        files={"files": ("first.txt", body, "text/plain")},
    )
    assert first.json()[0]["status"] == "succeeded"

    second = client.post(
        "/api/documents/upload",
        files={"files": ("first-copy.txt", body, "text/plain")},
    )
    assert second.status_code == 200
    report = second.json()[0]
    assert report["status"] == "skipped_duplicate"


@pytest.mark.integration
def test_delete_preserves_entities_and_other_documents_evidence(client: TestClient):
    database = client.app.state.database
    _seed_system(database, "Payment API")

    file_a = client.post(
        "/api/documents/upload",
        files={"files": ("a.txt", b"Payment API context A.\n", "text/plain")},
    ).json()[0]
    file_b = client.post(
        "/api/documents/upload",
        files={"files": ("b.txt", b"Payment API context B.\n", "text/plain")},
    ).json()[0]

    assert file_a["status"] == "succeeded"
    assert file_b["status"] == "succeeded"

    delete = client.delete(f"/api/documents/{file_a['document_id']}")
    assert delete.status_code == 200

    docs = client.get("/api/documents").json()
    remaining = {d["filename"] for d in docs}
    assert "b.txt" in remaining
    assert "a.txt" not in remaining

    # The Payment API SYSTEM node was NOT removed (it was seeded before uploads
    # and is also supported by b.txt's chunk).
    systems = client.get("/api/graph?node_type=SYSTEM").json()["nodes"]
    assert any(n["name"] == "Payment API" for n in systems)


@pytest.mark.integration
def test_delete_unknown_document_returns_404(client: TestClient):
    response = client.delete("/api/documents/does-not-exist")
    assert response.status_code == 404


# ---------------------------------------------------------------- service-level

@pytest.mark.integration
def test_document_service_content_rebuilds_from_chunks(settings, database):
    service = DocumentService(database, settings)
    graph = GraphService(database)
    from app.ingestion.pipeline import IngestionPipeline

    pipeline = IngestionPipeline(settings, graph)
    report = pipeline.ingest(
        "combined.txt",
        b"Paragraph one sentence.\n\nParagraph two sentence.\n\nParagraph three.",
    )
    assert report.status == "succeeded"

    content = service.get_document_content(report.document_id)
    assert "Paragraph one sentence." in content.content
    assert "Paragraph three." in content.content

    with pytest.raises(DocumentNotFoundError):
        service.get_document_detail("not-a-real-id")