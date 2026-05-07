from __future__ import annotations

import json
import os
from pathlib import Path

from huggingface_hub import snapshot_download


MODEL_ID = "Qwen/Qwen3-Embedding-0.6B"


def main() -> None:
    project_root = Path(__file__).resolve().parents[1]
    model_dir = project_root / "models" / "Qwen3-Embedding-0.6B"
    cache_dir = project_root / "models" / ".hf-cache"
    model_dir.mkdir(parents=True, exist_ok=True)
    cache_dir.mkdir(parents=True, exist_ok=True)

    os.environ["HF_HOME"] = str(cache_dir)
    os.environ["HUGGINGFACE_HUB_CACHE"] = str(cache_dir)
    os.environ["TRANSFORMERS_CACHE"] = str(cache_dir)

    downloaded_path = snapshot_download(
        repo_id=MODEL_ID,
        local_dir=str(model_dir),
    )

    result = {
        "model_id": MODEL_ID,
        "downloaded_path": downloaded_path,
        "cache_dir": str(cache_dir),
    }
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
