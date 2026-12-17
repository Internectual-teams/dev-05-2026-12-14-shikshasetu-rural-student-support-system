"""End-to-end pipeline to ingest curriculum documents and export JSON vector storage."""

from dataclasses import dataclass
from pathlib import Path
from typing import List

from rag_assistant.chunker import TextChunk, chunk_text
from rag_assistant.embedder import MockEmbedder
from rag_assistant.loader import CurriculumDocument, load_curriculum_documents
from rag_assistant.vector_store import build_vector_store_payload, save_vector_store


@dataclass(frozen=True)
class PipelineResult:
    """Summary returned after processing curriculum documents into a JSON vector store."""

    documents_processed: int
    chunks_created: int
    embedding_dimension: int
    output_path: Path


def run_ingestion_pipeline(
    curriculum_dir: Path,
    output_path: Path,
    chunk_size: int = 350,
    chunk_overlap: int = 60,
    embedding_dim: int = 64,
) -> PipelineResult:
    """Load curriculum files, chunk text with overlap, embed chunks, and save JSON vector DB."""
    documents: List[CurriculumDocument] = load_curriculum_documents(curriculum_dir)

    all_chunks: List[TextChunk] = []
    for doc in documents:
        doc_chunks = chunk_text(
            text=doc.content,
            doc_id=doc.doc_id,
            source_path=doc.source_path,
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )
        all_chunks.extend(doc_chunks)

    embedder = MockEmbedder(dimension=embedding_dim)
    embeddings = embedder.embed_batch([chunk.text for chunk in all_chunks])

    payload = build_vector_store_payload(
        documents=documents,
        chunks=all_chunks,
        embeddings=embeddings,
        embedding_model=embedder.model_name,
        dimension=embedder.dimension,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )
    saved_path = save_vector_store(payload, output_path)

    return PipelineResult(
        documents_processed=len(documents),
        chunks_created=len(all_chunks),
        embedding_dimension=embedder.dimension,
        output_path=saved_path,
    )
