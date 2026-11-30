import os
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv()

class Settings(BaseModel):
    BOT_TOKEN: str = os.getenv("BOT_TOKEN", "")
    MONETAG_DIRECT_LINK: str = os.getenv("MONETAG_DIRECT_LINK", "https://otieufta.com/4/placeholder")
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", "8080"))
    WEBAPP_URL: str = os.getenv("WEBAPP_URL", "http://localhost:8080")
    DAILY_FREE_LIMIT: int = int(os.getenv("DAILY_FREE_LIMIT", "2"))
    REWARD_PER_AD: int = int(os.getenv("REWARD_PER_AD", "3"))
    DOWNLOAD_DIR: str = os.path.abspath("downloads")
    DB_PATH: str = os.path.abspath("bot_database.db")

settings = Settings()
