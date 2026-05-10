"""Retrieval endpoint tests."""

import json

from fastapi.testclient import TestClient

from app.main import app
from app.config import Settings, get_settings
from app.retrieval.service import RetrievalService
from app.schemas import RetrievalRequest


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


def test_retrieval_root_path_returns_records_with_fallback() -> None:
    """Dify default /retrieval path should return Dify-compatible records."""

    get_settings.cache_clear()
    client = TestClient(app)
    response = client.post(
        "/retrieval",
        json={
            "query": "fallback retrieval service",
            "retrieval_setting": {"top_k": 3, "score_threshold": 0.0},
        },
        headers={"Authorization": f"Bearer {get_settings().dify_external_api_key}"} if get_settings().dify_external_api_key else None,
    )

    assert response.status_code == 200
    body = response.json()
    assert "records" in body
    assert isinstance(body["records"], list)
    assert len(body["records"]) >= 1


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


def test_retrieval_root_path_requires_bearer_token_when_configured(monkeypatch) -> None:
    """Root retrieval path should enforce bearer auth when configured."""

    monkeypatch.setenv("DIFY_EXTERNAL_API_KEY", "test-secret")
    get_settings.cache_clear()

    try:
        client = TestClient(app)
        payload = {
            "query": "fallback retrieval service",
            "retrieval_setting": {"top_k": 3, "score_threshold": 0.0},
        }

        missing = client.post("/retrieval", json=payload)
        invalid = client.post(
            "/retrieval",
            json=payload,
            headers={"Authorization": "Bearer wrong-secret"},
        )
        valid = client.post(
            "/retrieval",
            json=payload,
            headers={"Authorization": "Bearer test-secret"},
        )

        assert missing.status_code == 401
        assert invalid.status_code == 401
        assert valid.status_code == 200
    finally:
        get_settings.cache_clear()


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


def test_retrieval_routes_match_local_knowledge_base_alias(tmp_path) -> None:
    """Dify-side IDs can be mapped locally through knowledge-base aliases."""

    registry_path = tmp_path / "knowledge_bases.json"
    registry_path.write_text(
        json.dumps(
            [
                {
                    "id": "local-kb-1",
                    "slug": "software-engineering",
                    "name": "Software Engineering",
                    "collection_name": "kb_software_engineering",
                    "aliases": ["2", "dify-dataset-2"],
                    "chunk_count": 12,
                    "status": "ready",
                    "updated_at": "2026-05-10T00:00:00+00:00",
                }
            ]
        ),
        encoding="utf-8",
    )
    service = RetrievalService(
        Settings(
            knowledge_base_registry_path=str(registry_path),
            qwen_embedding_model_dir="",
            qdrant_collection_name="documents",
        )
    )

    routes = service._resolve_collection_routes("2")

    assert len(routes) == 1
    assert routes[0].collection_name == "kb_software_engineering"
    assert routes[0].match_type == "matched"


def test_retrieval_routes_unknown_knowledge_id_searches_all_ready_local_kbs(tmp_path) -> None:
    """Unknown Dify IDs should fan out to all ready local KB collections before default."""

    registry_path = tmp_path / "knowledge_bases.json"
    registry_path.write_text(
        json.dumps(
            [
                {
                    "id": "local-kb-empty",
                    "slug": "empty",
                    "name": "Empty",
                    "collection_name": "kb_empty",
                    "chunk_count": 0,
                    "status": "empty",
                    "updated_at": "2026-05-10T00:00:00+00:00",
                },
                {
                    "id": "local-kb-alpha",
                    "slug": "alpha",
                    "name": "Alpha",
                    "collection_name": "kb_alpha",
                    "chunk_count": 2,
                    "status": "ready",
                    "updated_at": "2026-05-10T00:01:00+00:00",
                },
                {
                    "id": "local-kb-beta",
                    "slug": "beta",
                    "name": "Beta",
                    "collection_name": "kb_beta",
                    "chunk_count": 3,
                    "status": "ready",
                    "updated_at": "2026-05-10T00:02:00+00:00",
                },
            ]
        ),
        encoding="utf-8",
    )
    service = RetrievalService(
        Settings(
            knowledge_base_registry_path=str(registry_path),
            qwen_embedding_model_dir="",
            qdrant_collection_name="documents",
        )
    )

    routes = service._resolve_collection_routes("unknown-dify-id")

    assert [route.collection_name for route in routes] == ["kb_beta", "kb_alpha", "documents"]
    assert [route.match_type for route in routes] == ["all-local", "all-local", "default"]


