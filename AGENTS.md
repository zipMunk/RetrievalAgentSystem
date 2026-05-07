# AGENTS.md - Project Root

## Project Overview

Smart Retrieval Agent System - A hybrid architecture RAG (Retrieval-Augmented Generation) system based on Dify platform with local deployment.

This is a **non-invasive system-level secondary development** project that reuses Dify's core capabilities (LLM invocation and workflow orchestration) while implementing custom retrieval algorithms through the External Knowledge API.

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        Local Development Environment                         │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │                      Next.js Frontend (localhost:3000)                │    │
│  │  ├── Chat interface components                                       │    │
│  │  ├── Knowledge base management pages                                 │    │
│  │  └── API Routes (proxy layer)                                        │    │
│  │                                                                       │    │
│  │  npm run dev / npm run build && npm start                             │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                      │                                      │
│                                      ▼                                      │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │   RAG Service (localhost:8000)              │    │
│  │   • /retrieval API endpoint implementation                           │    │
│  │   • Vector retrieval logic                                           │    │
│  │   • RRF fusion [optional]                                            │    │
│  │   • Context-aware retrieval [optional]                               │    │
│  │                                                                       │    │
│  │   uvicorn main:app --reload --port 8000                              │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                      │                                      │
│                                      ▼                                      │
│  ┌─────────────────────┐    ┌─────────────────────────────────────────┐    │
│  │   Qdrant (Local)     │    │   Dify (Docker Compose)                │    │
│  │   localhost:6333    │    │   • Web: localhost:80                   │    │
│  │   (Vector Database)  │    │   • API: localhost:5001                │    │
│  │                      │    │   • PostgreSQL + Redis + Weaviate      │    │
│  │   Or Weaviate Local  │    │   • External Knowledge API             │    │
│  │                      │    │   • Workflow Orchestration             │    │
│  └─────────────────────┘    └─────────────────────────────────────────┘    │
│                                                                             │
│  【Must Implement】  【Optional】  【Dify or Self-built】  【Use Dify】        │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Directory Structure

```
RetrievalAgentSystem/
├── AGENTS.md                  # This file - root project guide
├── docker-compose.yml         # Docker orchestration configuration
├── scripts/                   # Service startup and testing scripts
│   ├── start-all.ps1          # One-click startup (all services)
│   ├── start-qdrant.ps1       # Start Qdrant vector database
│   ├── start-backend.ps1      # Start FastAPI backend
│   ├── start-frontend.ps1     # Start Next.js frontend
│   ├── smoke-test.ps1         # Quick health and integration check
│   └── retrieval-e2e-test.ps1 # Detailed end-to-end integration test
│
├── Backend/                   # Python FastAPI backend (RAG service)
│   ├── AGENTS.md             # Backend-specific instructions
│   ├── app/                  # FastAPI application
│   ├── retrieval/            # Retrieval algorithm implementations
│   ├── db/                   # Vector database clients
│   ├── main.py               # Application entry point
│   ├── requirements.txt      # Python dependencies
│   └── Dockerfile            # Container configuration
│
├── my-app/                    # Next.js frontend application
│   ├── AGENTS.md             # Frontend-specific instructions
│   ├── app/                  # Next.js App Router
│   ├── components/           # React components
│   ├── service/              # API service layer
│   ├── config/               # Configuration files
│   └── package.json          # Node.js dependencies
│
├── dify/                      # Dify local deployment (optional)
│   └── docker/               # Dify Docker configuration
│
├── qdrant_storage/            # Qdrant data persistence
│
└── docs/                      # Documentation
    ├── ARCHITECTURE.md       # Architecture design document
    ├── API.md                # API documentation
    └── DEPLOYMENT.md         # Deployment guide
```

## Component Delegation Matrix

| Component | Responsibility | Implementation Status | Notes |
|-----------|---------------|----------------------|-------|
| **Frontend (Next.js)** | Chat UI, knowledge base management, API proxy | Must implement | localhost:3000 |
| **RAG Service (FastAPI)** | /retrieval endpoint, vector retrieval | Must implement | localhost:8000 |
| **Qdrant** | Vector storage and similarity search | Must implement | localhost:6333 |
| **Dify** | LLM invocation, workflow orchestration, chat history | Use Dify | Docker deployment |
| **PostgreSQL** | Chat history, metadata storage | Use Dify | Docker deployment |
| **Redis** | Caching, message queue | Use Dify | Docker deployment |

Legend:
- Must implement: Core functionality that requires custom coding
- Optional: Enhancement features that can be implemented as needed
- Dify or Self-built: Can use Dify's built-in features or build your own
- Use Dify: Fully utilize local Dify services

## Environment Setup

### Prerequisites

