"""Retrieval orchestration service."""

from __future__ import annotations

from typing import Any
import logging

from app.config import Settings
from app.db.qdrant_client import QdrantStore
from app.embedding.qwen import get_local_qwen_embedder
from app.retrieval.adjacent_expander import AdjacentExpansionConfig, expand_adjacent_records
from app.retrieval.rrf_fusion import rrf_fuse
from app.schemas import RetrievalRequest
from app.retrieval.fallback import InMemoryRetriever


class RetrievalService:
    """Coordinate primary retrieval and fallback behavior."""

    def __init__(self, settings: Settings) -> None:
        self._logger = logging.getLogger(__name__)
        self._settings = settings
        self._fallback = InMemoryRetriever()
        self._qdrant = QdrantStore(
            url=settings.qdrant_url,
            api_key=settings.qdrant_api_key,
            collection_name=settings.qdrant_collection_name,
            timeout=settings.qdrant_timeout,
            grpc_port=settings.qdrant_grpc_port,
        )
        self._embedder = None
        if settings.qwen_embedding_model_dir:
            try:
                self._embedder = get_local_qwen_embedder(
                    model_dir=settings.qwen_embedding_model_dir,
                    max_length=settings.qwen_embedding_max_length,
                )
            except Exception:
                self._embedder = None

    def retrieve(self, request: RetrievalRequest) -> list[dict[str, Any]]:
        """Retrieve records, preferring Qdrant and falling back in-memory."""

        top_k = (
            request.retrieval_setting.top_k
            if request.retrieval_setting and request.retrieval_setting.top_k
            else self._settings.retrieval_default_top_k
        )
        top_k = min(top_k, self._settings.retrieval_max_top_k)

        score_threshold = (
            request.retrieval_setting.score_threshold
            if request.retrieval_setting
            and request.retrieval_setting.score_threshold is not None
            else self._settings.retrieval_default_score_threshold
        )

        expand_adjacent = (
            request.retrieval_setting.expand_adjacent
            if request.retrieval_setting and request.retrieval_setting.expand_adjacent is not None
            else self._settings.retrieval_expand_adjacent
        )
        continuity_threshold = (
            request.retrieval_setting.continuity_threshold
            if request.retrieval_setting and request.retrieval_setting.continuity_threshold is not None
            else self._settings.retrieval_continuity_threshold
        )
        max_adjacent_chunks = (
            request.retrieval_setting.max_adjacent_chunks
            if request.retrieval_setting and request.retrieval_setting.max_adjacent_chunks is not None
            else self._settings.retrieval_max_adjacent_chunks
        )

        enable_multi_route = (
            request.retrieval_setting.enable_multi_route
            if request.retrieval_setting and request.retrieval_setting.enable_multi_route is not None
            else self._settings.retrieval_enable_multi_route
        )
        enable_rrf = (
            request.retrieval_setting.enable_rrf
            if request.retrieval_setting and request.retrieval_setting.enable_rrf is not None
            else self._settings.retrieval_enable_rrf
        )

        if self._embedder and self._qdrant.is_collection_ready():
            try:
                query_vector = self._embedder.encode([request.query])[0]
                qdrant_records = self._qdrant.search(
                    query_vector=query_vector,
                    top_k=top_k,
                    score_threshold=score_threshold,
                    metadata_filter=request.metadata_condition,
                )
                dense_records = qdrant_records

                lexical_records: list[dict[str, Any]] = []
                if enable_multi_route:
                    lexical_records = self._lexical_route(
                        query_text=request.query,
                        top_k=top_k,
                        score_threshold=score_threshold,
                        metadata_condition=request.metadata_condition,
                    )

                combined_records = dense_records
                if enable_multi_route and enable_rrf and lexical_records:
                    combined_records = rrf_fuse(
                        [dense_records, lexical_records],
                        top_k=top_k,
                        rrf_k=self._settings.retrieval_rrf_k,
                    )
                elif enable_multi_route and lexical_records and dense_records:
                    combined_records = self._merge_without_rrf(
                        dense_records=dense_records,
                        lexical_records=lexical_records,
                        top_k=top_k,
                    )
                elif enable_multi_route and lexical_records and not dense_records:
                    combined_records = lexical_records

                if combined_records:
                    if expand_adjacent:
                        combined_records = self._expand_adjacent_context(
                            seed_records=combined_records,
                            continuity_threshold=continuity_threshold,
                            max_adjacent_chunks=max_adjacent_chunks,
                        )
                    return combined_records
            except Exception as exc:
                self._logger.warning("Qdrant retrieval failed, fallback will be used: %s", exc)

        return self._fallback.search(
            query_text=request.query,
            top_k=top_k,
            score_threshold=score_threshold,
        )

    def _lexical_route(
        self,
        *,
        query_text: str,
        top_k: int,
        score_threshold: float,
        metadata_condition: dict[str, Any] | None,
    ) -> list[dict[str, Any]]:
        """Generate lexical candidates from indexed payloads."""

        try:
            records = self._qdrant.scan_records(
                limit=self._settings.retrieval_lexical_candidate_limit,
                metadata_filter=metadata_condition,
            )
        except Exception as exc:
            self._logger.warning("Lexical route scan failed: %s", exc)
            return []

        scored: list[dict[str, Any]] = []
        for record in records:
            score = self._fallback.score_text_overlap(query_text, str(record.get("content", "")))
            if score < score_threshold:
                continue

            enriched = dict(record)
            metadata = dict(enriched.get("metadata") or {})
            metadata["lexical_score"] = score
            enriched["metadata"] = metadata
            enriched["score"] = float(score)
            scored.append(enriched)

        scored.sort(key=lambda item: float(item.get("score", 0.0)), reverse=True)
        return scored[:top_k]

    @staticmethod
    def _merge_without_rrf(
        *,
        dense_records: list[dict[str, Any]],
        lexical_records: list[dict[str, Any]],
        top_k: int,
    ) -> list[dict[str, Any]]:
        """Merge dense and lexical records by preserving order and removing duplicates."""

        merged: list[dict[str, Any]] = []
        seen: set[tuple[str, str]] = set()

        for record in [*dense_records, *lexical_records]:
            metadata = record.get("metadata") or {}
            source_doc_id = str(metadata.get("source_doc_id") or "")
            chunk_index = str(metadata.get("chunk_index") if metadata.get("chunk_index") is not None else "")
            dedupe_key = (source_doc_id, chunk_index)
            if dedupe_key in seen:
                continue
            seen.add(dedupe_key)
            merged.append(record)
            if len(merged) >= top_k:
                break

        return merged

    def _expand_adjacent_context(
        self,
        *,
        seed_records: list[dict[str, Any]],
        continuity_threshold: float,
        max_adjacent_chunks: int,
    ) -> list[dict[str, Any]]:
        """Expand seed retrieval records with adjacent chunk context when available."""

        source_windows: dict[str, tuple[int, int]] = {}
        for record in seed_records:
            metadata = dict(record.get("metadata", {}))
            source_doc_id = str(metadata.get("source_doc_id") or "").strip()
            chunk_index = metadata.get("chunk_index")
            chunk_count = metadata.get("chunk_count")
            if not source_doc_id or chunk_index is None or chunk_count is None:
                continue
            try:
                current_index = int(chunk_index)
                total_chunks = int(chunk_count)
            except (TypeError, ValueError):
                continue

            start_index = max(current_index - max_adjacent_chunks, 0)
            end_index = min(current_index + max_adjacent_chunks, total_chunks - 1)
            existing = source_windows.get(source_doc_id)
            if existing:
                source_windows[source_doc_id] = (min(existing[0], start_index), max(existing[1], end_index))
            else:
                source_windows[source_doc_id] = (start_index, end_index)

        source_chunk_lookup: dict[str, dict[int, dict[str, Any]]] = {}
        for source_doc_id, (start_index, end_index) in source_windows.items():
            try:
                records = self._qdrant.get_source_chunks_window(
                    source_doc_id=source_doc_id,
                    start_index=start_index,
                    end_index=end_index,
                )
            except Exception:
                continue
            source_chunk_lookup[source_doc_id] = {
                int(record["metadata"].get("chunk_index", -1)): record
                for record in records
                if record.get("metadata", {}).get("chunk_index") is not None
            }

        return expand_adjacent_records(
            seed_records=seed_records,
            source_chunk_lookup=source_chunk_lookup,
            config=AdjacentExpansionConfig(
                continuity_threshold=continuity_threshold,
                max_adjacent_chunks=max_adjacent_chunks,
            ),
        )


# Extensibility hooks for future enhancement:
# - RRF fusion strategy can be inserted after primary candidate retrieval.
# - Context-aware retrieval can augment query before vector/database search.
