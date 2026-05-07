"""Local Qwen embedding model wrapper."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import torch
import torch.nn.functional as F
from transformers import AutoModel, AutoTokenizer


def _resolve_cache_dir(model_dir: Path) -> Path:
    cache_dir = model_dir.parent / ".hf-cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    os.environ["HF_HOME"] = str(cache_dir)
    os.environ["HUGGINGFACE_HUB_CACHE"] = str(cache_dir)
    os.environ["TRANSFORMERS_CACHE"] = str(cache_dir)
    return cache_dir


def _last_token_pool(last_hidden_states: torch.Tensor, attention_mask: torch.Tensor) -> torch.Tensor:
    left_padding = bool((attention_mask[:, -1].sum() == attention_mask.shape[0]).item())
    if left_padding:
        return last_hidden_states[:, -1]

    batch_indices = torch.arange(last_hidden_states.shape[0], device=last_hidden_states.device)
    sequence_lengths = attention_mask.sum(dim=1) - 1
    return last_hidden_states[batch_indices, sequence_lengths]


class LocalQwenEmbedder:
    """Generate normalized embeddings from a local Qwen embedding model."""

    def __init__(self, model_dir: str | Path, max_length: int = 512) -> None:
        self._model_dir = Path(model_dir)
        if not self._model_dir.exists():
            raise FileNotFoundError(f"Embedding model directory not found: {self._model_dir}")

        _resolve_cache_dir(self._model_dir)
        self._max_length = max_length
        self._tokenizer = get_local_qwen_tokenizer(str(self._model_dir))
        self._model = AutoModel.from_pretrained(self._model_dir, trust_remote_code=True)
        self._model.eval()

    def encode(self, texts: list[str]) -> list[list[float]]:
        """Encode text list into normalized vectors."""

        if not texts:
            return []

        inputs = self._tokenizer(
            texts,
            padding=True,
            truncation=True,
            max_length=self._max_length,
            return_tensors="pt",
        )

        with torch.no_grad():
            outputs = self._model(**inputs)
            embeddings = _last_token_pool(outputs.last_hidden_state, inputs["attention_mask"])
            embeddings = F.normalize(embeddings, p=2, dim=1)

        return embeddings.cpu().tolist()


@lru_cache
def get_local_qwen_tokenizer(model_dir: str):
    """Return cached tokenizer instance for local model path."""

    resolved_model_dir = Path(model_dir)
    _resolve_cache_dir(resolved_model_dir)
    return AutoTokenizer.from_pretrained(resolved_model_dir, trust_remote_code=True)


@lru_cache
def get_local_qwen_embedder(model_dir: str, max_length: int = 512) -> LocalQwenEmbedder:
    """Return cached embedder instance for local model path."""

    return LocalQwenEmbedder(model_dir=model_dir, max_length=max_length)
