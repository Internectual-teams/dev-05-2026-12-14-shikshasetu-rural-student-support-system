"""Overlapping text chunking utilities for curriculum documents."""

from dataclasses import dataclass
import re
from typing import List

from rag_assistant.exceptions import ChunkingError


@dataclass(frozen=True)
class TextChunk:
    """Represents a single overlapping chunk extracted from a document."""

    chunk_id: str
    doc_id: str
    source_path: str
    chunk_index: int
    text: str
    start_char: int
    end_char: int
    char_count: int
    word_count: int


def normalize_text(text: str) -> str:
    """Normalize line endings and collapse redundant horizontal/vertical whitespace."""
    if not isinstance(text, str):
        raise ChunkingError(f"Input text must be a str, got {type(text).__name__}.")

    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    normalized = re.sub(r"[ \t\f\v]+", " ", normalized)
    normalized = re.sub(r" *\n *", "\n", normalized)
    normalized = re.sub(r"\n{3,}", "\n\n", normalized)
    return normalized.strip()


def _find_clean_end(text: str, start: int, target_end: int) -> int:
    """Find a clean whitespace or sentence boundary near target_end without overly short chunks."""
    window_len = target_end - start
    min_boundary = start + max(1, window_len // 2)

    for sep in ("\n\n", "\n", ". ", "? ", "! ", " "):
        pos = text.rfind(sep, min_boundary, target_end)
        if pos != -1:
            candidate = pos + (1 if sep in (". ", "? ", "! ") else 0)
            if candidate > start:
                return candidate

    return target_end


def _find_overlap_start(text: str, prev_start: int, prev_end: int, chunk_overlap: int) -> int:
    """Compute the next chunk start offset preserving overlap and avoiding mid-word starts."""
    if chunk_overlap == 0:
        next_start = prev_end
    else:
        raw_start = prev_end - chunk_overlap
        if raw_start <= prev_start:
            next_start = prev_start + 1
        else:
            candidate = raw_start
            # Step backward to a word boundary only if whitespace exists after prev_start.
            while candidate > prev_start + 1 and not text[candidate - 1].isspace():
                candidate -= 1
            if candidate > prev_start + 1 and text[candidate - 1].isspace():
                next_start = candidate
            else:
                next_start = raw_start

    while next_start < len(text) and text[next_start].isspace():
        next_start += 1

    if next_start <= prev_start:
        return prev_end
    return next_start


def chunk_text(
    text: str,
    doc_id: str = "document",
    source_path: str = "",
    chunk_size: int = 350,
    chunk_overlap: int = 60,
) -> List[TextChunk]:
    """Split text into clean, overlapping chunks with word-boundary awareness."""
    if isinstance(chunk_size, bool) or not isinstance(chunk_size, int) or chunk_size <= 0:
        raise ChunkingError(f"chunk_size must be a positive integer, got {chunk_size!r}.")
    if isinstance(chunk_overlap, bool) or not isinstance(chunk_overlap, int) or chunk_overlap < 0:
        raise ChunkingError(f"chunk_overlap must be a non-negative integer, got {chunk_overlap!r}.")
    if chunk_overlap >= chunk_size:
        raise ChunkingError(
            f"chunk_overlap ({chunk_overlap}) must be strictly less than chunk_size ({chunk_size})."
        )
    if not isinstance(doc_id, str) or not doc_id.strip():
        raise ChunkingError("doc_id must be a non-empty string.")

    cleaned = normalize_text(text)
    if not cleaned:
        return []

    total_len = len(cleaned)
    if total_len <= chunk_size:
        return [
            TextChunk(
                chunk_id=f"{doc_id}::chunk_0000",
                doc_id=doc_id,
                source_path=source_path,
                chunk_index=0,
                text=cleaned,
                start_char=0,
                end_char=total_len,
                char_count=total_len,
                word_count=len(cleaned.split()),
            )
        ]

    chunks: List[TextChunk] = []
    start = 0
    chunk_index = 0

    while start < total_len:
        target_end = min(start + chunk_size, total_len)
        end = target_end if target_end == total_len else _find_clean_end(cleaned, start, target_end)

        segment = cleaned[start:end].strip()
        if segment:
            leading_ws = len(cleaned[start:end]) - len(cleaned[start:end].lstrip())
            trailing_ws = len(cleaned[start:end]) - len(cleaned[start:end].rstrip())
            seg_start = start + leading_ws
            seg_end = end - trailing_ws

            chunks.append(
                TextChunk(
                    chunk_id=f"{doc_id}::chunk_{chunk_index:04d}",
                    doc_id=doc_id,
                    source_path=source_path,
                    chunk_index=chunk_index,
                    text=segment,
                    start_char=seg_start,
                    end_char=seg_end,
                    char_count=len(segment),
                    word_count=len(segment.split()),
                )
            )
            chunk_index += 1

        if end >= total_len:
            break

        start = _find_overlap_start(cleaned, start, end, chunk_overlap)

    return chunks
