import asyncio
import os
import glob
import uuid
import yt_dlp
from src.config import settings

def _download_sync(url: str, output_path: str):
    ydl_opts = {
        'outtmpl': output_path,
        'format': 'best[ext=mp4]/bestvideo[ext=mp4]+bestaudio[ext=m4a]/best',
        'max_filesize': 48 * 1024 * 1024,
        'quiet': True,
        'no_warnings': True,
        'extractor_args': {
            'youtube': {
                'player_client': ['android', 'ios', 'web_creator']
            }
        }
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        return info.get('title', 'Downloaded Media')

async def download_media(url: str):
    task_id = str(uuid.uuid4())[:8]
    output_template = os.path.join(settings.DOWNLOAD_DIR, f"{task_id}.%(ext)s")
    os.makedirs(settings.DOWNLOAD_DIR, exist_ok=True)
    
    loop = asyncio.get_event_loop()
    try:
        title = await loop.run_in_executor(None, _download_sync, url, output_template)
        matching_files = glob.glob(os.path.join(settings.DOWNLOAD_DIR, f"{task_id}.*"))
        if matching_files:
            return {"success": True, "file_path": matching_files[0], "title": title}
        return {"success": False, "error": "Media file not found after download."}
    except Exception as e:
        return {"success": False, "error": str(e)}
