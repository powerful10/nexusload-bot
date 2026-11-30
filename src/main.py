import asyncio
import os
import uvicorn
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart, Command
from aiogram.types import (
    InlineKeyboardMarkup, InlineKeyboardButton, 
    ReplyKeyboardMarkup, KeyboardButton,
    FSInputFile, WebAppInfo, CallbackQuery
)

from src.config import settings
from src.database import (
    init_db, get_or_create_user, deduct_credit, 
    get_stats, record_music_play, get_user_music_stats
)
from src.downloader import download_media
from src.ai_service import generate_ai_image, STYLE_PRESETS
from src.music_service import search_and_download_music, fetch_lyrics
from src.server import server_app

bot = Bot(token=settings.BOT_TOKEN) if settings.BOT_TOKEN else None
dp = Dispatcher()

# Persistent Bottom Menu for 1-Tap Convenience
MAIN_MENU_KEYBOARD = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="🎵 Find Music"), KeyboardButton(text="🎨 Create AI Art")],
        [KeyboardButton(text="💎 Earn Free Credits"), KeyboardButton(text="📊 My Taste & Balance")]
    ],
    resize_keyboard=True
)

def get_action_keyboard(user_id: int):
    webapp_url = f"{settings.WEBAPP_URL}/webapp?user_id={user_id}"
    kb_rows = []
    
    if settings.WEBAPP_URL.startswith("https://"):
        kb_rows.append([
            InlineKeyboardButton(
                text="⚡ Open Reward Hub (Watch Ads & Earn)",
                web_app=WebAppInfo(url=webapp_url)
            )
        ])
    
    kb_rows.append([
        InlineKeyboardButton(
            text="🎁 Instant Bonus Offer (Direct Link)",
            url=settings.MONETAG_DIRECT_LINK
        )
    ])
    
    kb_rows.append([
        InlineKeyboardButton(
            text="🔗 Share & Earn (+2 Credits)",
            switch_inline_query="Check out this bot to download videos, stream music & generate AI art!"
        )
    ])
    
    return InlineKeyboardMarkup(inline_keyboard=kb_rows)

def get_style_keyboard(prompt: str):
    """Inline buttons allowing user to pick an artistic style."""
    p_short = prompt[:20]
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="📸 Realistic Photo", callback_data=f"ai_style:photorealistic"),
            InlineKeyboardButton(text="🔮 Anime Art", callback_data=f"ai_style:anime")
        ],
        [
            InlineKeyboardButton(text="🕹 Cyberpunk", callback_data=f"ai_style:cyberpunk"),
            InlineKeyboardButton(text="🌿 Studio Ghibli", callback_data=f"ai_style:studio_ghibli")
        ],
        [
            InlineKeyboardButton(text="🧙 Dark Fantasy", callback_data=f"ai_style:fantasy")
        ]
    ])

@dp.message(CommandStart())
async def cmd_start(message: types.Message):
    user_id = message.from_user.id
    username = message.from_user.username
    
    args = message.text.split()
    referrer_id = None
    if len(args) > 1 and args[1].isdigit():
        referrer_id = int(args[1])

    user_info = get_or_create_user(user_id, username, referrer_id)
    credits = user_info["credits"]

    me = await bot.get_me()
    ref_link = f"https://t.me/{me.username}?start={user_id}"

    welcome_text = (
        f"👋 **Welcome, {message.from_user.first_name}!**\n\n"
        f"🌟 **Your All-In-One Media & AI Assistant:**\n"
        f"• 📥 **Video Downloader**: Send any TikTok, Instagram Reel, Pinterest, or YouTube link.\n"
        f"• 🎵 **Music & Karaoke**: Type `/music <song name>` to stream/download MP3s with lyrics!\n"
        f"• 🎨 **AI Image Studio**: Type `/ai <prompt>` or tap **Create AI Art** below.\n\n"
        f"⚡ **Your Credits**: `{credits}` (1 download / song / image = 1 credit)\n"
        f"🎁 Free daily recharge + earn **+3 credits** per sponsor offer!\n\n"
        f"🔗 **Your Referral Link**: `{ref_link}`"
    )
    await message.answer(welcome_text, parse_mode="Markdown", reply_markup=MAIN_MENU_KEYBOARD)
    await message.answer("⚡ **Need extra credits?** Access the sponsor hub below:", reply_markup=get_action_keyboard(user_id))

