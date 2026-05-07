# Retrieval Agent System

Retrieval Agent System is a local-first scaffold for a Dify-based intelligent retrieval application. The project includes a Next.js frontend derived from `langgenius/webapp-conversation`, a FastAPI backend for custom retrieval, and a local Qdrant vector database for offline development and smoke testing.

## Project Structure

```text
RetrievalAgentSystem/
├── Backend/                # FastAPI retrieval service
├── my-app/                 # Next.js frontend template
├── docker-compose.yml      # Local infrastructure (Qdrant)
├── scripts/                # Start, test, and smoke test entry points
├── docs/                   # Architecture and deployment notes
└── qdrant_storage/         # Optional bind mount data directory if needed
```

## Services

- Frontend: `http://localhost:3000`
- Backend: `http://localhost:8000`
- Qdrant: `http://localhost:6333`
- Dify: optional, configured later with your own API keys and Docker stack

## Quick Start

### Option A: Start All Services at Once (Recommended)

```powershell
./scripts/start-all.ps1
```

This opens terminal windows for each service and starts them in order.

### Option B: Start Services Individually

```powershell
# Terminal 1: Start Qdrant
./scripts/start-qdrant.ps1

# Terminal 2: Start Backend
./scripts/start-backend.ps1

# Terminal 3: Start Frontend
./scripts/start-frontend.ps1
```

### Verify Services are Running

```powershell
# Smoke test (health check)
./scripts/smoke-test.ps1

# End-to-end integration test (optional)
./scripts/retrieval-e2e-test.ps1
```

Open `http://localhost:3000` to access the chat interface.

## Required User-Supplied Configuration

Leave the following values empty until you are ready to integrate with external services:

- Dify API base URL
- Dify app ID and API key
- LLM provider API key
- Optional Hugging Face token for gated model downloads

## Testing

### Smoke Tests (Automated Health Checks)

**Basic Smoke Test** - Validates all critical services and the retrieval integration path:
```powershell
./scripts/smoke-test.ps1
```

Checks:
1. Qdrant health (localhost:6333)
2. Backend health endpoint (localhost:8000/health)
3. Backend `/api/retrieval` endpoint directly
4. **Frontend proxy `/api/retrieval` endpoint** (validates the integrated path)

**E2E Integration Test** - Additional detailed validation of the complete retrieval path:
```powershell
./scripts/retrieval-e2e-test.ps1
```

Checks: Backend `/api/retrieval`, Frontend proxy `/api/retrieval`, and response structure

### Unit Tests

- Backend unit and API tests: `./scripts/test-backend.ps1`
- Frontend validation: `./scripts/test-frontend.ps1`

## Integration Path

The local development stack implements the following data flow:

```
User Query (Frontend UI at localhost:3000)
         ↓
   POST /api/retrieval (Next.js proxy route)
         ↓
   POST http://localhost:8000/api/retrieval (Backend FastAPI)
         ↓
   Vector Search in Qdrant (localhost:6333)
         ↓
   Retrieved Documents with Scores
         ↓
   Response back through proxy
         ↓
   Rendered in Chat Interface
```

This integration enables:
- **Local development** without Dify (uses fallback retrieval mode)
- **Custom retrieval algorithms** implemented in Backend (`app/retrieval/`)
- **Vector search** via local Qdrant database
- **Gradual integration** with Dify when ready
