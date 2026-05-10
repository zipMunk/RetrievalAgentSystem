"""Pydantic schemas for retrieval API and local persistence."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Retrieval schemas
# ---------------------------------------------------------------------------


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


# ---------------------------------------------------------------------------
# Session schemas
# ---------------------------------------------------------------------------


class SessionInitRequest(BaseModel):
    """Request payload to look up or initialize a local session."""

    session_id: str | None = Field(default=None, description="Existing session id to resume")
    title: str | None = Field(default=None, description="Title for a new session")


class SessionResponse(BaseModel):
    """Local session metadata returned to callers."""

    session_id: str
    title: str
    created_at: str
    updated_at: str
    message_count: int


# ---------------------------------------------------------------------------
# Conversation schemas
# ---------------------------------------------------------------------------


class ConversationInitRequest(BaseModel):
    """Request payload to create a new conversation within a session."""

    session_id: str = Field(..., description="Owning local session id")
    title: str | None = Field(default=None, description="Optional conversation title")
    dify_conversation_id: str | None = Field(
        default=None, description="External Dify conversation id"
    )


class ConversationUpdateRequest(BaseModel):
    """Request payload to update conversation metadata."""

    title: str | None = Field(default=None, description="New display title")
    status: str | None = Field(default=None, description="active | archived")
    dify_conversation_id: str | None = Field(default=None, description="External Dify conversation id")


class ConversationResponse(BaseModel):
    """Local conversation metadata returned to callers."""

    conversation_id: str
    session_id: str
    title: str
    created_at: str
    updated_at: str
    message_count: int
    dify_conversation_id: str | None = None
    status: str = "active"


# ---------------------------------------------------------------------------
# Message schemas
# ---------------------------------------------------------------------------


class MessageAddRequest(BaseModel):
    """Request payload to persist a single message."""

    conversation_id: str = Field(..., description="Owning conversation id")
    role: str = Field(..., description="user | assistant | system")
    content: str = Field(..., description="Message text content")
    dify_message_id: str | None = Field(
        default=None, description="External Dify message id"
    )
    metadata: dict[str, Any] = Field(
        default_factory=dict, description="Optional extra metadata"
    )


class MessageResponse(BaseModel):
    """A single persisted message."""

    message_id: str
    conversation_id: str
    role: str
    content: str
    created_at: str
    dify_message_id: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class MessageListResponse(BaseModel):
    """Paginated list of messages for a conversation."""

    items: list[MessageResponse]
    total: int
    offset: int = 0
    limit: int = 50


# ---------------------------------------------------------------------------
# Export schemas
# ---------------------------------------------------------------------------


class ExportFormat(str):
    """Supported export formats."""

    JSON = "json"
    MARKDOWN = "markdown"


class ExportRequest(BaseModel):
    """Request payload for conversation export."""

    conversation_id: str = Field(..., description="Conversation to export")
    format: str = Field(default=ExportFormat.JSON, description="Export format: json | markdown")
