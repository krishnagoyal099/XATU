"""Text extraction and cleaning per file format."""

from __future__ import annotations

import io
import json
import re
from pathlib import Path


class ExtractionError(Exception):
    """Raised when a file's text cannot be recovered."""


def extract_text(filename: str, content: bytes) -> str:
    extension = Path(filename).suffix.lower()
    try:
        if extension == ".pdf":
            raw = _extract_pdf(content)
        elif extension == ".docx":
            raw = _extract_docx(content)
        elif extension in {".txt", ".md", ".markdown"}:
            raw = _extract_plain(content)
        elif extension == ".csv":
            raw = _extract_csv(content)
        elif extension == ".json":
            raw = _extract_json(content)
        else:
            raise ExtractionError(f"Unsupported extension: {extension}")
    except ExtractionError:
        raise
    except Exception as exc:
        raise ExtractionError(
            f"Unable to extract text from '{filename}': {exc}"
        ) from exc

    cleaned = clean_text(raw)
    if not cleaned:
        raise ExtractionError(
            f"No extractable text was found in '{filename}'."
        )
    return cleaned


def _extract_pdf(content: bytes) -> str:
    import fitz  # PyMuPDF

    with fitz.open(stream=content, filetype="pdf") as document:
        pages = [page.get_text("text") or "" for page in document]
    return "\n\n".join(pages)


def _extract_docx(content: bytes) -> str:
    from docx import Document

    document = Document(io.BytesIO(content))
    parts: list[str] = []
    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if text:
            parts.append(text)
    return "\n\n".join(parts)


def _extract_plain(content: bytes) -> str:
    return content.decode("utf-8-sig", errors="replace")


def _extract_csv(content: bytes) -> str:
    import csv

    text = content.decode("utf-8-sig", errors="replace")
    reader = csv.reader(io.StringIO(text))
    rows: list[str] = []
    for row in reader:
        if not row or all(not c.strip() for c in row):
            continue
        rows.append(" | ".join(cell.strip() for cell in row))
    return "\n".join(rows)


def _extract_json(content: bytes) -> str:
    try:
        value = json.loads(content.decode("utf-8-sig"))
    except json.JSONDecodeError as exc:
        raise ExtractionError(f"Malformed JSON: {exc.msg}") from exc
    return json.dumps(value, indent=2, ensure_ascii=False)


def clean_text(text: str) -> str:
    """Normalize whitespace while preserving paragraph breaks.

    - Converts CRLF/CR to LF
    - Collapses internal runs of spaces/tabs to a single space
    - Collapses 3+ consecutive newlines to a double newline (one paragraph break)
    - Trims each line's leading/trailing spaces
    - Drops empty lines that were only whitespace
    """
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()