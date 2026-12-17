"""AAI-0002-W4-02: Vector similarity retriever for querying ShikshaSetu curriculum chunks."""

from dataclasses import dataclass
import math
from pathlib import Path
import sys
from typing import Any, Dict, List, Optional, Sequence

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from rag_assistant.embedder import MockEmbedder, cosine_similarity
from rag_assistant.exceptions import EmbeddingError, RetrievalError
from rag_assistant.vector_store import load_vector_store

SUPPORTED_METRICS = ("cosine", "euclidean")


def euclidean_distance(vec_a: Sequence[float], vec_b: Sequence[float]) -> float:
    """Compute Euclidean distance between two equal-length vectors."""
    if len(vec_a) != len(vec_b):
        raise EmbeddingError(
            f"Vector dimension mismatch: {len(vec_a)} != {len(vec_b)}."
        )
    if not vec_a:
        raise EmbeddingError("Cannot compute Euclidean distance for empty vectors.")
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(vec_a, vec_b)))


@dataclass(frozen=True)
class RetrievalResult:
    """Represents a single retrieved curriculum chunk with similarity score and citation."""

    rank: int
    chunk_id: str
    doc_id: str
    title: str
    source_path: str
    chunk_index: int
    content: str
    score: float
    citation: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        """Serialize retrieval result to a plain dictionary."""
        return {
            "rank": self.rank,
            "chunk_id": self.chunk_id,
            "doc_id": self.doc_id,
            "title": self.title,
            "source_path": self.source_path,
            "chunk_index": self.chunk_index,
            "content": self.content,
            "score": self.score,
            "citation": dict(self.citation),
        }


class CurriculumRetriever:
    """Loads a JSON vector database and retrieves top-k curriculum chunks by similarity."""

    def __init__(
        self,
        index_path: Path,
        embedder: Optional[MockEmbedder] = None,
    ) -> None:
        self.index_path = Path(index_path)
        store = load_vector_store(self.index_path)

        dimension = store.get("dimension")
        if isinstance(dimension, bool) or not isinstance(dimension, int) or dimension <= 0:
            raise RetrievalError(f"Invalid embedding dimension in index: {dimension!r}.")

        records = store.get("records")
        if not isinstance(records, list) or not records:
            raise RetrievalError(f"Vector index contains no document chunks: {self.index_path}")

        self.dimension: int = dimension
        self.embedding_model: str = str(store.get("embedding_model", "unknown"))
        self.records: List[Dict[str, Any]] = records

        if embedder is None:
            self.embedder = MockEmbedder(dimension=self.dimension)
        else:
            if embedder.dimension != self.dimension:
                raise RetrievalError(
                    f"Embedder dimension ({embedder.dimension}) does not match "
                    f"index dimension ({self.dimension})."
                )
            self.embedder = embedder

    def _score_vector(
        self,
        query_vec: Sequence[float],
        chunk_vec: Sequence[float],
        metric: str,
    ) -> float:
        """Compute similarity score (higher is more relevant for all metrics)."""
        if len(chunk_vec) != self.dimension:
            raise RetrievalError(
                f"Stored chunk embedding has dimension {len(chunk_vec)}, expected {self.dimension}."
            )
        if metric == "cosine":
            return cosine_similarity(query_vec, chunk_vec)
        dist = euclidean_distance(query_vec, chunk_vec)
        return 1.0 / (1.0 + dist)

    def retrieve(
        self,
        query: str,
        top_k: int = 3,
        min_score: Optional[float] = None,
        metric: str = "cosine",
    ) -> List[RetrievalResult]:
        """Find the top-k most relevant curriculum chunks for a user query."""
        if not isinstance(query, str) or not query.strip():
            raise RetrievalError("Query must be a non-empty string.")
        if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k <= 0:
            raise RetrievalError(f"top_k must be a positive integer, got {top_k!r}.")
        if metric not in SUPPORTED_METRICS:
            raise RetrievalError(
                f"Unsupported metric '{metric}'. Expected one of {SUPPORTED_METRICS}."
            )
        if min_score is not None and (isinstance(min_score, bool) or not isinstance(min_score, (int, float))):
            raise RetrievalError(f"min_score must be a number or None, got {min_score!r}.")

        query_vector = self.embedder.embed_text(query)

        scored_items = []
        for record in self.records:
            embedding = record.get("embedding")
            if not isinstance(embedding, list):
                chunk_ref = record.get("chunk_id") or record.get("id") or "<unknown>"
                raise RetrievalError(f"Record '{chunk_ref}' is missing a valid embedding list.")

            score = self._score_vector(query_vector, embedding, metric=metric)
            if min_score is not None and score < float(min_score):
                continue

            chunk_id = str(record.get("chunk_id") or record.get("id") or "")
            scored_items.append((score, chunk_id, record))

        # Sort descending by score; break ties deterministically by chunk_id ascending.
        scored_items.sort(key=lambda item: (-item[0], item[1]))

        results: List[RetrievalResult] = []
        for rank, (score, chunk_id, record) in enumerate(scored_items[:top_k], start=1):
            metadata = record.get("metadata") if isinstance(record.get("metadata"), dict) else {}
            doc_id = str(record.get("doc_id", ""))
            title = str(record.get("title", doc_id))
            source_path = str(record.get("source_path", ""))
            chunk_index = int(record.get("chunk_index", 0))
            content = str(record.get("content") or record.get("text") or "")

            citation = {
                "chunk_id": chunk_id,
                "doc_id": doc_id,
                "title": title,
                "source_path": source_path,
                "chunk_index": chunk_index,
                "start_char": metadata.get("start_char"),
                "end_char": metadata.get("end_char"),
            }

            results.append(
                RetrievalResult(
                    rank=rank,
                    chunk_id=chunk_id,
                    doc_id=doc_id,
                    title=title,
                    source_path=source_path,
                    chunk_index=chunk_index,
                    content=content,
                    score=round(score, 6),
                    citation=citation,
                )
            )

        return results


def search_curriculum(
    query: str,
    index_path: Optional[Path] = None,
    top_k: int = 3,
    min_score: Optional[float] = None,
    metric: str = "cosine",
) -> List[RetrievalResult]:
    """Convenience helper to run similarity search against the default or given index."""
    if index_path is None:
        repo_root = Path(__file__).resolve().parent.parent
        candidate_paths = [
            repo_root / "data" / "curriculum_chunks.json",
            repo_root / "output" / "vector_store.json",
        ]
        resolved_path = next((p for p in candidate_paths if p.exists()), candidate_paths[0])
    else:
        resolved_path = Path(index_path)

    retriever = CurriculumRetriever(index_path=resolved_path)
    return retriever.retrieve(query=query, top_k=top_k, min_score=min_score, metric=metric)


if __name__ == "__main__":
    sample_query = "What happens when a student has 5 consecutive absences?"
    matches = search_curriculum(sample_query, top_k=3)
    print(f"Query: {sample_query}")
    for match in matches:
        preview = match.content[:110].replace("\n", " ")
        print(
            f"[{match.rank}] score={match.score:.4f} | "
            f"{match.chunk_id} ({match.source_path}) -> {preview}..."
        )
