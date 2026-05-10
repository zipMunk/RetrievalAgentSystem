"""Qdrant access wrapper with safe failure handling."""

from __future__ import annotations

from typing import Any
import importlib
import socket
from urllib.parse import urlparse


class QdrantStore:
    """Minimal wrapper for Qdrant collection query and mutation operations."""

    def __init__(
        self,
        url: str,
        api_key: str,
        collection_name: str,
        timeout: float,
        grpc_port: int = 6334,
    ) -> None:
        self._collection_name = collection_name
        parsed = urlparse(url)
        host = parsed.hostname or "127.0.0.1"
        port = parsed.port or 6333
        prefer_grpc = self._is_grpc_available(host=host, grpc_port=grpc_port, timeout=timeout)
        qdrant_module = importlib.import_module("qdrant_client")
        qdrant_client_class = getattr(qdrant_module, "QdrantClient")
        self._client = qdrant_client_class(
            host=host,
            port=port,
            grpc_port=grpc_port,
            prefer_grpc=prefer_grpc,
            api_key=api_key or None,
            timeout=timeout,
            check_compatibility=False,
        )

    @staticmethod
    def _is_grpc_available(*, host: str, grpc_port: int, timeout: float) -> bool:
        if grpc_port <= 0:
            return False

        connect_timeout = min(max(timeout, 0.2), 1.0)
        try:
            with socket.create_connection((host, grpc_port), timeout=connect_timeout):
                return True
        except OSError:
            return False

    def is_collection_ready(self) -> bool:
        """Return True if collection exists and has at least one point."""

        try:
            info = self._client.get_collection(self._collection_name)
            return bool(getattr(info, "points_count", 0))
        except Exception:
            return False

    def ensure_collection(self, vector_size: int) -> None:
        """Create collection when missing."""

        models_module = importlib.import_module("qdrant_client.models")
        vector_params_class = getattr(models_module, "VectorParams")
        distance_class = getattr(models_module, "Distance")
        if self._client.collection_exists(self._collection_name):
            return
        self._client.create_collection(
            collection_name=self._collection_name,
            vectors_config=vector_params_class(size=vector_size, distance=distance_class.COSINE),
        )

    def delete_collection(self) -> None:
        """Delete collection when it exists."""

        if self._client.collection_exists(self._collection_name):
            self._client.delete_collection(collection_name=self._collection_name)

    def upsert_documents(self, documents: list[dict[str, Any]], vectors: list[list[float]]) -> None:
        """Upsert embedded documents into the configured collection."""

        models_module = importlib.import_module("qdrant_client.models")
        point_struct_class = getattr(models_module, "PointStruct")
        points = []
        for document, vector in zip(documents, vectors, strict=True):
            payload = {
                "content": str(document["content"]),
                "title": str(document.get("title") or document.get("source") or "Untitled"),
                **dict(document.get("metadata") or {}),
            }
            points.append(
                point_struct_class(
                    id=document["id"],
                    vector=vector,
                    payload=payload,
                )
            )

        self._client.upsert(
            collection_name=self._collection_name,
            points=points,
            wait=True,
        )

    @staticmethod
    def _payload_to_record(payload: dict[str, Any], score: float = 0.0) -> dict[str, Any] | None:
        content = str(payload.get("content", "")).strip()
        if not content:
            return None
        title = str(payload.get("title") or payload.get("source") or "Untitled")
        reserved_fields = {"content", "title"}
        metadata = {key: value for key, value in payload.items() if key not in reserved_fields}
        return {
            "content": content,
            "title": title,
            "score": score,
            "metadata": metadata,
        }

    def get_source_chunks_window(
        self,
        *,
        source_doc_id: str,
        start_index: int,
        end_index: int,
    ) -> list[dict[str, Any]]:
        """Fetch chunks from the same source document within an index window."""

        if start_index > end_index:
            return []

        models_module = importlib.import_module("qdrant_client.models")
        filter_class = getattr(models_module, "Filter")
        field_condition_class = getattr(models_module, "FieldCondition")
        match_value_class = getattr(models_module, "MatchValue")
        range_class = getattr(models_module, "Range")

        scroll_filter = filter_class(
            must=[
                field_condition_class(
                    key="source_doc_id",
                    match=match_value_class(value=source_doc_id),
                ),
                field_condition_class(
                    key="chunk_index",
                    range=range_class(gte=start_index, lte=end_index),
                ),
            ]
        )
        points, _ = self._client.scroll(
            collection_name=self._collection_name,
            scroll_filter=scroll_filter,
            limit=max(end_index - start_index + 1, 1),
            with_payload=True,
            with_vectors=False,
        )

        records: list[dict[str, Any]] = []
        for item in points:
            payload = dict(item.payload or {})
            record = self._payload_to_record(payload)
            if record:
                records.append(record)

        records.sort(key=lambda record: int(record["metadata"].get("chunk_index", 0)))
        return records

    def search(
        self,
        query_vector: list[float],
        top_k: int,
        score_threshold: float,
        metadata_filter: dict[str, Any] | None,
    ) -> list[dict[str, Any]]:
        """Search points by text query against Qdrant with payload output."""
        query_filter = self._build_query_filter(metadata_filter)
        points = self._client.query_points(
            collection_name=self._collection_name,
            query=query_vector,
            query_filter=query_filter,
            limit=top_k,
            score_threshold=score_threshold,
            with_payload=True,
        )

        records: list[dict[str, Any]] = []
        for item in points.points:
            payload = dict(item.payload or {})
            record = self._payload_to_record(payload, score=float(item.score or 0.0))
            if record:
                records.append(record)

        return records

    @staticmethod
    def _build_filter_conditions_from_payload_filter(filter_payload: dict[str, Any]):
        """Translate the project's legacy filter payload into Qdrant conditions."""

        models_module = importlib.import_module("qdrant_client.models")
        field_condition_class = getattr(models_module, "FieldCondition")
        match_value_class = getattr(models_module, "MatchValue")
        match_any_class = getattr(models_module, "MatchAny")
        range_class = getattr(models_module, "Range")

        conditions = []
        for field, raw_value in filter_payload.items():
            if isinstance(raw_value, dict):
                range_kwargs: dict[str, Any] = {}
                for key in ("gt", "gte", "lt", "lte"):
                    if key in raw_value:
                        range_kwargs[key] = raw_value[key]
                if range_kwargs:
                    conditions.append(
                        field_condition_class(
                            key=field,
                            range=range_class(**range_kwargs),
                        )
                    )
                continue

            if isinstance(raw_value, list):
                if not raw_value:
                    continue
                conditions.append(
                    field_condition_class(
                        key=field,
                        match=match_any_class(any=raw_value),
                    )
                )
                continue

            conditions.append(
                field_condition_class(
                    key=field,
                    match=match_value_class(value=raw_value),
                )
            )

        return conditions

    @staticmethod
    def _build_filter_condition_from_metadata_condition(condition: dict[str, Any]):
        """Translate one official Dify metadata condition into a Qdrant condition."""

        field_name = str(condition.get("name") or "").strip()
        operator = str(condition.get("comparison_operator") or "").strip().lower()
        value = condition.get("value")

        if not field_name or not operator:
            return None

        models_module = importlib.import_module("qdrant_client.models")
        field_condition_class = getattr(models_module, "FieldCondition")
        match_value_class = getattr(models_module, "MatchValue")
        match_any_class = getattr(models_module, "MatchAny")
        match_except_class = getattr(models_module, "MatchExcept")
        match_text_class = getattr(models_module, "MatchText")
        range_class = getattr(models_module, "Range")
        payload_field_class = getattr(models_module, "PayloadField")
        is_empty_condition_class = getattr(models_module, "IsEmptyCondition")
        is_null_condition_class = getattr(models_module, "IsNullCondition")

        if operator in {"is", "="}:
            return field_condition_class(key=field_name, match=match_value_class(value=value))

        if operator in {"contains", "start with", "end with"}:
            if value is None:
                return None
            return field_condition_class(key=field_name, match=match_text_class(text=str(value)))

        if operator == "in":
            if not isinstance(value, list) or not value:
                return None
            return field_condition_class(key=field_name, match=match_any_class(any=value))

        if operator == "not in":
            if not isinstance(value, list) or not value:
                return None
            return field_condition_class(key=field_name, match=match_except_class(except_=value))

        if operator in {">", ">=", "≥", "<", "<=", "≤"}:
            range_kwargs: dict[str, Any] = {}
            if operator == ">":
                range_kwargs["gt"] = value
            elif operator in {">=", "≥"}:
                range_kwargs["gte"] = value
            elif operator == "<":
                range_kwargs["lt"] = value
            else:
                range_kwargs["lte"] = value
            return field_condition_class(key=field_name, range=range_class(**range_kwargs))

        if operator in {"empty", "not empty"}:
            payload_field = payload_field_class(key=field_name)
            if operator == "empty":
                return is_empty_condition_class(is_empty=payload_field)
            return is_null_condition_class(is_null=payload_field)

        return None

    def _build_filter_from_official_metadata_conditions(self, metadata_filter: dict[str, Any]):
        """Translate Dify official metadata_condition structure into a Qdrant filter."""

        logical_operator = str(metadata_filter.get("logical_operator") or "and").strip().lower()
        raw_conditions = metadata_filter.get("conditions")
        if not isinstance(raw_conditions, list) or not raw_conditions:
            return None

        conditions = []
        for raw_condition in raw_conditions:
            if not isinstance(raw_condition, dict):
                continue
            qdrant_condition = self._build_filter_condition_from_metadata_condition(raw_condition)
            if qdrant_condition is not None:
                conditions.append(qdrant_condition)

        if not conditions:
            return None

        models_module = importlib.import_module("qdrant_client.models")
        filter_class = getattr(models_module, "Filter")
        if logical_operator == "or":
            return filter_class(should=conditions)
        return filter_class(must=conditions)

    def _build_query_filter(self, metadata_filter: dict[str, Any] | None):
        if not metadata_filter:
            return None

        filter_payload = metadata_filter.get("filter")
        if isinstance(filter_payload, dict) and filter_payload:
            models_module = importlib.import_module("qdrant_client.models")
            filter_class = getattr(models_module, "Filter")
            conditions = self._build_filter_conditions_from_payload_filter(filter_payload)
            if not conditions:
                return None
            return filter_class(must=conditions)

        return self._build_filter_from_official_metadata_conditions(metadata_filter)

    def scan_records(
        self,
        *,
        limit: int = 200,
        metadata_filter: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """Scan records from collection payloads for lexical retrieval route."""

        query_filter = self._build_query_filter(metadata_filter)

        points, _ = self._client.scroll(
            collection_name=self._collection_name,
            scroll_filter=query_filter,
            limit=max(limit, 1),
            with_payload=True,
            with_vectors=False,
        )

        records: list[dict[str, Any]] = []
        for item in points:
            payload = dict(item.payload or {})
            record = self._payload_to_record(payload)
            if record:
                records.append(record)

        return records