def test_retrieval_merges_results_from_all_ready_local_kbs(tmp_path, monkeypatch) -> None:
    """Fallback local fan-out should merge and rank records across collections."""

    registry_path = tmp_path / "knowledge_bases.json"
    registry_path.write_text(
        json.dumps(
            [
                {
                    "id": "local-kb-alpha",
                    "slug": "alpha",
                    "name": "Alpha",
                    "collection_name": "kb_alpha",
                    "chunk_count": 2,
                    "status": "ready",
                    "updated_at": "2026-05-10T00:01:00+00:00",
                },
                {
                    "id": "local-kb-beta",
                    "slug": "beta",
                    "name": "Beta",
                    "collection_name": "kb_beta",
                    "chunk_count": 3,
                    "status": "ready",
                    "updated_at": "2026-05-10T00:02:00+00:00",
                },
            ]
        ),
        encoding="utf-8",
    )
    service = RetrievalService(
        Settings(
            knowledge_base_registry_path=str(registry_path),
            qwen_embedding_model_dir="",
            qdrant_collection_name="documents",
        )
    )

    class FakeEmbedder:
        def encode(self, texts):
            return [[0.1, 0.2, 0.3] for _ in texts]

    class FakeQdrantStore:
        def __init__(self, collection_name: str) -> None:
            self.collection_name = collection_name

        def is_collection_ready(self) -> bool:
            return True

        def search(self, **kwargs):
            return {
                "kb_alpha": [
                    {
                        "title": "Alpha result",
                        "content": "Alpha local KB content.",
                        "score": 0.7,
                        "metadata": {"source_doc_id": "alpha", "chunk_index": 0},
                    }
                ],
                "kb_beta": [
                    {
                        "title": "Beta result",
                        "content": "Beta local KB content.",
                        "score": 0.9,
                        "metadata": {"source_doc_id": "beta", "chunk_index": 0},
                    }
                ],
                "documents": [
                    {
                        "title": "Default result",
                        "content": "Default collection content.",
                        "score": 0.1,
                        "metadata": {"source_doc_id": "default", "chunk_index": 0},
                    }
                ],
            }.get(self.collection_name, [])

    service._embedder = FakeEmbedder()
    monkeypatch.setattr(
        service,
        "_build_qdrant_store",
        lambda collection_name: FakeQdrantStore(collection_name),
    )

    records = service.retrieve(
        RetrievalRequest(
            query="local knowledge",
            knowledge_id="unknown-dify-id",
            retrieval_setting={
                "top_k": 2,
                "score_threshold": 0.0,
                "enable_multi_route": False,
                "expand_adjacent": False,
            },
        )
    )

    assert [record["title"] for record in records] == ["Beta result", "Alpha result"]
    assert records[0]["metadata"]["retrieval_collection_name"] == "kb_beta"
    assert records[0]["metadata"]["retrieval_collection_match_type"] == "all-local"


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
            qdrant_store=service._qdrant,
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


def test_qdrant_query_filter_supports_official_metadata_conditions() -> None:
    """Official Dify metadata_condition structure should map to Qdrant filters."""

    from app.db.qdrant_client import QdrantStore

    store = QdrantStore(
        url="http://127.0.0.1:6333",
        api_key="",
        collection_name="documents",
        timeout=1.0,
    )
    query_filter = store._build_query_filter(
        {
            "logical_operator": "and",
            "conditions": [
                {
                    "name": "provider",
                    "comparison_operator": "is",
                    "value": "openalex",
                },
                {
                    "name": "year",
                    "comparison_operator": "≥",
                    "value": 2024,
                },
            ],
        }
    )

    assert query_filter is not None
    assert len(query_filter.must) == 2


def test_qdrant_query_filter_supports_official_or_conditions() -> None:
    """Official OR metadata conditions should map to Qdrant should clauses."""

    from app.db.qdrant_client import QdrantStore

    store = QdrantStore(
        url="http://127.0.0.1:6333",
        api_key="",
        collection_name="documents",
        timeout=1.0,
    )
    query_filter = store._build_query_filter(
        {
            "logical_operator": "or",
            "conditions": [
                {
                    "name": "provider",
                    "comparison_operator": "is",
                    "value": "openalex",
                },
                {
                    "name": "source_type",
                    "comparison_operator": "in",
                    "value": ["open-doc-url", "openalex"],
                },
            ],
        }
    )

    assert query_filter is not None
    assert len(query_filter.should) == 2
