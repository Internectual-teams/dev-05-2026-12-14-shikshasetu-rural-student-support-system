"""Custom exceptions for the ShikshaSetu RAG document processing and retrieval pipeline."""


class RagPipelineError(Exception):
    """Base exception for errors in the RAG pipeline."""


class DocumentLoadError(RagPipelineError):
    """Raised when curriculum documents cannot be discovered or read."""


class ChunkingError(RagPipelineError):
    """Raised when chunking configuration or input text is invalid."""


class EmbeddingError(RagPipelineError):
    """Raised when embedding configuration or input text is invalid."""


class VectorStoreError(RagPipelineError):
    """Raised when reading or writing the JSON vector database fails."""


class RetrievalError(RagPipelineError):
    """Raised when query parameters or vector retrieval state are invalid."""
