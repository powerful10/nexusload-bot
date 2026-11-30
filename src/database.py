import sqlite3
import datetime
from src.config import settings

def init_db():
    conn = sqlite3.connect(settings.DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY,
        username TEXT,
        credits INTEGER DEFAULT 2,
        last_reset_date TEXT,
        referred_by INTEGER,
        total_ads_watched INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );
    """)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS ad_sessions (
        session_token TEXT PRIMARY KEY,
        user_id INTEGER,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        completed INTEGER DEFAULT 0
    );
    """)
    conn.commit()
    conn.close()

def get_or_create_user(user_id: int, username: str = None, referrer_id: int = None):
    conn = sqlite3.connect(settings.DB_PATH)
    cursor = conn.cursor()
    today_str = datetime.date.today().isoformat()
    
    cursor.execute("SELECT user_id, credits, last_reset_date, total_ads_watched FROM users WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    
    if not row:
        initial_credits = settings.DAILY_FREE_LIMIT
        cursor.execute(
            "INSERT INTO users (user_id, username, credits, last_reset_date, referred_by) VALUES (?, ?, ?, ?, ?)",
            (user_id, username, initial_credits, today_str, referrer_id)
        )
        if referrer_id and referrer_id != user_id:
            # Reward referrer with bonus credits
            cursor.execute("UPDATE users SET credits = credits + 2 WHERE user_id = ?", (referrer_id,))
        conn.commit()
        credits = initial_credits
        ads_watched = 0
    else:
        _, credits, last_reset, ads_watched = row
        # Daily free recharge check
        if last_reset != today_str:
            if credits < settings.DAILY_FREE_LIMIT:
                credits = settings.DAILY_FREE_LIMIT
            cursor.execute("UPDATE users SET credits = ?, last_reset_date = ? WHERE user_id = ?", (credits, today_str, user_id))
            conn.commit()

    conn.close()
    return {"user_id": user_id, "credits": credits, "total_ads_watched": ads_watched}

def deduct_credit(user_id: int) -> bool:
    conn = sqlite3.connect(settings.DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT credits FROM users WHERE user_id = ?", (user_id,))
    row = cursor.fetchone()
    if not row or row[0] <= 0:
        conn.close()
        return False
    cursor.execute("UPDATE users SET credits = credits - 1 WHERE user_id = ?", (user_id,))
    conn.commit()
    conn.close()
    return True

def add_credits_for_ad(user_id: int, count: int = None):
    reward = count if count is not None else settings.REWARD_PER_AD
    conn = sqlite3.connect(settings.DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE users SET credits = credits + ?, total_ads_watched = total_ads_watched + 1 WHERE user_id = ?",
        (reward, user_id)
    )
    cursor.execute("SELECT credits FROM users WHERE user_id = ?", (user_id,))
    res = cursor.fetchone()
    conn.commit()
    conn.close()
    return res[0] if res else reward

def get_stats():
    conn = sqlite3.connect(settings.DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*), COALESCE(SUM(total_ads_watched), 0) FROM users")
    row = cursor.fetchone()
    conn.close()
    return {
        "total_users": row[0] if row else 0,
        "total_ads_watched": row[1] if row else 0
    }
