"""In-memory retrieval fallback for local runnable mode."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass
class FallbackDocument:
    """In-memory document model used by fallback retriever."""

    content: str
    title: str
    metadata: dict[str, Any]


class InMemoryRetriever:
    """Simple keyword-overlap retriever as local fallback."""

    def __init__(self) -> None:
        self._docs = [
            FallbackDocument(
                title="Local fallback overview",
                content=(
                    "This backend is running with local fallback retrieval. "
                    "It supports Dify External Knowledge response format "
                    "without requiring Dify or LLM to boot."
                ),
                metadata={
                    "source": "local-memory",
                    "category": "system",
                },
            ),
            FallbackDocument(
                title="Qdrant integration note",
                content=(
                    "When Qdrant is available and collection has data, "
                    "the service queries Qdrant first. "
                    "If unavailable or empty, fallback retrieval is used."
                ),
                metadata={
                    "source": "local-memory",
                    "category": "architecture",
                },
            ),
        ]

    @staticmethod
    def _tokenize(text: str) -> set[str]:
        return {token.lower() for token in text.split() if token.strip()}

    @classmethod
    def score_text_overlap(cls, query_text: str, content: str) -> float:
        """Compute lexical overlap score between query and content."""

        query_tokens = cls._tokenize(query_text)
        if not query_tokens:
            return 0.0
        content_tokens = cls._tokenize(content)
        overlap = query_tokens.intersection(content_tokens)
        return len(overlap) / max(len(query_tokens), 1)

    def search(
        self,
        query_text: str,
        top_k: int,
        score_threshold: float,
    ) -> list[dict[str, Any]]:
        """Return Dify-compatible records scored by token overlap."""

        query_tokens = self._tokenize(query_text)
        if not query_tokens:
            return []

        scored: list[dict[str, Any]] = []
        for doc in self._docs:
            score = self.score_text_overlap(query_text, doc.content)
            if score < score_threshold:
                continue

            scored.append(
                {
                    "content": doc.content,
                    "title": doc.title,
                    "score": float(score),
                    "metadata": dict(doc.metadata),
                }
            )

        scored.sort(key=lambda item: item["score"], reverse=True)
        return scored[:top_k]
