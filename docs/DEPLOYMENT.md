# Deployment Notes

## Local Development

1. Start Qdrant with Docker.
2. Create the backend virtual environment.
3. Install frontend dependencies.
4. Provide Dify and LLM credentials only when needed.

## Dify Integration Later

You still need to provide the following values before enabling real Dify traffic:

- `DIFY_API_BASE`
- `DIFY_APP_ID`
- `DIFY_APP_KEY`
- Any model provider keys configured in your Dify deployment

## Embedding Model Recommendation

For local testing, prefer a lightweight Qwen embedding model such as `Qwen/Qwen3-Embedding-0.6B` or a GGUF quantized variant. This keeps local resource usage manageable while allowing ingestion and vector search experiments.
