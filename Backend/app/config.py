"""Application configuration models and loader."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv
from pydantic import BaseModel


class Settings(BaseModel):
    """Runtime settings loaded from environment variables."""

    app_name: str = "Retrieval Agent Backend"
    app_env: str = "development"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    app_reload: bool = True

    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: str = ""
    qdrant_collection_name: str = "documents"
    qdrant_timeout: float = 2.0
    qdrant_vector_size: int = 1024
    qdrant_grpc_port: int = 6334
    chunk_target_tokens: int = 384
    chunk_max_tokens: int = 512
    chunk_overlap_tokens: int = 64

    retrieval_default_top_k: int = 5
    retrieval_default_score_threshold: float = 0.0
    retrieval_max_top_k: int = 20
    retrieval_enable_multi_route: bool = True
    retrieval_enable_rrf: bool = True
    retrieval_rrf_k: int = 60
    retrieval_lexical_candidate_limit: int = 100
    retrieval_expand_adjacent: bool = True
    retrieval_continuity_threshold: float = 0.8
    retrieval_max_adjacent_chunks: int = 1

    dify_external_api_key: str = ""
    qwen_embedding_model_dir: str = str(Path(__file__).resolve().parents[1] / "models" / "Qwen3-Embedding-0.6B")
    qwen_embedding_max_length: int = 512
    knowledge_base_registry_path: str = str(Path(__file__).resolve().parents[1] / "data" / "knowledge_bases.json")

    # Local persistence (sessions / conversations / messages)
    session_registry_path: str = str(Path(__file__).resolve().parents[1] / "data" / "sessions.json")
    conversation_registry_path: str = str(Path(__file__).resolve().parents[1] / "data" / "conversations.json")
    message_storage_dir: str = str(Path(__file__).resolve().parents[1] / "data" / "messages")


def _read_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""

    load_dotenv()
    return Settings(
        app_name=os.getenv("APP_NAME", "Retrieval Agent Backend"),
        app_env=os.getenv("APP_ENV", "development"),
        app_host=os.getenv("APP_HOST", "0.0.0.0"),
        app_port=int(os.getenv("APP_PORT", "8000")),
        app_reload=_read_bool("APP_RELOAD", True),
        qdrant_url=os.getenv("QDRANT_URL", "http://localhost:6333"),
        qdrant_api_key=os.getenv("QDRANT_API_KEY", ""),
        qdrant_collection_name=os.getenv("QDRANT_COLLECTION_NAME", "documents"),
        qdrant_timeout=float(os.getenv("QDRANT_TIMEOUT", "2.0")),
        qdrant_vector_size=int(os.getenv("QDRANT_VECTOR_SIZE", "1024")),
        qdrant_grpc_port=int(os.getenv("QDRANT_GRPC_PORT", "6334")),
        chunk_target_tokens=int(os.getenv("CHUNK_TARGET_TOKENS", "384")),
        chunk_max_tokens=int(os.getenv("CHUNK_MAX_TOKENS", "512")),
        chunk_overlap_tokens=int(os.getenv("CHUNK_OVERLAP_TOKENS", "64")),
        retrieval_default_top_k=int(os.getenv("RETRIEVAL_DEFAULT_TOP_K", "5")),
        retrieval_default_score_threshold=float(
            os.getenv("RETRIEVAL_DEFAULT_SCORE_THRESHOLD", "0.0")
        ),
        retrieval_max_top_k=int(os.getenv("RETRIEVAL_MAX_TOP_K", "20")),
        retrieval_enable_multi_route=_read_bool("RETRIEVAL_ENABLE_MULTI_ROUTE", True),
        retrieval_enable_rrf=_read_bool("RETRIEVAL_ENABLE_RRF", True),
        retrieval_rrf_k=int(os.getenv("RETRIEVAL_RRF_K", "60")),
        retrieval_lexical_candidate_limit=int(os.getenv("RETRIEVAL_LEXICAL_CANDIDATE_LIMIT", "100")),
        retrieval_expand_adjacent=os.getenv("RETRIEVAL_EXPAND_ADJACENT", "true").lower() == "true",
        retrieval_continuity_threshold=float(os.getenv("RETRIEVAL_CONTINUITY_THRESHOLD", "0.8")),
        retrieval_max_adjacent_chunks=int(os.getenv("RETRIEVAL_MAX_ADJACENT_CHUNKS", "1")),
        dify_external_api_key=os.getenv("DIFY_EXTERNAL_API_KEY", ""),
        qwen_embedding_model_dir=os.getenv(
            "QWEN_EMBEDDING_MODEL_DIR",
            str(Path(__file__).resolve().parents[1] / "models" / "Qwen3-Embedding-0.6B"),
        ),
        qwen_embedding_max_length=int(os.getenv("QWEN_EMBEDDING_MAX_LENGTH", "512")),
        knowledge_base_registry_path=os.getenv(
            "KNOWLEDGE_BASE_REGISTRY_PATH",
            str(Path(__file__).resolve().parents[1] / "data" / "knowledge_bases.json"),
        ),
        session_registry_path=os.getenv(
            "SESSION_REGISTRY_PATH",
            str(Path(__file__).resolve().parents[1] / "data" / "sessions.json"),
        ),
        conversation_registry_path=os.getenv(
            "CONVERSATION_REGISTRY_PATH",
            str(Path(__file__).resolve().parents[1] / "data" / "conversations.json"),
        ),
        message_storage_dir=os.getenv(
            "MESSAGE_STORAGE_DIR",
            str(Path(__file__).resolve().parents[1] / "data" / "messages"),
        ),
    )
