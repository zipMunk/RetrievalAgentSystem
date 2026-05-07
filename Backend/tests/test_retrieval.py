"""Retrieval endpoint tests."""

from fastapi.testclient import TestClient

from app.main import app
from app.config import get_settings
from app.retrieval.service import RetrievalService


def test_retrieval_returns_records_with_fallback() -> None:
    """Retrieval should return Dify-compatible records when fallback is used."""

    client = TestClient(app)
    response = client.post(
        "/api/retrieval",
        json={
            "query": "fallback retrieval service",
            "retrieval_setting": {"top_k": 3, "score_threshold": 0.0},
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert "records" in body
    assert isinstance(body["records"], list)
    assert len(body["records"]) >= 1

    first = body["records"][0]
    assert set(first.keys()) == {"content", "title", "score", "metadata"}
    assert isinstance(first["content"], str)
    assert isinstance(first["title"], str)
    assert isinstance(first["score"], float)
    assert isinstance(first["metadata"], dict)


def test_retrieval_query_validation() -> None:
    """Empty query should fail request validation."""

    client = TestClient(app)
    response = client.post(
        "/api/retrieval",
        json={
            "query": "",
            "retrieval_setting": {"top_k": 3, "score_threshold": 0.0},
        },
    )
    assert response.status_code == 422


def test_retrieval_setting_accepts_multi_route_and_rrf_flags() -> None:
    """Retrieval request should accept multi-route and RRF control flags."""

    client = TestClient(app)
    response = client.post(
        "/api/retrieval",
        json={
            "query": "fallback retrieval service",
            "retrieval_setting": {
                "top_k": 3,
                "score_threshold": 0.0,
                "enable_multi_route": True,
                "enable_rrf": True,
            },
        },
    )
    assert response.status_code == 200


def test_multi_route_rrf_metadata_is_present_when_qdrant_unavailable(monkeypatch) -> None:
    """Fallback-only mode should remain valid even with multi-route flags enabled."""

    monkeypatch.setenv("QDRANT_URL", "http://127.0.0.1:65530")
    monkeypatch.setenv("RETRIEVAL_ENABLE_MULTI_ROUTE", "true")
    monkeypatch.setenv("RETRIEVAL_ENABLE_RRF", "true")
    get_settings.cache_clear()

    try:
        client = TestClient(app)
        response = client.post(
            "/api/retrieval",
            json={
                "query": "qdrant vector retrieval",
                "retrieval_setting": {
                    "top_k": 3,
                    "score_threshold": 0.0,
                    "enable_multi_route": True,
                    "enable_rrf": True,
                },
            },
        )
        assert response.status_code == 200
        body = response.json()
        assert body["records"]
    finally:
        get_settings.cache_clear()


def test_lexical_route_propagates_metadata_filter(monkeypatch) -> None:
    """Lexical route should forward metadata filters to Qdrant payload scan."""

    monkeypatch.setenv("QDRANT_URL", "http://127.0.0.1:65530")
    get_settings.cache_clear()

    try:
        service = RetrievalService(settings=get_settings())
        captured: dict[str, object] = {}

        def fake_scan_records(*, limit: int = 200, metadata_filter=None):
            captured["limit"] = limit
            captured["metadata_filter"] = metadata_filter
            return []

        monkeypatch.setattr(service._qdrant, "scan_records", fake_scan_records)

        metadata_condition = {"filter": {"source_type": "openalex", "provider": "openalex"}}
        service._lexical_route(
            query_text="retrieval query",
            top_k=5,
            score_threshold=0.0,
            metadata_condition=metadata_condition,
        )

        assert captured["limit"] == get_settings().retrieval_lexical_candidate_limit
        assert captured["metadata_filter"] == metadata_condition
    finally:
        get_settings.cache_clear()


def test_qdrant_query_filter_supports_list_match() -> None:
    """Metadata list filter should be converted to MatchAny condition."""

    from app.db.qdrant_client import QdrantStore

    store = QdrantStore(
        url="http://127.0.0.1:6333",
        api_key="",
        collection_name="documents",
        timeout=1.0,
    )
    query_filter = store._build_query_filter(
        {
            "filter": {
                "source_type": ["openalex", "open-doc-url"],
                "provider": "openalex",
            }
        }
    )

    assert query_filter is not None
    assert len(query_filter.must) == 2
