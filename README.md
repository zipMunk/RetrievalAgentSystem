# Retrieval Agent System

A local document retrieval service for Dify chat applications. A user can upload a document, ask a question in the Next.js chat interface, and inspect the passages used to answer it. FastAPI handles indexing and retrieval, Qdrant stores the vectors, and Dify generates the answer.

## From document to answer

1. **Index the document.** The ingestion pipeline splits Markdown, plain text, and PDF content into sections, then builds overlapping chunks within a token budget. It records chunk order and continuity so that retrieval can recover context across a chunk boundary. [Chunking implementation](Backend/app/pipeline/chunking.py)
2. **Retrieve passages.** The service embeds the query with a local Qwen3-Embedding-0.6B model and searches Qdrant. A knowledge-base ID can select a collection. Optional lexical search adds a second candidate list, reciprocal rank fusion combines the rankings, and adjacent-chunk expansion can restore surrounding text from the same source. [Retrieval service](Backend/app/retrieval/service.py)
3. **Show the evidence.** The Next.js chat route adds the retrieved passages to the question sent to Dify. It attaches source records to the final event in the streamed response so the interface can display them alongside the answer. [Chat route](my-app/app/api/chat-messages/route.ts)

## Try the retrieval API

From the repository root in Windows PowerShell, use Python 3.10 or later to create the backend environment and start FastAPI.

```powershell
cd Backend
.\scripts\setup_venv.ps1
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
```

In a second terminal, request a passage about Qdrant.

```powershell
$body = @{ query = "Qdrant integration"; retrieval_setting = @{ top_k = 1 } } | ConvertTo-Json
(Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/retrieval -ContentType application/json -Body $body).records
```

Each record includes a title, passage, score, and metadata. On a fresh checkout the service can answer from two built-in sample passages. A result with `metadata.source` set to `local-memory` identifies this fallback.

## Use your own documents

Start Qdrant with Docker Compose from the repository root. Then run the following commands to download the embedding model and index the included sample documents.

```powershell
docker compose up -d qdrant
cd Backend
.\.venv\Scripts\python.exe scripts/download_qwen_embedding.py
.\.venv\Scripts\python.exe scripts/ingest_local_documents.py sample_docs
```

Restart FastAPI after downloading the model, then repeat the query. The backend also exposes `POST /retrieval` for Dify's External Knowledge API. Collection, embedding, and retrieval settings are listed in the [backend configuration example](Backend/.env.example).

For the chat UI, configure a Dify application and its model provider. From `my-app/`, copy `.env.example` to `.env.local`, set the app ID, server-side `DIFY_API_KEY`, `DIFY_API_URL`, and `BACKEND_URL`, then run `npm install` and `npm run dev`. Open `http://localhost:3000` for chat or `/knowledge-bases` to manage documents. The frontend is adapted from [langgenius/webapp-conversation](https://github.com/langgenius/webapp-conversation).

## Verification

With Qdrant, FastAPI, and Next.js running, execute `./scripts/smoke-test.ps1` from the repository root to check health and retrieval through the frontend proxy. The [backend tests](Backend/tests) cover chunk boundaries, adjacent-context expansion, knowledge-base operations, and conversation persistence.
