# AGENTS.md - Backend

## Overview

The Backend directory contains the RAG (Retrieval-Augmented Generation) service built with FastAPI. This service implements the External Knowledge API required by Dify and provides custom vector retrieval capabilities.

## Architecture

```
Backend/
├── app/                      # FastAPI application package
│   ├── __init__.py
│   ├── main.py              # Application entry point
│   ├── api/                 # API endpoints
│   │   └── retrieval.py     # /retrieval endpoint (REQUIRED)
│   ├── retrieval/           # Retrieval algorithm implementations
│   │   ├── base.py          # Base retrieval logic (REQUIRED)
│   │   ├── rrf_fusion.py    # RRF fusion (optional)
│   │   └── context_aware.py # Context-aware retrieval (optional)
│   ├── db/                  # Database clients
│   │   └── qdrant_client.py # Qdrant client (REQUIRED)
│   └── core/                # Core utilities
│       └── config.py        # Configuration management
├── tests/                   # Test suite
│   ├── __init__.py
│   ├── test_retrieval.py    # Retrieval endpoint tests
│   └── test_vector_search.py # Vector search tests
├── main.py                  # Entry point (uvicorn entry)
├── requirements.txt         # Python dependencies
├── Dockerfile               # Container configuration
└── .env                     # Environment variables (not in git)
```

## Technology Stack

| Technology | Version | Purpose |
|------------|---------|---------|
| Python | 3.10+ | Programming language |
| FastAPI | 0.100+ | Web framework |
| Uvicorn | 0.23+ | ASGI server |
| Qdrant Client | 1.4+ | Vector database client |
| Pydantic | 2.0+ | Data validation |
| pytest | 7.0+ | Testing framework |
| python-dotenv | 1.0+ | Environment management |
| httpx | 0.24+ | HTTP client |

## Development Workflow

### Environment Setup

```bash
# 1. Create virtual environment
python -m venv .venv

# 2. Activate virtual environment
# On Windows:
.venv\Scripts\activate
# On macOS/Linux:
source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt
```

### Running the Service

```bash
# Development mode (with auto-reload)
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Production mode
uvicorn app.main:app --host 0.0.0.0 --port 8000

# With specific log level
uvicorn app.main:app --reload --log-level info
```

### Running Tests

```bash
# Run all tests
pytest -v

# Run with coverage
pytest -v --cov=app --cov-report=term-missing

# Run specific test file
pytest tests/test_retrieval.py -v

# Run integration tests only
pytest -v -m integration

# Run unit tests only
pytest -v -m "not integration"
```

## External Knowledge API Contract

This service MUST implement the `/retrieval` endpoint according to Dify's External Knowledge API specification.

### Endpoint

```
POST /retrieval
Content-Type: application/json
Authorization: Bearer {api_key}
```

### Request Format

```json
{
  "query": "User query text",
  "knowledge_id": "knowledge-base-id",
  "retrieval_setting": {
    "top_k": 10,
    "score_threshold": 0.5
  },
  "metadata_condition": {
    "filter": {
      "category": "technical_docs"
    }
  }
}
```

### Response Format (REQUIRED)

```json
{
  "records": [
    {
      "content": "Retrieved document content",
      "title": "Document Title",
      "score": 0.95,
      "metadata": {
        "source": "https://example.com/doc1",
        "category": "technical_docs"
      }
    }
  ]
}
```

### Implementation Template

```python
from fastapi import FastAPI, HTTPException, Header
from pydantic import BaseModel, Field
from typing import Optional, List
import os

app = FastAPI(title="RAG Retrieval Service")

class RetrievalRequest(BaseModel):
    query: str
    knowledge_id: Optional[str] = None
    retrieval_setting: dict = Field(default_factory=dict)
    metadata_condition: Optional[dict] = None

class Record(BaseModel):
    content: str
    title: str
    score: float
    metadata: Optional[dict] = None

class RetrievalResponse(BaseModel):
    records: List[Record]

@app.post("/retrieval", response_model=RetrievalResponse)
async def retrieval(
    request: RetrievalRequest,
    authorization: Optional[str] = Header(None)
):
    """
    External Knowledge API endpoint for Dify.
    
    This endpoint receives queries from Dify's Knowledge Retrieval node
    and returns relevant documents from the vector database.
    """
    # Validate API key if configured
    expected_key = os.getenv("DIFY_API_KEY", "")
    if expected_key and authorization:
        token = authorization.replace("Bearer ", "")
        if token != expected_key:
            raise HTTPException(status_code=401, detail="Invalid API key")
    
    # Extract retrieval settings
    top_k = request.retrieval_setting.get("top_k", 10)
    score_threshold = request.retrieval_setting.get("score_threshold", 0.5)
    
    # Perform vector search
    results = await search_vectors(
        query=request.query,
        top_k=top_k,
        score_threshold=score_threshold,
        knowledge_id=request.knowledge_id
    )
    
    return RetrievalResponse(records=results)

@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy"}
```

