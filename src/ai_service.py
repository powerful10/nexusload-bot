import aiohttp
import asyncio
import os
import uuid
import json
import urllib.parse
from src.config import settings

HF_TOKEN = os.getenv("HF_TOKEN", "")

async def generate_with_flux_space(prompt: str) -> dict:
    """Generate image using Black Forest Labs FLUX.1-schnell space on Hugging Face."""
    queue_url = "https://black-forest-labs-flux-1-schnell.hf.space/gradio_api/call/infer"
    headers = {
        "Content-Type": "application/json",
        "User-Agent": "NexusLoadBot/1.0"
    }
    if HF_TOKEN:
        headers["Authorization"] = f"Bearer {HF_TOKEN}"

    payload = {
        "data": [
            prompt,
            0,     # seed
            True,  # randomize seed
            1024,  # width
            1024,  # height
            4      # num inference steps
        ]
    }

    try:
        async with aiohttp.ClientSession() as session:
            # Step 1: Submit to queue
            async with session.post(queue_url, json=payload, headers=headers, timeout=aiohttp.ClientTimeout(total=20)) as resp:
                if resp.status != 200:
                    return {"success": False, "error": f"Queue status {resp.status}"}
                data = await resp.json()
                event_id = data.get("event_id")
                if not event_id:
                    return {"success": False, "error": "No event_id returned"}

            # Step 2: Read SSE stream until image URL is received
            event_url = f"https://black-forest-labs-flux-1-schnell.hf.space/gradio_api/call/infer/{event_id}"
            headers_get = {"User-Agent": "NexusLoadBot/1.0"}
            if HF_TOKEN:
                headers_get["Authorization"] = f"Bearer {HF_TOKEN}"

            async with session.get(event_url, headers=headers_get, timeout=aiohttp.ClientTimeout(total=45)) as resp:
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
                        except Exception:
                            continue

                if not img_url:
                    return {"success": False, "error": "No image URL in stream"}

                # Step 3: Download image
                async with session.get(img_url, headers=headers_get, timeout=aiohttp.ClientTimeout(total=30)) as img_resp:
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

    return {"success": False, "error": "Failed to get image"}

async def generate_with_pollinations(prompt: str) -> dict:
    """Fallback generator."""
    encoded = urllib.parse.quote(prompt.strip())
    url = f"https://image.pollinations.ai/prompt/{encoded}?model=turbo&nologo=true&seed={uuid.uuid4().int % 100000}"
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers={"User-Agent": "PollinationsClient/1.0"}, timeout=aiohttp.ClientTimeout(total=20)) as resp:
                if resp.status == 200:
                    image_bytes = await resp.read()
                    if len(image_bytes) > 2000:
                        os.makedirs(settings.DOWNLOAD_DIR, exist_ok=True)
                        file_name = f"ai_{uuid.uuid4().hex[:8]}.jpg"
                        file_path = os.path.join(settings.DOWNLOAD_DIR, file_name)
                        with open(file_path, "wb") as f:
                            f.write(image_bytes)
                        return {"success": True, "file_path": file_path}
    except Exception as e:
        return {"success": False, "error": str(e)}

    return {"success": False, "error": "Pollinations unavailable"}

async def generate_ai_image(prompt: str) -> dict:
    # 1. Primary: Genuine Black Forest Labs FLUX.1-schnell
    res = await generate_with_flux_space(prompt)
    if res.get("success"):
        return res
    
    # 2. Secondary fallback
    res_fallback = await generate_with_pollinations(prompt)
    if res_fallback.get("success"):
        return res_fallback

    return {"success": False, "error": "AI image servers are temporarily busy. Please try again in 10 seconds!"}
