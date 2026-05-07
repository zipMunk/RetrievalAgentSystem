# Backend - Minimal FastAPI RAG Service

This backend scaffold provides a minimal but functional retrieval service aligned with the technical solution document.

## Features

- FastAPI app with `/health` endpoint
- Dify External Knowledge compatible endpoint: `POST /api/retrieval`
- Qdrant integration wrapper (`app/db/qdrant_client.py`)
- Local Qwen embedding wrapper (`app/embedding/qwen.py`)
- Ingestion pipeline from text to vectors to Qdrant (`app/pipeline/ingest.py`)
- Structure-aware and token-aware chunking (`app/pipeline/chunking.py`)
- Local in-memory fallback retrieval when Qdrant is unavailable or empty
- Basic tests for health and retrieval endpoints
- Environment-based config with `.env.example`
- Windows-friendly scripts (`scripts/*.ps1`) and POSIX scripts (`scripts/*.sh`)

## Quick start (Windows PowerShell)

```powershell
cd Backend
./scripts/setup_venv.ps1
Copy-Item .env.example .env
./scripts/run_dev.ps1
```

Service default URL: `http://localhost:8000`

## Quick start (POSIX shell)

```bash
cd Backend
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
bash scripts/run_dev.sh
```

## Test

```powershell
./scripts/run_tests.ps1
```

or

```bash
bash scripts/run_tests.sh
```

## Qdrant + Embedding End-to-End Test

Make sure local Qdrant is running and the model exists under `Backend/models/Qwen3-Embedding-0.6B`.

```powershell
& ".\.venv\Scripts\python.exe" -m pytest -v tests/test_qdrant_qwen_e2e.py
```

This test performs the full flow:

1. Embed sample texts with local Qwen
2. Create a disposable Qdrant collection
3. Upsert vectors and payloads
4. Call `POST /api/retrieval`
5. Verify Dify-compatible results come from Qdrant

## Retrieval-Time Adjacent Chunk Expansion

The retrieval layer can expand a matched anchor chunk with adjacent chunks from the same source document when continuity metadata is strong enough.

- `RETRIEVAL_EXPAND_ADJACENT=true`
- `RETRIEVAL_CONTINUITY_THRESHOLD=0.8`
- `RETRIEVAL_MAX_ADJACENT_CHUNKS=1`

This expansion happens after vector retrieval and keeps the API contract unchanged. Expanded records preserve the anchor score while adding:

- `context_expanded`
- `expanded_chunk_indices`
- `anchor_chunk_index`

Use the dedicated test to verify this behavior:

```powershell
& ".\.venv\Scripts\python.exe" -m pytest -v tests/test_retrieval_context_expansion.py
```

## Multi-route Retrieval + RRF Fusion

The retrieval service now supports a multi-route pipeline:

- Dense vector route: Qdrant semantic retrieval
- Lexical route: token-overlap scoring over scanned indexed payloads
- Fusion: Reciprocal Rank Fusion (RRF)

Related settings:

- `RETRIEVAL_ENABLE_MULTI_ROUTE=true`
- `RETRIEVAL_ENABLE_RRF=true`
- `RETRIEVAL_RRF_K=60`
- `RETRIEVAL_LEXICAL_CANDIDATE_LIMIT=100`

`RetrievalSetting` request fields also support route overrides:

- `enable_multi_route`
- `enable_rrf`

When RRF is enabled, response record scores represent fused ranking scores and include route metadata:

- `metadata.rrf_score`
- `metadata.retrieval_routes`

## Manual Local Document Ingestion

You can batch ingest local `.md` and `.txt` files into the configured collection.

```powershell
& ".\.venv\Scripts\python.exe" .\scripts\ingest_local_documents.py .\sample_docs
```

Use `--collection` to override the default target collection during testing:

```powershell
& ".\.venv\Scripts\python.exe" .\scripts\ingest_local_documents.py .\sample_docs --collection documents_test
```

Use `--dry-run` to preview the file scan without writing to Qdrant:

```powershell
& ".\.venv\Scripts\python.exe" .\scripts\ingest_local_documents.py .\sample_docs --dry-run
```

The ingest script now applies smart chunking by default:

- Markdown first splits by heading structure
- Plain text first splits by paragraph structure
- Each structural unit is scored for semantic continuity with adjacent units
- Chunk assembly prefers to break at lower-continuity boundaries while respecting token limits
- Chunk metadata preserves `source_doc_id`, `chunk_index`, `chunk_count`, `section_title`, token counts, and continuity scores

You can override chunking parameters explicitly:

```powershell
& ".\.venv\Scripts\python.exe" .\scripts\ingest_local_documents.py .\sample_docs --chunk-target-tokens 384 --chunk-max-tokens 512 --chunk-overlap-tokens 64
```

## Manual External Source Ingestion (A/B)

You can ingest external A/B sources directly into the configured Qdrant collection.

- A source: open documentation URLs (fetched through Jina Reader)
- B source: OpenAlex paper abstracts

Dry-run example (A + B together):

```powershell
& ".\.venv\Scripts\python.exe" .\scripts\ingest_external_sources.py --source-mode ab --open-doc-url "https://qdrant.tech/documentation/" --openalex-query "retrieval augmented generation" --openalex-max-results 10 --dry-run
```

Actual ingest example:

```powershell
& ".\.venv\Scripts\python.exe" .\scripts\ingest_external_sources.py --source-mode ab --open-doc-url "https://qdrant.tech/documentation/" --openalex-query "retrieval augmented generation" --openalex-max-results 10
```

Use URL file input for A source (one URL per line):

```powershell
& ".\.venv\Scripts\python.exe" .\scripts\ingest_external_sources.py --source-mode a --open-doc-urls-file .\sample_urls.txt
```

## Example request

```bash
curl -X POST "http://localhost:8000/api/retrieval" \
  -H "Content-Type: application/json" \
  -d '{
    "query": "fallback retrieval",
    "retrieval_setting": {"top_k": 5, "score_threshold": 0.0}
  }'
```

## Extensibility hooks (not deeply implemented)

- RRF fusion hook in `app/retrieval/service.py`
- Context-aware retrieval hook in `app/retrieval/service.py`
