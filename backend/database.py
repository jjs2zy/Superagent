import aiosqlite
import json
from datetime import datetime
from config import settings

DB_PATH = settings.DB_PATH


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript("""
            CREATE TABLE IF NOT EXISTS news (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                summary TEXT DEFAULT '',
                url TEXT DEFAULT '',
                source TEXT DEFAULT '',
                category TEXT DEFAULT '',
                published TEXT NOT NULL,
                origin TEXT DEFAULT 'rss',
                alert_level TEXT DEFAULT 'info',
                keywords_matched TEXT DEFAULT '[]',
                ai_summary TEXT DEFAULT '',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS telegram_messages (
                id INTEGER PRIMARY KEY,
                channel TEXT NOT NULL,
                text TEXT NOT NULL,
                date TEXT NOT NULL,
                media_type TEXT DEFAULT '',
                url TEXT DEFAULT '',
                alert_level TEXT DEFAULT 'info',
                keywords_matched TEXT DEFAULT '[]',
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS alert_rules (
                id TEXT PRIMARY KEY,
                keywords TEXT DEFAULT '[]',
                sources TEXT DEFAULT '[]',
                level TEXT DEFAULT 'warning',
                notify_telegram INTEGER DEFAULT 1,
                active INTEGER DEFAULT 1
            );

            CREATE TABLE IF NOT EXISTS market_cache (
                symbol TEXT PRIMARY KEY,
                data TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS briefs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                content TEXT NOT NULL,
                headlines_used INTEGER DEFAULT 0,
                model TEXT DEFAULT '',
                generated_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS app_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            );

            CREATE INDEX IF NOT EXISTS idx_news_published ON news(published DESC);
            CREATE INDEX IF NOT EXISTS idx_news_category ON news(category);
            CREATE INDEX IF NOT EXISTS idx_telegram_date ON telegram_messages(date DESC);
        """)
        await db.commit()


async def save_news(items: list[dict]):
    async with aiosqlite.connect(DB_PATH) as db:
        for item in items:
            await db.execute(
                """INSERT OR REPLACE INTO news
                   (id, title, summary, url, source, category, published, origin, alert_level, keywords_matched, ai_summary)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    item["id"], item["title"], item.get("summary", ""),
                    item.get("url", ""), item.get("source", ""),
                    item.get("category", ""), item["published"],
                    item.get("origin", "rss"), item.get("alert_level", "info"),
                    json.dumps(item.get("keywords_matched", [])),
                    item.get("ai_summary", ""),
                ),
            )
        await db.commit()


async def get_news(limit: int = 100, category: str = "", offset: int = 0) -> list[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        if category:
            cursor = await db.execute(
                "SELECT * FROM news WHERE category = ? ORDER BY published DESC LIMIT ? OFFSET ?",
                (category, limit, offset),
            )
        else:
            cursor = await db.execute(
                "SELECT * FROM news ORDER BY published DESC LIMIT ? OFFSET ?",
                (limit, offset),
            )
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]


async def save_telegram_message(msg: dict):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """INSERT OR REPLACE INTO telegram_messages
               (id, channel, text, date, media_type, url, alert_level, keywords_matched)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                msg["id"], msg["channel"], msg["text"], msg["date"],
                msg.get("media_type", ""), msg.get("url", ""),
                msg.get("alert_level", "info"),
                json.dumps(msg.get("keywords_matched", [])),
            ),
        )
        await db.commit()


async def get_telegram_messages(limit: int = 100) -> list[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT * FROM telegram_messages ORDER BY date DESC LIMIT ?",
            (limit,),
        )
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]


