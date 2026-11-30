import asyncio
import os
import uuid
import yt_dlp
import urllib.request
import urllib.parse
import json
from src.config import settings

async def search_and_download_music(query: str) -> dict:
    """Search YouTube for music using mobile player emulation to bypass Sign In bot-checks, extracting to 192kbps MP3."""
    out_id = uuid.uuid4().hex[:8]
    output_template = os.path.join(settings.DOWNLOAD_DIR, f"music_{out_id}.%(ext)s")
    os.makedirs(settings.DOWNLOAD_DIR, exist_ok=True)

    ydl_opts = {
        'format': 'bestaudio/best',
        'outtmpl': output_template,
        'noplaylist': True,
        'quiet': True,
        'default_search': 'ytsearch1:',
        'extractor_args': {
            'youtube': {
                'player_client': ['android', 'ios', 'web_creator']
            }
        },
        'postprocessors': [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'mp3',
            'preferredquality': '192',
        }],
        'max_filesize': 48 * 1024 * 1024,
    }

    loop = asyncio.get_running_loop()

    def _download():
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            # If query is not a direct URL, search specifically for the track audio
            search_query = query if query.startswith("http") else f"{query} audio"
            info = ydl.extract_info(search_query, download=True)
            if 'entries' in info and info['entries']:
                entry = info['entries'][0]
            else:
                entry = info

            title = entry.get('title', 'Unknown Track')
            artist = entry.get('uploader', 'Unknown Artist')
            duration = entry.get('duration', 0)
            target_path = os.path.join(settings.DOWNLOAD_DIR, f"music_{out_id}.mp3")

            return {
                "success": True,
                "file_path": target_path,
                "title": title,
                "artist": artist,
                "duration": duration
            }

    try:
        res = await loop.run_in_executor(None, _download)
        return res
    except Exception as e:
        return {"success": False, "error": str(e)}

async def fetch_lyrics(title: str, artist: str = "") -> dict:
    """Fetch accurate lyrics from LRCLIB open lyrics database."""
    loop = asyncio.get_running_loop()

    def _get_lyrics():
        import re
        clean_title = re.sub(r'\(.*?\)|\[.*?\]', '', title).strip()
        params = urllib.parse.urlencode({'q': f"{clean_title} {artist}".strip()})
        search_url = f"https://lrclib.net/api/search?{params}"
        req = urllib.request.Request(search_url, headers={'User-Agent': 'NexusLoadBot/1.0'})
        
        try:
            with urllib.request.urlopen(req, timeout=8) as r:
                data = json.loads(r.read().decode())
                if data and len(data) > 0:
                    track = data[0]
                    lyrics = track.get('plainLyrics') or track.get('syncedLyrics')
                    if lyrics:
                        return {
                            "success": True,
                            "lyrics": lyrics,
                            "track_name": track.get('trackName'),
                            "artist_name": track.get('artistName')
                        }
        except Exception:
            pass

        return {"success": False, "error": "No lyrics found for this track."}

    return await loop.run_in_executor(None, _get_lyrics)
