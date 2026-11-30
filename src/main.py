import asyncio
import os
import uvicorn
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart, Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, FSInputFile, WebAppInfo

from src.config import settings
from src.database import init_db, get_or_create_user, deduct_credit, get_stats
from src.downloader import download_media
from src.ai_service import generate_ai_image
from src.server import server_app

bot = Bot(token=settings.BOT_TOKEN) if settings.BOT_TOKEN else None
dp = Dispatcher()

def get_action_keyboard(user_id: int):
    webapp_url = f"{settings.WEBAPP_URL}/webapp?user_id={user_id}"
    kb_rows = []
    
    # If https is configured for WebApp
    if settings.WEBAPP_URL.startswith("https://"):
        kb_rows.append([
            InlineKeyboardButton(
                text="⚡ Open Reward Hub (Watch Ads & Earn)",
                web_app=WebAppInfo(url=webapp_url)
            )
        ])
    
    # Always include Direct Sponsor Link button for guaranteed 100% compatibility
    kb_rows.append([
        InlineKeyboardButton(
            text="🎁 Instant Bonus Offer (Direct Link)",
            url=settings.MONETAG_DIRECT_LINK
        )
    ])
    
    kb_rows.append([
        InlineKeyboardButton(
            text="🔗 Share & Earn (+2 Credits)",
            switch_inline_query="Check out this bot to download videos and create AI art!"
        )
    ])
    
    return InlineKeyboardMarkup(inline_keyboard=kb_rows)

@dp.message(CommandStart())
async def cmd_start(message: types.Message):
    user_id = message.from_user.id
    username = message.from_user.username
    
    # Referral checking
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
        f"🚀 **What I can do:**\n"
        f"1. **Video Downloader**: Send any TikTok, Instagram Reel, Pinterest, or YouTube Shorts link.\n"
        f"2. **AI Image Generator**: Send `/ai <your prompt>` (e.g. `/ai cyberpunk neon samurai`).\n\n"
        f"⚡ **Your Credits**: `{credits}` (1 download / image = 1 credit)\n"
        f"🎁 Free credits recharge daily. Need more? Watch a quick 5-second sponsor offer or invite friends!\n\n"
        f"🔗 **Your Referral Link**: `{ref_link}`"
    )
    await message.answer(welcome_text, parse_mode="Markdown", reply_markup=get_action_keyboard(user_id))

@dp.message(Command("balance"))
async def cmd_balance(message: types.Message):
    user_id = message.from_user.id
    user_info = get_or_create_user(user_id)
    await message.answer(
        f"💳 **Your Current Balance**: `{user_info['credits']}` credits\n"
        f"👁 **Sponsor Ads Watched**: `{user_info['total_ads_watched']}`",
        parse_mode="Markdown",
        reply_markup=get_action_keyboard(user_id)
    )

@dp.message(Command("stats"))
async def cmd_stats(message: types.Message):
    stats = get_stats()
    await message.answer(
        f"📊 **NexusLoad Bot Analytics**\n\n"
        f"👥 **Total Registered Users**: `{stats['total_users']}`\n"
        f"🎬 **Total Sponsor Ads Watched**: `{stats['total_ads_watched']}`",
        parse_mode="Markdown"
    )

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

    status_msg = await message.answer("🎨 **Generating your AI masterpiece...** Please wait 5-10 seconds.")
    res = await generate_ai_image(prompt)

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
        await status_msg.edit_text(f"❌ Generation failed: {res.get('error')}")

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

    status_msg = await message.answer("⏳ **Fetching media...** Please wait.")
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
