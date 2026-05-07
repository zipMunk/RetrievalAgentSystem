from pathlib import Path

from transformers import AutoModelForImageTextToText, AutoProcessor


def resolve_local_snapshot(model_id: str) -> str:
    cache_root = Path.home() / ".cache" / "huggingface" / "hub"
    model_dir = cache_root / f"models--{model_id.replace('/', '--')}"
    ref_file = model_dir / "refs" / "main"
    snapshot_id = ref_file.read_text(encoding="utf-8").strip()
    snapshot_dir = model_dir / "snapshots" / snapshot_id
    return str(snapshot_dir)


model_path = resolve_local_snapshot("Qwen/Qwen3.5-2B")
processor = AutoProcessor.from_pretrained(model_path, local_files_only=True)
model = AutoModelForImageTextToText.from_pretrained(model_path, local_files_only=True)

messages = [
    {
        "role": "user",
        "content": [
            {
                "type": "image",
                "url": "https://huggingface.co/datasets/huggingface/documentation-images/resolve/main/p-blog/candy.JPG",
            },
            {"type": "text", "text": "What animal is on the candy?"},
        ],
    },
]

inputs = processor.apply_chat_template(
    messages,
    add_generation_prompt=True,
    tokenize=True,
    return_dict=True,
    return_tensors="pt",
).to(model.device)

outputs = model.generate(**inputs, max_new_tokens=40)
print(processor.decode(outputs[0][inputs["input_ids"].shape[-1] :]))