# Bottom Menu Buttons Handlers
@dp.message(F.text == "💎 Earn Free Credits")
async def menu_earn(message: types.Message):
    await message.answer(
        "💎 **Sponsor Reward Vault**\n\nWatch a quick 10-second sponsor spotlight to earn **+3 VIP Credits** immediately!",
        reply_markup=get_action_keyboard(message.from_user.id)
    )

@dp.message(F.text == "📊 My Taste & Balance")
@dp.message(Command("balance"))
async def cmd_balance(message: types.Message):
    user_id = message.from_user.id
    user_info = get_or_create_user(user_id)
    music_stats = get_user_music_stats(user_id)

    text = (
        f"💳 **Your Account Balance**\n"
        f"• Available Credits: `{user_info['credits']}` ⚡\n"
        f"• Sponsor Ads Watched: `{user_info['total_ads_watched']}` 👁\n\n"
        f"🎧 **Your Music Profile**\n"
        f"• Songs Listened: `{music_stats['total_tracks']}` 🎵\n"
        f"• Favorite Artist: `{music_stats['top_artist']}` 🎤\n"
        f"• Most Played Track: `{music_stats['top_track']}` 🔥"
    )
    await message.answer(text, parse_mode="Markdown", reply_markup=get_action_keyboard(user_id))

@dp.message(F.text == "🎨 Create AI Art")
async def menu_ai_hint(message: types.Message):
    await message.answer(
        "🎨 **AI Art Studio**\n\nSend your prompt starting with `/ai`:\n"
        "👉 Example: `/ai a cyberpunk neon samurai in the rain 4k`\n"
        "👉 Example: `/ai magical fairy forest at twilight anime style`",
        parse_mode="Markdown"
    )

@dp.message(F.text == "🎵 Find Music")
async def menu_music_hint(message: types.Message):
    await message.answer(
        "🎵 **Music & Karaoke Finder**\n\nSend any song name or artist starting with `/music`:\n"
        "👉 Example: `/music The Weeknd Blinding Lights`\n"
        "👉 Example: `/music Billie Eilish Birds of a Feather`\n\n"
        "💡 *You can also send a few words from the lyrics if you forgot the title!*",
        parse_mode="Markdown"
    )

@dp.message(Command("stats"))
async def cmd_stats(message: types.Message):
    stats = get_stats()
    await message.answer(
        f"📊 **NexusLoad Analytics**\n\n"
        f"👥 **Total Registered Users**: `{stats['total_users']}`\n"
        f"🎬 **Total Sponsor Ads Watched**: `{stats['total_ads_watched']}`",
        parse_mode="Markdown"
    )

# Music Search & Download Handler
@dp.message(Command("music"))
async def cmd_music(message: types.Message):
    user_id = message.from_user.id
    query = message.text.replace("/music", "").strip()

    if not query:
        await message.answer("Please tell me what song to find! Example:\n`/music The Weeknd Starboy`", parse_mode="Markdown")
        return

    user_info = get_or_create_user(user_id)
    if user_info["credits"] <= 0:
        await message.answer(
            "⚠️ **Out of Credits!**\n\nWatch a quick sponsor spotlight to get **+3 free credits** instantly!",
            reply_markup=get_action_keyboard(user_id)
        )
        return

    status_msg = await message.answer(f"🔎 **Searching & extracting '{query}'...** Please wait 5-10 seconds.")
    res = await search_and_download_music(query)

    if res["success"]:
        deduct_credit(user_id)
        record_music_play(user_id, res["title"], res["artist"])
        
        audio_file = FSInputFile(res["file_path"])
        
        # Inline button for Lyrics
        lyrics_kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🎤 View Karaoke Lyrics", callback_data=f"lyrics:{res['title'][:30]}")]
        ])

        await message.answer_audio(
            audio_file,
            title=res["title"],
            performer=res["artist"],
            duration=res.get("duration", 0),
            caption=f"🎵 **{res['title']}**\n🎤 Artist: {res['artist']}\n⚡ 1 Credit used.",
            reply_markup=lyrics_kb
        )
        try:
            os.remove(res["file_path"])
        except Exception:
            pass
        await status_msg.delete()
    else:
        await status_msg.edit_text(f"❌ Could not find track: {res.get('error')[:100]}")

