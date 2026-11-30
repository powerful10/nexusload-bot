import aiohttp
import asyncio
import os
import uuid
import json
from src.config import settings

# Style enhancers that make prompts produce magazine-quality results
STYLE_PRESETS = {
    "photorealistic": "hyperrealistic 8k photograph, cinematic lighting, sharp focus, octane render, masterpiece",
    "anime": "vibrant Japanese anime style, Makoto Shinkai aesthetic, detailed line art, colorful lighting, masterpiece",
    "cyberpunk": "futuristic cyberpunk aesthetic, neon lights, rainy reflection, dark atmospheric city, detailed, 4k",
    "fantasy": "epic high-fantasy digital art, magical glowing atmosphere, intricate details, ArtStation trending",
    "studio_ghibli": "Studio Ghibli animation aesthetic, painted background, soft dreamy lighting, whimsical and cozy",
    "none": "high quality, detailed, 4k"
}

def enhance_prompt(prompt: str, style_key: str = "photorealistic") -> str:
    clean = prompt.strip()
    style_suffix = STYLE_PRESETS.get(style_key, STYLE_PRESETS["photorealistic"])
    return f"{clean}, {style_suffix}"

async def generate_flux_image(prompt: str, width: int = 1024, height: int = 1024) -> dict:
    """Generate image via Black Forest Labs FLUX.1-schnell Gradio queue anonymously for unlimited quota."""
    queue_url = "https://black-forest-labs-flux-1-schnell.hf.space/gradio_api/call/infer"
    payload = {
        "data": [
            prompt,
            0,     # seed
            True,  # randomize seed
            width,
            height,
            4      # steps
        ]
    }
    headers = {
        "Content-Type": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }

    try:
        async with aiohttp.ClientSession() as session:
            # 1. Submit task to queue
            async with session.post(queue_url, json=payload, headers=headers, timeout=aiohttp.ClientTimeout(total=20)) as resp:
                if resp.status != 200:
                    return {"success": False, "error": f"Queue status {resp.status}"}
                data = await resp.json()
                event_id = data.get("event_id")
                if not event_id:
                    return {"success": False, "error": "No event_id"}

            # 2. Stream result
            event_url = f"https://black-forest-labs-flux-1-schnell.hf.space/gradio_api/call/infer/{event_id}"
            async with session.get(event_url, headers=headers, timeout=aiohttp.ClientTimeout(total=45)) as resp:
                if resp.status != 200:
                    return {"success": False, "error": f"Stream status {resp.status}"}

                img_url = None
                async for line in resp.content:
                    line_str = line.decode("utf-8", errors="ignore").strip()
                    if line_str.startswith("data:"):
                        try:
                            parsed = json.loads(line_str[5:].strip())
                            if isinstance(parsed, list) and len(parsed) > 0 and isinstance(parsed[0], dict):
                                img_url = parsed[0].get("url")
                                if img_url:
                                    break
                            elif isinstance(parsed, dict) and parsed.get("error"):
                                return {"success": False, "error": parsed["error"]}
                        except Exception:
                            continue

                if not img_url:
                    return {"success": False, "error": "No image URL returned"}

                # 3. Download the finished image
                async with session.get(img_url, headers=headers, timeout=aiohttp.ClientTimeout(total=25)) as img_resp:
                    if img_resp.status == 200:
                        image_bytes = await img_resp.read()
                        os.makedirs(settings.DOWNLOAD_DIR, exist_ok=True)
                        file_name = f"flux_{uuid.uuid4().hex[:8]}.webp"
                        file_path = os.path.join(settings.DOWNLOAD_DIR, file_name)
                        with open(file_path, "wb") as f:
                            f.write(image_bytes)
                        return {"success": True, "file_path": file_path}
    except Exception as e:
        return {"success": False, "error": str(e)}

    return {"success": False, "error": "Generation failed"}

async def generate_ai_image(prompt: str, style_key: str = "photorealistic") -> dict:
    styled_prompt = enhance_prompt(prompt, style_key)
    # Attempt 1: FLUX.1-schnell
    res = await generate_flux_image(styled_prompt)
    if res.get("success"):
        return res

    # Attempt 2: Retry with basic prompt if style was too long
    await asyncio.sleep(2)
    res_retry = await generate_flux_image(prompt.strip(), width=768, height=768)
    if res_retry.get("success"):
        return res_retry

    return {"success": False, "error": "GPU queue is full right now. Please retry in 10 seconds!"}
