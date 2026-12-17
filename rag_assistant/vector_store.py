"""JSON vector database serialization and validation for RAG storage."""

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Dict, List, Sequence

from rag_assistant.chunker import TextChunk
from rag_assistant.exceptions import VectorStoreError
from rag_assistant.loader import CurriculumDocument


def build_vector_store_payload(
    documents: Sequence[CurriculumDocument],
    chunks: Sequence[TextChunk],
    embeddings: Sequence[Sequence[float]],
    embedding_model: str,
    dimension: int,
    chunk_size: int,
    chunk_overlap: int,
) -> Dict[str, Any]:
    """Assemble a structured JSON-serializable vector database payload."""
    if len(chunks) != len(embeddings):
        raise VectorStoreError(
            f"Chunk count ({len(chunks)}) does not match embedding count ({len(embeddings)})."
        )

    doc_titles = {doc.doc_id: doc.title for doc in documents}
    records: List[Dict[str, Any]] = []

    for chunk, vector in zip(chunks, embeddings):
        if len(vector) != dimension:
            raise VectorStoreError(
                f"Embedding for '{chunk.chunk_id}' has dimension {len(vector)}, expected {dimension}."
            )
        records.append(
            {
                "chunk_id": chunk.chunk_id,
                "doc_id": chunk.doc_id,
                "title": doc_titles.get(chunk.doc_id, chunk.doc_id),
                "source_path": chunk.source_path,
                "chunk_index": chunk.chunk_index,
                "content": chunk.text,
                "metadata": {
                    "start_char": chunk.start_char,
                    "end_char": chunk.end_char,
                    "char_count": chunk.char_count,
                    "word_count": chunk.word_count,
                },
                "embedding": list(vector),
            }
        )

    return {
        "schema_version": "1.0",
        "project": "ShikshaSetu Rural Student Support System",
        "organization": "Gramin Shiksha Vikas Foundation",
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "embedding_model": embedding_model,
        "dimension": dimension,
        "chunking_config": {
            "chunk_size": chunk_size,
            "chunk_overlap": chunk_overlap,
        },
        "total_documents": len(documents),
        "total_chunks": len(records),
        "documents": [
            {
                "doc_id": doc.doc_id,
                "title": doc.title,
                "source_path": doc.source_path,
                "char_count": len(doc.content),
            }
            for doc in documents
        ],
        "records": records,
    }


def save_vector_store(payload: Dict[str, Any], output_path: Path) -> Path:
    """Persist the vector database payload to a formatted JSON file."""
    if not isinstance(output_path, Path):
        output_path = Path(output_path)

    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with output_path.open("w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, ensure_ascii=False)
    except (OSError, TypeError, ValueError) as exc:
        raise VectorStoreError(f"Failed to write vector store to '{output_path}': {exc}") from exc

    return output_path


def load_vector_store(vector_store_path: Path) -> Dict[str, Any]:
    """Load and validate an existing JSON vector database file."""
    if not isinstance(vector_store_path, Path):
        vector_store_path = Path(vector_store_path)

    if not vector_store_path.exists():
        raise VectorStoreError(f"Vector store file not found: {vector_store_path}")

    try:
        with vector_store_path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, json.JSONDecodeError) as exc:
        raise VectorStoreError(f"Failed to read vector store '{vector_store_path}': {exc}") from exc

    if not isinstance(data, dict) or "records" not in data or "dimension" not in data:
        raise VectorStoreError(f"Invalid vector store schema in '{vector_store_path}'.")

    return data
