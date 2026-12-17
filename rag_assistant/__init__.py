"""ShikshaSetu Agentic AI RAG Assistant - Document Chunking & Vector Storage Package."""

from rag_assistant.chunker import TextChunk, chunk_text, normalize_text
from rag_assistant.embedder import MockEmbedder, cosine_similarity
from rag_assistant.exceptions import (
    ChunkingError,
    DocumentLoadError,
    EmbeddingError,
    RagPipelineError,
    VectorStoreError,
)
from rag_assistant.loader import CurriculumDocument, load_curriculum_documents, load_document
from rag_assistant.pipeline import PipelineResult, run_ingestion_pipeline
from rag_assistant.vector_store import build_vector_store_payload, load_vector_store, save_vector_store

__all__ = [
    "ChunkingError",
    "CurriculumDocument",
    "DocumentLoadError",
    "EmbeddingError",
    "MockEmbedder",
    "PipelineResult",
    "RagPipelineError",
    "TextChunk",
    "VectorStoreError",
    "build_vector_store_payload",
    "chunk_text",
    "cosine_similarity",
    "load_curriculum_documents",
    "load_document",
    "load_vector_store",
    "normalize_text",
    "run_ingestion_pipeline",
    "save_vector_store",
]
