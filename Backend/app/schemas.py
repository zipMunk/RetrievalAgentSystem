"""Pydantic schemas for retrieval API."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class RetrievalSetting(BaseModel):
    """Runtime retrieval options from Dify external knowledge request."""

    top_k: int | None = Field(default=None, ge=1)
    score_threshold: float | None = Field(default=None)
    expand_adjacent: bool | None = None
    continuity_threshold: float | None = None
    max_adjacent_chunks: int | None = Field(default=None, ge=0)
    enable_multi_route: bool | None = None
    enable_rrf: bool | None = None


class RetrievalRequest(BaseModel):
    """Input request for retrieval endpoint."""

    query: str = Field(..., min_length=1)
    knowledge_id: str | None = None
    retrieval_setting: RetrievalSetting | None = None
    metadata_condition: dict[str, Any] | None = None


class RetrievalRecord(BaseModel):
    """Single retrieval record in Dify-compatible format."""

    content: str
    title: str
    score: float
    metadata: dict[str, Any] = Field(default_factory=dict)


class RetrievalResponse(BaseModel):
    """Output response for external knowledge API."""

    records: list[RetrievalRecord]
