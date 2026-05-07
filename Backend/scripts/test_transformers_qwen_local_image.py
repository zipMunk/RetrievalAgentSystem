from pathlib import Path

from PIL import Image, ImageDraw
from transformers import AutoModelForImageTextToText, AutoProcessor


def resolve_local_snapshot(model_id: str) -> str:
    cache_root = Path.home() / ".cache" / "huggingface" / "hub"
    model_dir = cache_root / f"models--{model_id.replace('/', '--')}"
    snapshot_id = (model_dir / "refs" / "main").read_text(encoding="utf-8").strip()
    return str(model_dir / "snapshots" / snapshot_id)


def ensure_test_image() -> str:
    assets_dir = Path(__file__).resolve().parent / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    image_path = assets_dir / "candy_local_test.png"

    if not image_path.exists():
        image = Image.new("RGB", (512, 512), (245, 235, 220))
        draw = ImageDraw.Draw(image)
        draw.ellipse((56, 100, 456, 420), fill=(255, 210, 120), outline=(160, 100, 70), width=8)
        draw.ellipse((185, 215, 245, 275), fill=(10, 10, 10))
        draw.ellipse((270, 215, 330, 275), fill=(10, 10, 10))
        draw.polygon([(258, 278), (238, 318), (278, 318)], fill=(120, 60, 40))
        draw.arc((210, 298, 305, 365), start=5, end=175, fill=(120, 50, 40), width=6)
        image.save(image_path)

    return str(image_path)


model_path = resolve_local_snapshot("Qwen/Qwen3.5-2B")
image_path = ensure_test_image()

processor = AutoProcessor.from_pretrained(model_path, local_files_only=True)
model = AutoModelForImageTextToText.from_pretrained(model_path, local_files_only=True)

messages = [
    {
        "role": "user",
        "content": [
            {"type": "image", "url": image_path},
            {"type": "text", "text": "What animal is on the candy?"},
        ],
    }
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