## Environment Variables

Create a `.env` file in the Backend directory with the following variables:

```bash
# Dify Configuration
DIFY_API_KEY=your-dify-api-key

# Qdrant Configuration
QDRANT_URL=http://localhost:6333
QDRANT_API_KEY=your-qdrant-api-key  # Optional, if authentication is enabled

# Application Configuration
APP_HOST=0.0.0.0
APP_PORT=8000
LOG_LEVEL=info

# Embedding Model (if using local embeddings)
EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
EMBEDDING_DEVICE=cpu

# Optional: RRF Fusion Settings
RRF_K=60  # RRF constant
ENABLE_RRF=false  # Enable RRF fusion

# Optional: Context-Aware Settings
ENABLE_CONTEXT_AWARE=false
MAX_CONTEXT_LENGTH=4096
```

## Coding Conventions

### Python Style

- Follow PEP 8 style guide
- Use type hints on all function signatures
- Use Pydantic models for API request/response schemas
- Maximum line length: 100 characters
- Use 4 spaces for indentation

### FastAPI Patterns

```python
# Use dependency injection for shared resources
from fastapi import Depends

async def get_qdrant_client() -> QdrantClient:
    """Dependency for Qdrant client."""
    client = QdrantClient(url=os.getenv("QDRANT_URL"))
    try:
        yield client
    finally:
        client.close()

@app.post("/retrieval")
async def retrieval(
    request: RetrievalRequest,
    client: QdrantClient = Depends(get_qdrant_client)
):
    # Use injected client
    pass
```

### Error Handling

```python
from fastapi import HTTPException

@app.post("/retrieval")
async def retrieval(request: RetrievalRequest):
    try:
        results = await search_vectors(...)
        return RetrievalResponse(records=results)
    except QdrantException as e:
        raise HTTPException(status_code=503, detail=f"Vector database error: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal error: {str(e)}")
```

## Fallback Operation (Without Dify)

The service can operate in standalone mode for testing and development:

```python
# Direct query endpoint for testing
@app.post("/search")
async def direct_search(
    query: str,
    top_k: int = 10,
    client: QdrantClient = Depends(get_qdrant_client)
):
    """
    Direct search endpoint for testing without Dify.
    Returns raw search results.
    """
    results = await search_vectors(
        query=query,
        top_k=top_k,
        score_threshold=0.0,
        client=client
    )
    return {"query": query, "results": results}
```

## Testing Guidelines

### Test Structure

```python
# tests/test_retrieval.py
import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

class TestRetrievalEndpoint:
    """Tests for the /retrieval endpoint."""
    
    def test_retrieval_success(self):
        """Test successful retrieval."""
        response = client.post("/retrieval", json={
            "query": "test query",
            "retrieval_setting": {"top_k": 5}
        })
        assert response.status_code == 200
        assert "records" in response.json()
    
    def test_retrieval_with_auth(self):
        """Test retrieval with API key authentication."""
        response = client.post(
            "/retrieval",
            json={"query": "test"},
            headers={"Authorization": "Bearer invalid-key"}
        )
        assert response.status_code == 401
    
    @pytest.mark.integration
    def test_retrieval_with_qdrant(self):
        """Integration test with actual Qdrant."""
        # Requires running Qdrant instance
        pass
```

### Mocking External Services

```python
# tests/conftest.py
import pytest
from unittest.mock import Mock, patch

@pytest.fixture
def mock_qdrant_client():
    """Mock Qdrant client for unit tests."""
    mock_client = Mock()
    mock_client.search.return_value = [
        Mock(id="1", score=0.9, payload={"content": "test", "title": "Test"})
    ]
    return mock_client
```

## Docker Deployment

### Dockerfile

```dockerfile
FROM python:3.10-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application
COPY . .

# Expose port
EXPOSE 8000

# Run application
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### Building and Running

```bash
# Build image
docker build -t rag-service:latest .

# Run container
docker run -d \
  --name rag-service \
  -p 8000:8000 \
  --env-file .env \
  --network dify-network \
  rag-service:latest
```

## API Documentation

When the service is running, interactive API documentation is available at:

- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`
- OpenAPI JSON: `http://localhost:8000/openapi.json`

## References

- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [Pydantic Documentation](https://docs.pydantic.dev/)
- [Qdrant Python Client](https://qdrant.tech/documentation/concepts/
)
- [Dify External Knowledge API](https://docs.dify.ai/guides/knowledge-base/external-knowledge-api)
