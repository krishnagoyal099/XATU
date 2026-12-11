"""Domain enums for graph entities, relationships, and risk classifications."""

from enum import Enum


class EntityType(str, Enum):
    """Allowlist of valid node labels in KnowBefore."""

    PERSON = "PERSON"
    PROJECT = "PROJECT"
    CLIENT = "CLIENT"
    SYSTEM = "SYSTEM"
    PROCESS = "PROCESS"
    DECISION = "DECISION"
    VENDOR = "VENDOR"
    DOCUMENT = "DOCUMENT"
    CHUNK = "CHUNK"
    KNOWLEDGE_RISK = "KNOWLEDGE_RISK"


class RelationshipType(str, Enum):
    """Allowlist of valid relationship types in KnowBefore."""

    OWNS = "OWNS"
    KNOWS = "KNOWS"
    DEPENDS_ON = "DEPENDS_ON"
    USES = "USES"
    SERVES = "SERVES"
    DECIDED = "DECIDED"
    AFFECTS = "AFFECTS"
    DOCUMENTED_IN = "DOCUMENTED_IN"
    CONTAINS = "CONTAINS"
    SUPPORTS = "SUPPORTS"
    BACKED_UP_BY = "BACKED_UP_BY"


class CriticalityLevel(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class RiskSeverity(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class RiskStatus(str, Enum):
    OPEN = "OPEN"
    IN_PROGRESS = "IN_PROGRESS"
    RESOLVED = "RESOLVED"
    ACCEPTED = "ACCEPTED"
class ExtractionMethod(str, Enum):
    LLM_OPENAI = "llm_openai"
    LLM_ANTHROPIC = "llm_anthropic"
    FALLBACK_RULES = "fallback_rules"


# Extraction allowlists

LLM_ENTITY_TYPES: tuple[str, ...] = (
    "PERSON",
    "PROJECT",
    "CLIENT",
    "SYSTEM",
    "PROCESS",
    "DECISION",
    "VENDOR",
)

LLM_RELATIONSHIP_TYPES: tuple[str, ...] = (
    "OWNS",
    "KNOWS",
    "DEPENDS_ON",
    "USES",
    "DECIDED",
    "AFFECTS",
    "BACKED_UP_BY",
)


SUPPORTED_UPLOAD_EXTENSIONS: dict[str, str] = {
    ".pdf": "application/pdf",
    ".docx": (
        "application/vnd.openxmlformats-officedocument."
        "wordprocessingml.document"
    ),
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".markdown": "text/markdown",
    ".csv": "text/csv",
    ".json": "application/json",
}

class RiskType(str, Enum):
    """Detectable knowledge risk categories (deterministic, non-LLM)."""

    SINGLE_PERSON_KNOWLEDGE = "SINGLE_PERSON_KNOWLEDGE"
    SINGLE_OWNER_PROJECT = "SINGLE_OWNER_PROJECT"
    UNDOCUMENTED_PROCESS = "UNDOCUMENTED_PROCESS"
    CRITICAL_SYSTEM_NO_BACKUP = "CRITICAL_SYSTEM_NO_BACKUP"
    UNSUPPORTED_DECISION = "UNSUPPORTED_DECISION"
    
class QuestionIntent(str, Enum):
    """Supported natural-language question intents (deterministic classification)."""

    PERSON_DEPENDENCIES = "PERSON_DEPENDENCIES"
    PROJECT_OWNERS = "PROJECT_OWNERS"
    SYSTEM_KNOWLEDGE_HOLDERS = "SYSTEM_KNOWLEDGE_HOLDERS"
    UNDOCUMENTED_PROCESSES = "UNDOCUMENTED_PROCESSES"
    DECISION_HISTORY = "DECISION_HISTORY"
    ENTITY_NEIGHBORS = "ENTITY_NEIGHBORS"
    RISK_SUMMARY = "RISK_SUMMARY"
    GENERAL_GRAPH_LOOKUP = "GENERAL_GRAPH_LOOKUP"
    UNSUPPORTED = "UNSUPPORTED"