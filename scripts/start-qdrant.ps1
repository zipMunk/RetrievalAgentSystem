$ErrorActionPreference = 'Stop'

docker compose up -d qdrant
docker ps --filter "name=retrieval-agent-qdrant"