# Lyrics Callback Query
@dp.callback_query(F.data.startswith("lyrics:"))
async def handle_lyrics_callback(callback: CallbackQuery):
    song_title = callback.data.split("lyrics:", 1)[1]
    await callback.answer("Fetching lyrics...")
    res = await fetch_lyrics(song_title)

    if res["success"]:
        lyrics_text = res["lyrics"]
        if len(lyrics_text) > 4000:
            lyrics_text = lyrics_text[:4000] + "\n\n...(truncated)"
        await callback.message.reply(
            f"🎤 **Lyrics for {res.get('track_name', song_title)}**:\n\n{lyrics_text}",
            parse_mode="Markdown"
        )
    else:
        await callback.message.reply(f"ℹ️ {res['error']}")

# AI Image Generation Handler
@dp.message(Command("ai"))
async def cmd_ai(message: types.Message):
    user_id = message.from_user.id
    prompt = message.text.replace("/ai", "").strip()

    if not prompt:
        await message.answer("Please provide a prompt! Example:\n`/ai a cute futuristic robotic cat 4k`", parse_mode="Markdown")
        return

    user_info = get_or_create_user(user_id)
    if user_info["credits"] <= 0:
        await message.answer(
            "⚠️ **Out of Credits!**\n\nYou need 1 credit to generate AI images. Watch a quick sponsor ad to get **+3 free credits** instantly!",
            reply_markup=get_action_keyboard(user_id)
        )
        return

    status_msg = await message.answer("🎨 **Crafting your artwork with FLUX...** Please wait 5-10 seconds.")
    res = await generate_ai_image(prompt, style_key="photorealistic")

    if res["success"]:
        deduct_credit(user_id)
        photo = FSInputFile(res["file_path"])
        await message.answer_photo(
            photo,
            caption=f"✨ **Prompt**: {prompt}\n⚡ 1 Credit used.",
            reply_markup=get_action_keyboard(user_id)
        )
        try:
            os.remove(res["file_path"])
        except Exception:
            pass
        await status_msg.delete()
    else:
        await status_msg.edit_text(f"❌ Generation note: {res.get('error')}")

# Video URL Handler (TikTok, Reels, Shorts, etc.)
@dp.message(F.text.regexp(r'https?://[^\s]+'))
async def handle_url(message: types.Message):
    user_id = message.from_user.id
    url = message.text.strip()

    user_info = get_or_create_user(user_id)
    if user_info["credits"] <= 0:
        await message.answer(
            "⚠️ **Out of Credits!**\n\nYou need 1 credit to download videos. Watch a quick sponsor ad to get **+3 free credits** instantly!",
            reply_markup=get_action_keyboard(user_id)
        )
        return

    status_msg = await message.answer("⏳ **Fetching HD media...** Please wait.")
    res = await download_media(url)

    if res["success"]:
        deduct_credit(user_id)
        video_file = FSInputFile(res["file_path"])
        title = res.get("title", "Downloaded Video")
        await message.answer_video(
            video_file,
            caption=f"🎬 **{title}**\n⚡ 1 Credit used.",
            reply_markup=get_action_keyboard(user_id)
        )
        try:
            os.remove(res["file_path"])
        except Exception:
            pass
        await status_msg.delete()
    else:
        await status_msg.edit_text(f"❌ Failed to download media: {res.get('error')[:120]}")

async def start_server():
    config = uvicorn.Config(server_app, host=settings.HOST, port=settings.PORT, log_level="warning")
    server = uvicorn.Server(config)
    await server.serve()

async def main():
    init_db()
    if not settings.BOT_TOKEN:
        print("[!] ERROR: BOT_TOKEN is not set in .env! Please set it and rerun.")
        return

    print("🚀 Starting WebApp Server on port", settings.PORT)
    server_task = asyncio.create_task(start_server())

    print("🤖 Starting Telegram Bot polling...")
    try:
        await dp.start_polling(bot)
    finally:
        server_task.cancel()

if __name__ == "__main__":
    asyncio.run(main())
