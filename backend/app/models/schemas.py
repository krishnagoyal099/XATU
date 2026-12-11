"""HTTP request and response schemas."""

from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field


# --- System & Health ---

class HealthResponse(BaseModel):
    status: Literal["ok", "error"]
    database: Literal["connected", "unavailable"]
    version: str


class ErrorResponse(BaseModel):
    code: str
    message: str


# --- Evidence & Graph ---

class EvidenceItem(BaseModel):
    id: str
    document_id: str = ""
    document_name: str = ""
    chunk_id: str = ""
    text: str
    confidence: float = 1.0
    extraction_method: str = ""
    created_at: str = ""


class GraphNode(BaseModel):
    id: str
    label: str
    name: str
    description: str = ""
    properties: dict[str, Any] = Field(default_factory=dict)
    risk_count: int = 0


class GraphEdge(BaseModel):
    id: str
    source: str
    target: str
    type: str
    confidence: float = 1.0
    evidence: list[EvidenceItem] = Field(default_factory=list)
    properties: dict[str, Any] = Field(default_factory=dict)


class GraphData(BaseModel):
    nodes: list[GraphNode] = Field(default_factory=list)
    edges: list[GraphEdge] = Field(default_factory=list)
    total_nodes: int = 0
    total_edges: int = 0


class EntityDetail(BaseModel):
    node: GraphNode
    incoming_edges: list[GraphEdge] = Field(default_factory=list)
    outgoing_edges: list[GraphEdge] = Field(default_factory=list)
    neighbors: list[GraphNode] = Field(default_factory=list)
    supporting_documents: list[dict[str, Any]] = Field(default_factory=list)
    associated_risks: list[dict[str, Any]] = Field(default_factory=list)


class EntitySearchResult(BaseModel):
    id: str
    name: str
    label: str
    description: str = ""


# --- Documents ---

class ImportReportItem(BaseModel):
    document_id: str
    filename: str
    status: Literal["succeeded", "failed", "skipped_duplicate"]
    extracted_entity_count: int = 0
    linked_entity_count: int = 0
    extracted_relationship_count: int = 0
    chunk_count: int = 0
    extraction_method: str = ""
    warnings: list[str] = Field(default_factory=list)
    error: str | None = None


class DocumentSummary(BaseModel):
    document_id: str
    filename: str
    file_type: str
    upload_date: str
    chunk_count: int = 0


class ExtractedRelationshipView(BaseModel):
    id: str
    source_id: str
    source_name: str
    target_id: str
    target_name: str
    type: str
    confidence: float = 1.0
    evidence: list[EvidenceItem] = Field(default_factory=list)


class ExtractedEntityView(BaseModel):
    id: str
    label: str
    name: str
    description: str = ""


class DocumentDetail(BaseModel):
    document_id: str
    filename: str
    file_type: str
    upload_date: str
    extraction_method: str = ""
    chunk_count: int = 0
    entities: list[ExtractedEntityView] = Field(default_factory=list)
    relationships: list[ExtractedRelationshipView] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class DocumentContent(BaseModel):
    document_id: str
    filename: str
    content: str

# --- Risks ---

class RiskSummary(BaseModel):
    id: str
    risk_type: str
    severity: str
    description: str = ""
    status: str = "OPEN"
    affected_entity_id: str = ""
    affected_entity_name: str = ""
    affected_entity_type: str = ""
    detected_at: str = ""
    mitigation: str = ""
    completeness: float = 1.0


class RiskDetail(RiskSummary):
    supporting_relationship_ids: list[str] = Field(default_factory=list)
    evidence_references: list[dict[str, Any]] = Field(default_factory=list)


class RiskUpdatePayload(BaseModel):
    status: Literal["OPEN", "IN_PROGRESS", "RESOLVED", "ACCEPTED"]


class RiskRecalculateResult(BaseModel):
    created: int
    updated: int
    removed: int
    total_detected: int
    recalculated_at: str

# --- Ask KnowBefore ---

class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=800)


class AskEntityReference(BaseModel):
    id: str
    name: str
    type: str


class AskResultItem(BaseModel):
    category: str
    label: str
    rows: list[dict[str, Any]] = Field(default_factory=list)


class AskEvidenceReference(BaseModel):
    relationship_id: str = ""
    document_id: str = ""
    document_name: str = ""
    chunk_id: str = ""
    text: str = ""
    confidence: float = 1.0


class AskResponse(BaseModel):
    question: str
    answer: str
    intent: str
    classifier_method: Literal["deterministic"]
    answer_method: Literal["template", "llm"]
    entities: list[AskEntityReference] = Field(default_factory=list)
    results: list[AskResultItem] = Field(default_factory=list)
    evidence: list[AskEvidenceReference] = Field(default_factory=list)
    confidence: float = 0.0
    notes: list[str] = Field(default_factory=list)
# --- Dashboard ---

class DashboardSummary(BaseModel):
    people: int = 0
    projects: int = 0
    clients: int = 0
    systems: int = 0
    processes: int = 0
    decisions: int = 0
    vendors: int = 0
    documents: int = 0
    relationships: int = 0
    risks: int = 0


class RiskBucket(BaseModel):
    label: str
    count: int


class RiskDistribution(BaseModel):
    by_severity: list[RiskBucket] = Field(default_factory=list)
    by_type: list[RiskBucket] = Field(default_factory=list)


class ConcentrationRow(BaseModel):
    person_id: str
    person_name: str
    critical_systems: int = 0
    critical_processes: int = 0
    total_critical: int = 0
class DemoSeedResult(BaseModel):
    seeded: bool
    people: int
    projects: int
    clients: int
    systems: int
    processes: int
    decisions: int
    vendors: int
    documents: int
    chunks: int
    relationships: int
    risks_detected: int
    sample_doc_files: list[str] = Field(default_factory=list)


class DemoResetResult(BaseModel):
    reset: bool
    nodes_deleted: int
    uploads_deleted: int


class DemoAddBackupResult(BaseModel):
    added: bool
    document_id: str
    knows_relationship_id: str
    backed_up_by_relationship_id: str
    risks_before: int
    risks_after: int
    risks_removed: int