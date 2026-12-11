
"""Application-specific exceptions for KnowBefore."""


class KnowBeforeError(Exception):
    """Base exception for all KnowBefore application errors."""


# --- Database ---


class DatabaseError(KnowBeforeError):
    """Base database error."""


class DatabaseUnavailableError(DatabaseError):
    """The database is unavailable or cannot be reached."""


class DatabasePersistenceError(DatabaseError):
    """A database write or persistence operation failed."""


class DatabaseQueryError(DatabaseError):
    """A database query failed."""


# --- Ingestion ---


class IngestionError(KnowBeforeError):
    """Base ingestion error."""


class UnsupportedFileTypeError(IngestionError):
    """The uploaded file extension is not on the allowlist."""


class FileTooLargeError(IngestionError):
    """The uploaded file exceeds the configured maximum size."""


class UnsafeFilenameError(IngestionError):
    """The uploaded filename cannot be safely stored."""


class TextExtractionError(IngestionError):
    """The file was saved but no text could be extracted."""


class LLMExtractionError(IngestionError):
    """The LLM ran but returned an invalid or unusable response."""


class DocumentNotFoundError(KnowBeforeError):
    """The requested document does not exist."""
