import aiohttp
import os
import uuid
from src.config import settings

HF_TOKEN = os.getenv("HF_TOKEN", "")
# Stable Diffusion / FLUX model on Hugging Face Inference API
API_URL = "https://api-inference.huggingface.co/models/black-forest-labs/FLUX.1-schnell"

async def generate_ai_image(prompt: str) -> dict:
    if not HF_TOKEN:
        return {"success": False, "error": "HF_TOKEN not configured."}

    headers = {"Authorization": f"Bearer {HF_TOKEN}"}
    payload = {"inputs": prompt}

    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(API_URL, headers=headers, json=payload, timeout=60) as resp:
                if resp.status == 200:
                    image_bytes = await resp.read()
                    file_name = f"ai_{uuid.uuid4().hex[:8]}.png"
                    file_path = os.path.join(settings.DOWNLOAD_DIR, file_name)
                    with open(file_path, "wb") as f:
                        f.write(image_bytes)
                    return {"success": True, "file_path": file_path}
                else:
                    err_text = await resp.text()
                    return {"success": False, "error": f"AI generation error: {err_text[:100]}"}
    except Exception as e:
        return {"success": False, "error": str(e)}
