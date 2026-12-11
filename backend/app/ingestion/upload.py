"""File validation, safe naming, and deterministic content-hash deduplication."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Final

from app.ingestion.normalizer import generate_entity_id
from app.models.enums import EntityType

MAX_FILE_SIZE_BYTES: Final[int] = 10 * 1024 * 1024
ALLOWED_EXTENSIONS: Final[frozenset[str]] = frozenset(
    {".pdf", ".docx", ".txt", ".md", ".markdown", ".csv", ".json"}
)
SAFE_FILENAME_CHARS = re.compile(r"[^A-Za-z0-9._-]+")


class UploadValidationError(Exception):
    """Rejected before persistence; the caller must not create any graph data."""


def validate_upload(filename: str, content: bytes) -> tuple[str, str]:
    """Return (safe_filename, extension). Raises UploadValidationError on any issue."""
    if not filename:
        raise UploadValidationError("A filename is required.")

    # Strip any path characters that could redirect the write.
    base = Path(filename).name
    if not base or base in {".", ".."}:
        raise UploadValidationError("Invalid filename.")

    extension = Path(base).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise UploadValidationError(
            f"File type '{extension or '(none)'}' is not allowed. "
            f"Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}"
        )

    if not content:
        raise UploadValidationError("The uploaded file is empty.")

    if len(content) > MAX_FILE_SIZE_BYTES:
        raise UploadValidationError(
            f"File exceeds the {MAX_FILE_SIZE_BYTES // (1024 * 1024)} MB limit."
        )

    # Keep the human-readable part, but sanitize aggressively.
    stem = Path(base).stem.strip() or "document"
    sanitized_stem = SAFE_FILENAME_CHARS.sub("_", stem)[:80] or "document"
    safe_filename = f"{sanitized_stem}{extension}"

    return safe_filename, extension


def content_hash(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def deterministic_document_id(content: bytes) -> str:
    """A stable document ID derived from the file's content hash.

    Re-uploading identical bytes yields the same ID; the service layer then
    refuses to duplicate the record.
    """
    return generate_entity_id(EntityType.DOCUMENT, content_hash(content))


def save_original(
    upload_dir: Path,
    document_id: str,
    extension: str,
    content: bytes,
) -> Path:
    """Persist the original file under upload_dir, atomically.

    Written to '<doc_id>.tmp', then renamed so a failed write leaves no partial file.
    """
    upload_dir.mkdir(parents=True, exist_ok=True)
    target = upload_dir / f"{document_id}{extension}"
    tmp = target.with_suffix(target.suffix + ".tmp")

    tmp.write_bytes(content)
    tmp.replace(target)
    return target