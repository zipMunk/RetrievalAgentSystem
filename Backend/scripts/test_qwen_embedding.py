from __future__ import annotations

import json
import os
from pathlib import Path

import torch
import torch.nn.functional as F
from transformers import AutoModel, AutoTokenizer


MODEL_DIRNAME = "Qwen3-Embedding-0.6B"


def last_token_pool(last_hidden_states: torch.Tensor, attention_mask: torch.Tensor) -> torch.Tensor:
    left_padding = bool((attention_mask[:, -1].sum() == attention_mask.shape[0]).item())
    if left_padding:
        return last_hidden_states[:, -1]

    batch_indices = torch.arange(last_hidden_states.shape[0], device=last_hidden_states.device)
    sequence_lengths = attention_mask.sum(dim=1) - 1
    return last_hidden_states[batch_indices, sequence_lengths]


def main() -> None:
    project_root = Path(__file__).resolve().parents[1]
    model_dir = project_root / "models" / MODEL_DIRNAME
    cache_dir = project_root / "models" / ".hf-cache"

    os.environ["HF_HOME"] = str(cache_dir)
    os.environ["HUGGINGFACE_HUB_CACHE"] = str(cache_dir)
    os.environ["TRANSFORMERS_CACHE"] = str(cache_dir)

    tokenizer = AutoTokenizer.from_pretrained(model_dir, trust_remote_code=True)
    model = AutoModel.from_pretrained(model_dir, trust_remote_code=True)
    model.eval()

    texts = [
        "Qdrant is a vector database for semantic search.",
        "FastAPI is used for the retrieval service in this project.",
    ]

    inputs = tokenizer(
        texts,
        padding=True,
        truncation=True,
        max_length=512,
        return_tensors="pt",
    )

    with torch.no_grad():
        outputs = model(**inputs)
        embeddings = last_token_pool(outputs.last_hidden_state, inputs["attention_mask"])
        embeddings = F.normalize(embeddings, p=2, dim=1)

    cosine_similarity = float(torch.matmul(embeddings[0], embeddings[1]).item())
    result = {
        "model_dir": str(model_dir),
        "embedding_shape": list(embeddings.shape),
        "embedding_dim": int(embeddings.shape[1]),
        "cosine_similarity": cosine_similarity,
        "sample_vector_prefix": [round(float(value), 6) for value in embeddings[0][:8]],
    }
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