- Docker Desktop (installed and running)
- Node.js 18+ and npm/pnpm
- Python 3.10+
- Minimum 8GB RAM (recommended 16GB)

### Port Allocation

| Service | Port | Description |
|---------|------|-------------|
| Next.js Frontend | 3000 | User interface |
| FastAPI Backend | 8000 | Retrieval API service |
| Dify Web | 80 | Dify web interface |
| Dify API | 5001 | Dify API endpoint |
| Qdrant HTTP | 6333 | Vector database HTTP API |
| Qdrant gRPC | 6334 | Vector database gRPC API |
| PostgreSQL | 5432 | Relational database |
| Redis | 6379 | Cache and message queue |

## Workflow

### Core Data Flow

```
User Query
    │
    ▼
┌─────────────────────────────────────┐
│  Next.js Frontend (localhost:3000)  │
│  1. Receive user input               │
│  2. Call API Routes                  │
└─────────────────────────────────────┘
    │
    ▼
┌─────────────────────────────────────┐
│  Dify Workflow (Chatflow)           │
│  3. Knowledge Retrieval node         │
│     calls External Knowledge API     │
└─────────────────────────────────────┘
    │
    ▼
┌─────────────────────────────────────┐
│  RAG Service (localhost:8000)       │
│  4. Execute custom retrieval         │
│  5. Return {records: [...]}          │
└─────────────────────────────────────┘
    │
    ▼
┌─────────────────────────────────────┐
│  Dify Workflow (Continue)           │
│  6. LLM node generates response      │
│  7. Return result to user            │
└─────────────────────────────────────┘
```

### Startup Sequence

```bash
# 1. Start Dify services (Docker)
cd dify/docker
docker compose up -d
cd ../..

# 2. Start Qdrant (if not included in docker-compose)
docker run -d --name qdrant \
  -p 6333:6333 \
  -p 6334:6334 \
  -v $(pwd)/qdrant_storage:/qdrant/storage \
  qdrant/qdrant:latest

# 3. Start RAG service
cd Backend
uvicorn main:app --reload --port 8000

# 4. Start frontend
cd my-app
npm run dev
```

## Development Guidelines

### Code Organization

1. **Backend** (`Backend/`): All Python code for the RAG service
   - Follow FastAPI patterns
   - Use Pydantic for data validation
   - Implement proper error handling

2. **Frontend** (`my-app/`): All Next.js/React code
   - Use TypeScript for type safety
   - Follow Next.js 14 App Router conventions
   - Use Tailwind CSS for styling

### Key Configuration Files

| File | Purpose | Notes |
|------|---------|-------|
| `docker-compose.yml` | Service orchestration | Defines all Docker services |
| `Backend/.env` | Backend environment | API keys, database URLs |
| `my-app/.env.local` | Frontend environment | Dify API configuration |

### Common Commands

```powershell
# Start all services
./scripts/start-all.ps1

# Start services individually
./scripts/start-qdrant.ps1
./scripts/start-backend.ps1
./scripts/start-frontend.ps1

# Run verification tests
./scripts/smoke-test.ps1
./scripts/retrieval-e2e-test.ps1

# View logs
docker compose logs -f api      # Dify API
docker compose logs -f worker   # Dify Worker
docker logs qdrant              # Qdrant

# Health checks
curl http://localhost:8000/health      # RAG service
curl http://localhost:6333/healthz     # Qdrant
curl http://localhost:5001/health      # Dify API
```

## Optional Features

### Phase 2: Enhanced Retrieval (Optional)

- RRF (Reciprocal Rank Fusion) for hybrid retrieval
- Query rewriting for better results
- Context-aware retrieval
- Re-ranking models

### Phase 3: GraphRAG (Optional)

- Knowledge graph integration
- Entity extraction and linking
- Multi-hop reasoning
- Graph visualization

See the technical solution document for detailed implementation guidelines.

## Troubleshooting

### Common Issues

1. **Port conflicts**: Ensure ports 3000, 8000, 80, 5001, 6333, 5432, 6379 are available
2. **Memory issues**: Docker Desktop requires at least 8GB RAM allocation
3. **Dify not starting**: Check docker compose logs for dependency issues
4. **API connection errors**: Verify service startup order and network connectivity

### Logs Location

- Dify logs: `docker compose logs`
- Qdrant logs: `docker logs qdrant`
- Backend logs: Console output (when running with --reload)
- Frontend logs: Browser console and terminal

## References

- [Dify Documentation](https://docs.dify.ai/)
- [External Knowledge API](https://docs.dify.ai/guides/knowledge-base/external-knowledge-api)
- [Qdrant Documentation](https://qdrant.tech/documentation/)
- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [Next.js Documentation](https://nextjs.org/docs)
