"""Pydantic definitions for all 10 domain entity node types."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from app.models.enums import (
    CriticalityLevel,
    EntityType,
    RiskSeverity,
    RiskStatus,
)


class BaseEntityNode(BaseModel):
    id: str
    name: str
    entity_type: EntityType
    description: str = ""

    def to_properties(self) -> dict[str, Any]:
        return self.model_dump(exclude={"entity_type"})


class PersonNode(BaseEntityNode):
    entity_type: EntityType = EntityType.PERSON
    role: str = ""
    department: str = ""
    aliases: list[str] = Field(default_factory=list)


class ProjectNode(BaseEntityNode):
    entity_type: EntityType = EntityType.PROJECT
    status: str = "ACTIVE"


class ClientNode(BaseEntityNode):
    entity_type: EntityType = EntityType.CLIENT


class SystemNode(BaseEntityNode):
    entity_type: EntityType = EntityType.SYSTEM
    criticality: CriticalityLevel = CriticalityLevel.MEDIUM


class ProcessNode(BaseEntityNode):
    entity_type: EntityType = EntityType.PROCESS
    criticality: CriticalityLevel = CriticalityLevel.MEDIUM
    documented: bool = False


class DecisionNode(BaseEntityNode):
    entity_type: EntityType = EntityType.DECISION
    title: str = ""
    date: str = ""

    def __init__(self, **data: Any):
        if "title" in data and "name" not in data:
            data["name"] = data["title"]

        super().__init__(**data)


class VendorNode(BaseEntityNode):
    entity_type: EntityType = EntityType.VENDOR


class DocumentNode(BaseEntityNode):
    entity_type: EntityType = EntityType.DOCUMENT
    filename: str = ""
    file_type: str = ""
    upload_date: str = ""
    storage_path: str = ""
    file_size_bytes: int = 0
    file_hash: str = ""
    extraction_method: str = ""
    warnings_json: str = "[]"


class ChunkNode(BaseEntityNode):
    entity_type: EntityType = EntityType.CHUNK
    document_id: str = ""
    chunk_index: int = 0
    text: str = ""
    char_start: int = 0
    char_end: int = 0


class KnowledgeRiskNode(BaseEntityNode):
    entity_type: EntityType = EntityType.KNOWLEDGE_RISK
    risk_type: str = ""
    severity: RiskSeverity = RiskSeverity.MEDIUM
    status: RiskStatus = RiskStatus.OPEN