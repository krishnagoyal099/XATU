"""Paragraph-aware character chunking with overlap."""

from __future__ import annotations

import re

DEFAULT_CHUNK_SIZE = 1000
DEFAULT_OVERLAP = 150


def chunk_text(
    text: str,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    overlap: int = DEFAULT_OVERLAP,
) -> list[str]:
    """Split text into approximate fixed-size chunks with paragraph awareness.

    - Splits on paragraph boundaries first.
    - Falls back to character slice when a single paragraph is too large.
    - Overlap slices the last N characters of the previous chunk onto the next.
    """
    if chunk_size <= overlap:
        raise ValueError("chunk_size must be greater than overlap.")

    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    if not paragraphs:
        return []

    chunks: list[str] = []
    current = ""

    for paragraph in paragraphs:
        if len(paragraph) > chunk_size:
            # Flush current chunk first.
            if current:
                chunks.append(current.strip())
                current = ""

            # Hard-split the oversized paragraph.
            start = 0
            step = chunk_size - overlap
            while start < len(paragraph):
                piece = paragraph[start : start + chunk_size]
                if not piece.strip():
                    break
                chunks.append(piece.strip())
                if start + chunk_size >= len(paragraph):
                    break
                start += step
            continue

        candidate = f"{current}\n\n{paragraph}" if current else paragraph
        if len(candidate) <= chunk_size:
            current = candidate
            continue

        # Finalize current chunk and seed next with overlap tail.
        if current:
            chunks.append(current.strip())
            tail = current[-overlap:]
            current = f"{tail}\n\n{paragraph}"
        else:
            current = paragraph

    if current.strip():
        chunks.append(current.strip())

    return chunks