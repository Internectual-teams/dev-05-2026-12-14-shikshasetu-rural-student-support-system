"""Deterministic offline mock embedding generator for RAG vector storage."""

import hashlib
import math
import re
from typing import List, Sequence

from rag_assistant.exceptions import EmbeddingError

TOKEN_PATTERN = re.compile(r"[a-z0-9]+")


def cosine_similarity(vec_a: Sequence[float], vec_b: Sequence[float]) -> float:
    """Compute cosine similarity between two equal-length vectors."""
    if len(vec_a) != len(vec_b):
        raise EmbeddingError(
            f"Vector dimension mismatch: {len(vec_a)} != {len(vec_b)}."
        )
    if not vec_a:
        raise EmbeddingError("Cannot compute cosine similarity for empty vectors.")

    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


class MockEmbedder:
    """Generates deterministic, L2-normalized mock embeddings via signed feature hashing."""

    def __init__(
        self,
        dimension: int = 64,
        model_name: str = "shikshasetu-mock-hash-v1",
    ) -> None:
        if isinstance(dimension, bool) or not isinstance(dimension, int) or dimension <= 0:
            raise EmbeddingError(f"Embedding dimension must be a positive integer, got {dimension!r}.")
        if not isinstance(model_name, str) or not model_name.strip():
            raise EmbeddingError("model_name must be a non-empty string.")

        self.dimension = dimension
        self.model_name = model_name.strip()

    def _extract_features(self, text: str) -> List[str]:
        tokens = TOKEN_PATTERN.findall(text.lower())
        if not tokens:
            stripped = text.strip()
            return [f"char:{ch}" for ch in stripped]

        features: List[str] = []
        for token in tokens:
            features.append(f"tok:{token}")
            if len(token) >= 3:
                for idx in range(len(token) - 2):
                    features.append(f"tri:{token[idx:idx + 3]}")
        return features

    def embed_text(self, text: str) -> List[float]:
        """Generate a normalized dense mock embedding vector for a non-empty text string."""
        if not isinstance(text, str):
            raise EmbeddingError(f"Input text must be a str, got {type(text).__name__}.")
        if not text.strip():
            raise EmbeddingError("Cannot generate embedding for empty or whitespace-only text.")

        vector = [0.0] * self.dimension
        for feature in self._extract_features(text):
            digest = hashlib.sha256(feature.encode("utf-8")).digest()
            bucket = int.from_bytes(digest[:4], "big") % self.dimension
            sign = 1.0 if (digest[4] & 1) == 0 else -1.0
            weight = 1.5 if feature.startswith("tok:") else 0.5
            vector[bucket] += sign * weight

        norm = math.sqrt(sum(val * val for val in vector))
        if norm == 0.0:
            seed_digest = hashlib.sha256(text.encode("utf-8")).digest()
            bucket = int.from_bytes(seed_digest[:4], "big") % self.dimension
            vector[bucket] = 1.0
            return vector

        return [round(val / norm, 6) for val in vector]

    def embed_batch(self, texts: Sequence[str]) -> List[List[float]]:
        """Generate embeddings for a sequence of text strings."""
        return [self.embed_text(item) for item in texts]