async def save_alert_rule(rule: dict):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """INSERT OR REPLACE INTO alert_rules
               (id, keywords, sources, level, notify_telegram, active)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                rule["id"],
                json.dumps(rule.get("keywords", [])),
                json.dumps(rule.get("sources", [])),
                rule.get("level", "warning"),
                1 if rule.get("notify_telegram", True) else 0,
                1 if rule.get("active", True) else 0,
            ),
        )
        await db.commit()


async def get_alert_rules() -> list[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("SELECT * FROM alert_rules WHERE active = 1")
        rows = await cursor.fetchall()
        result = []
        for r in rows:
            d = dict(r)
            d["keywords"] = json.loads(d["keywords"])
            d["sources"] = json.loads(d["sources"])
            d["notify_telegram"] = bool(d["notify_telegram"])
            d["active"] = bool(d["active"])
            result.append(d)
        return result


async def delete_alert_rule(rule_id: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM alert_rules WHERE id = ?", (rule_id,))
        await db.commit()


async def save_brief(brief: dict):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO briefs (content, headlines_used, model) VALUES (?, ?, ?)",
            (brief["content"], brief.get("headlines_used", 0), brief.get("model", "")),
        )
        await db.commit()


async def get_latest_brief() -> dict | None:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT * FROM briefs ORDER BY generated_at DESC LIMIT 1"
        )
        row = await cursor.fetchone()
        return dict(row) if row else None


async def get_stats() -> dict:
    async with aiosqlite.connect(DB_PATH) as db:
        news_count = await (await db.execute("SELECT COUNT(*) FROM news")).fetchone()
        tg_count = await (await db.execute("SELECT COUNT(*) FROM telegram_messages")).fetchone()
        alert_count = await (await db.execute("SELECT COUNT(*) FROM alert_rules WHERE active = 1")).fetchone()
        return {
            "total_news": news_count[0] if news_count else 0,
            "total_telegram": tg_count[0] if tg_count else 0,
            "active_alerts": alert_count[0] if alert_count else 0,
        }


# ─── App Settings (key-value store) ─────────────────────

async def save_setting(key: str, value: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR REPLACE INTO app_settings (key, value, updated_at) VALUES (?, ?, ?)",
            (key, value, datetime.utcnow().isoformat()),
        )
        await db.commit()


async def save_settings(data: dict[str, str]):
    async with aiosqlite.connect(DB_PATH) as db:
        for key, value in data.items():
            await db.execute(
                "INSERT OR REPLACE INTO app_settings (key, value, updated_at) VALUES (?, ?, ?)",
                (key, str(value), datetime.utcnow().isoformat()),
            )
        await db.commit()

    # Sync to .env file
    try:
        from env_writer import update_env_file
        update_env_file(data)
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning(f".env sync failed: {e}")


async def get_setting(key: str, default: str = "") -> str:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("SELECT value FROM app_settings WHERE key = ?", (key,))
        row = await cursor.fetchone()
        return row[0] if row else default


async def get_all_settings() -> dict[str, str]:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute("SELECT key, value FROM app_settings")
        rows = await cursor.fetchall()
        return {r[0]: r[1] for r in rows}


async def load_settings_into(target) -> None:
    """Load persisted settings into a settings object, overriding defaults."""
    saved = await get_all_settings()
    if not saved:
        return

    type_map = {
        "OPENAI_API_KEY": str,
        "OPENAI_BASE_URL": str,
        "OPENAI_MODEL": str,
        "PUSH_ENABLED": lambda v: v.lower() == "true",
        "PUSH_CHANNELS": lambda v: [c.strip().lower() for c in v.split(",") if c.strip()],
        "FEISHU_CHAT_ID": str,
        "PUSH_MIN_LEVEL": str,
        "PUSH_RATE_LIMIT": int,
        "PUSH_RATE_WINDOW": int,
        "PUSH_QUIET_START": str,
        "PUSH_QUIET_END": str,
        "PUSH_MARKET_SUMMARY": lambda v: v.lower() == "true",
        "PUSH_MARKET_CRON": str,
        "PUSH_DAILY_BRIEF": lambda v: v.lower() == "true",
        "PUSH_DAILY_BRIEF_CRON": str,
        "FINNHUB_API_KEY": str,
        "ALPHAVANTAGE_API_KEY": str,
        "TWELVEDATA_API_KEY": str,
        "TUSHARE_TOKEN": str,
        "TIINGO_API_KEY": str,
    }

    for key, value in saved.items():
        if key in type_map and hasattr(target, key):
            try:
                converter = type_map[key]
                setattr(target, key, converter(value))
            except (ValueError, TypeError):
                pass
