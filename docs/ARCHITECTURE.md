# Architecture Overview

## Runtime Topology

- `my-app/` serves the user-facing chat application on port `3000`.
- `Backend/` exposes retrieval APIs on port `8000`.
- `Qdrant` stores vectors on port `6333`.
- `Dify` is optional during local bootstrap and can be connected later.

## Current Bootstrap Scope

The initialized project focuses on local development without requiring LLM access or a running Dify retrieval workflow. The backend includes a fallback retrieval path so the full bootstrap can be validated even before embeddings and remote orchestration are configured.

## Integration Path

1. Frontend calls local proxy routes.
2. Proxy routes call Dify after credentials are configured.
3. Dify invokes the backend retrieval API through External Knowledge.
4. Backend queries Qdrant or falls back to seeded local documents.

## Future Extensions

- Add Qwen embedding generation for document ingestion.
- Add RRF and context-aware search strategies.
- Add GraphRAG and GraphQL support as a later phase.
