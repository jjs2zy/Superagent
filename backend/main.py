import asyncio
import json
import logging
import re
import threading
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from apscheduler.schedulers.asyncio import AsyncIOScheduler

from config import settings
from database import (
    init_db, save_news, get_news, save_telegram_message,
    get_telegram_messages, save_alert_rule, get_alert_rules,
    delete_alert_rule, get_stats, save_brief, get_latest_brief,
    save_settings, load_settings_into,
)
from models import AlertRule, NewsItem, AlertLevel
from rss_service import fetch_all_feeds, fetch_priority_feeds, clear_seen_cache
from market_service import fetch_market_data
from sources.aggregator import fetch_all_market_data, get_source_status, SOURCE_KEY_MAP
from sources.events import fetch_all_events
from sources.sec_edgar import fetch_all_sec_data
from sources.economic_calendar import fetch_all_calendar_data, fetch_finnhub_news
from sources.jin10_flash import run_jin10_flash, run_jin10_http_poll
from sources.xuangubao_flash import run_xuangubao_flash
import telegram_bot
import feishu_bot
from alert_service import process_news_alerts, process_telegram_alerts, get_push_stats, enabled_channels
from telegram_client import (
    start_telegram_monitor, start_monitor_after_auth, is_running as tg_is_running,
    get_auth_status, request_login_code, verify_code, verify_password,
)
from ai_service import generate_brief
from ws_manager import manager

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

scheduler = AsyncIOScheduler()

_market_cache: list[dict] = []
_news_cache: list[dict] = []
_events_cache: dict = {}
_sec_cache: dict = {}
_calendar_cache: dict = {}


async def _process_news_items(items: list):
    """Shared logic for processing news items from any feed refresh."""
    global _news_cache
    if not items:
        return
    news_dicts = [item.model_dump(mode="json") for item in items]
    await save_news(news_dicts)
    # Merge with existing cache, newest first, dedup by id
    existing_ids = {n["id"] for n in _news_cache}
    new_items = [n for n in news_dicts if n["id"] not in existing_ids]
    _news_cache = (new_items + _news_cache)[:500]
    if new_items:
        await manager.broadcast("news_update", new_items[:50])
    await process_news_alerts(items)
    clear_seen_cache()


async def refresh_news():
    """Full refresh: all RSS feeds."""
    try:
        items = await fetch_all_feeds()
        await _process_news_items(items)
    except Exception as e:
        logger.error(f"News refresh failed: {e}")


async def refresh_priority_news():
    """Fast refresh: only breaking/top news sources."""
    try:
        items = await fetch_priority_feeds()
        await _process_news_items(items)
    except Exception as e:
        logger.error(f"Priority news refresh failed: {e}")


async def refresh_markets():
    global _market_cache
    try:
        quotes = await fetch_all_market_data()
        if quotes:
            _market_cache = [q.model_dump(mode="json") for q in quotes]
            await manager.broadcast("market_update", _market_cache)
    except Exception as e:
        logger.error(f"Market refresh failed: {e}")


async def _refresh_market_after_key_change():
    """Small delay then refresh so new API keys are immediately used."""
    await asyncio.sleep(1)
    logger.info("Refreshing market data after API key change...")
    await refresh_markets()


async def refresh_events():
    global _events_cache
    try:
        _events_cache = await fetch_all_events()
        await manager.broadcast("events_update", _events_cache)
    except Exception as e:
        logger.error(f"Events refresh failed: {e}")


async def refresh_sec():
    global _sec_cache
    try:
        _sec_cache = await fetch_all_sec_data()
        await manager.broadcast("sec_update", _sec_cache)
    except Exception as e:
        logger.error(f"SEC refresh failed: {e}")


async def refresh_calendar():
    global _calendar_cache
    try:
        _calendar_cache = await fetch_all_calendar_data()
        await manager.broadcast("calendar_update", _calendar_cache)
    except Exception as e:
        logger.error(f"Calendar refresh failed: {e}")


async def refresh_finnhub_news_feed():
    """Fetch Finnhub real-time market news and merge into news pipeline."""
    try:
        articles = await fetch_finnhub_news("general")
        if not articles:
            return
        from models import NewsItem
        items = []
        for a in articles:
            items.append(NewsItem(
                id=f"finnhub-{hash(a['title'])}",
                title=a["title"],
                summary=a.get("summary", ""),
                source=a.get("source", "Finnhub"),
                url=a.get("url", ""),
                published=a.get("datetime", datetime.now(timezone.utc).isoformat()),
                category="Finnhub Real-time",
                alert_level="info",
                keywords_matched=[],
            ))
        await _process_news_items(items)
    except Exception as e:
        logger.error(f"Finnhub news refresh failed: {e}")


async def push_market_summary():
    """Push a market snapshot to every enabled channel (Telegram / Feishu)."""
    if not settings.PUSH_ENABLED or not settings.PUSH_MARKET_SUMMARY or not _market_cache:
        return
    channels = enabled_channels()
    if "telegram" in channels:
        await telegram_bot.send_market_summary(_market_cache)
    if "feishu" in channels:
        await feishu_bot.send_market_summary(_market_cache)


async def push_daily_brief():
    """Push the latest (or a freshly generated) AI brief to every enabled channel."""
    if not settings.PUSH_ENABLED or not settings.PUSH_DAILY_BRIEF:
        return
    brief = await get_latest_brief()
    if not brief:
        news = await get_news(limit=30)
        generated = await generate_brief(news)
        if not generated:
            logger.warning("Daily brief push skipped: AI not configured or generation failed")
            return
        brief = generated.model_dump(mode="json")
        await save_brief(brief)
    channels = enabled_channels()
    if "telegram" in channels:
        await telegram_bot.send_daily_brief(brief["content"])
    if "feishu" in channels:
        await feishu_bot.send_daily_brief(brief["content"])


def _parse_hhmm_list(value: str) -> set[tuple[int, int]]:
    times: set[tuple[int, int]] = set()
    for part in (value or "").split(","):
        part = part.strip()
        if not re.match(r"^([01]?\d|2[0-3]):[0-5]\d$", part):
            continue
        hh, mm = part.split(":")
        times.add((int(hh), int(mm)))
    return times


def _schedule_push_times(job: str, times: set[tuple[int, int]], fn) -> None:
    """(Re)register one cron job per HH:MM in the configured list."""
    for job_id in [j.id for j in scheduler.get_jobs() if j.id.startswith(f"{job}_")]:
        scheduler.remove_job(job_id)
    for hh, mm in sorted(times):
        scheduler.add_job(fn, "cron", hour=hh, minute=mm, id=f"{job}_{hh:02d}{mm:02d}")


async def on_telegram_message(msg):
    msg_dict = msg.model_dump(mode="json")
    await save_telegram_message(msg_dict)
    await manager.broadcast("telegram_message", msg_dict)
    await process_telegram_alerts(msg)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    await load_settings_into(settings)
    logger.info("Database initialized, saved settings loaded")

    # Priority feeds (breaking news): every 45 seconds
    scheduler.add_job(refresh_priority_news, "interval", seconds=45, id="rss_priority")
    # Full feed refresh: every RSS_REFRESH_INTERVAL (default 120s)
    scheduler.add_job(refresh_news, "interval", seconds=settings.RSS_REFRESH_INTERVAL, id="rss_full")
    # Market data refresh
    scheduler.add_job(refresh_markets, "interval", seconds=settings.MARKET_REFRESH_INTERVAL, id="market")
    # Events refresh (GDELT, USGS, NASA, etc.): every 5 minutes
    scheduler.add_job(refresh_events, "interval", seconds=300, id="events")
    # SEC EDGAR filings: every 3 minutes
    scheduler.add_job(refresh_sec, "interval", seconds=180, id="sec_filings")
    # Economic calendar + earnings + IPO: every 10 minutes
    scheduler.add_job(refresh_calendar, "interval", seconds=600, id="calendar")
    # Finnhub real-time news: every 90 seconds (if API key configured)
    if settings.FINNHUB_API_KEY:
        scheduler.add_job(refresh_finnhub_news_feed, "interval", seconds=90, id="finnhub_news")
    # Scheduled pushes (market snapshot / daily brief) honour PUSH_MARKET_CRON and PUSH_DAILY_BRIEF_CRON
    _schedule_push_times("push_market", _parse_hhmm_list(settings.PUSH_MARKET_CRON), push_market_summary)
    _schedule_push_times("push_brief", _parse_hhmm_list(settings.PUSH_DAILY_BRIEF_CRON), push_daily_brief)
    start_feishu_ws_consumer()
    scheduler.start()
    logger.info("Scheduler started (priority news: 45s, full news: %ds, markets: %ds, events: 300s, SEC: 180s, calendar: 600s)",
                settings.RSS_REFRESH_INTERVAL, settings.MARKET_REFRESH_INTERVAL)

    asyncio.create_task(refresh_news())
    asyncio.create_task(refresh_markets())
    asyncio.create_task(refresh_events())
    asyncio.create_task(refresh_sec())
    asyncio.create_task(refresh_calendar())

    if settings.TELEGRAM_API_ID and settings.TELEGRAM_API_HASH:
        asyncio.create_task(start_telegram_monitor(callback=on_telegram_message))

    asyncio.create_task(run_jin10_flash(_process_news_items))
    asyncio.create_task(run_jin10_http_poll(_process_news_items))
    asyncio.create_task(run_xuangubao_flash(_process_news_items))
    logger.info("Flash news: Jin10 (WS+HTTP) + XuanGuBao started")
    logger.info("Push channels: %s", enabled_channels() or ["none"])

    yield

    scheduler.shutdown()
    if _feishu_ws_stop is not None:
        _feishu_ws_stop.set()


app = FastAPI(title="Finance Monitor", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─── WebSocket ───────────────────────────────────────────────────────

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        if _market_cache:
            await websocket.send_text(json.dumps({
                "type": "market_update",
                "data": _market_cache,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }, default=str))
        if _news_cache:
            await websocket.send_text(json.dumps({
                "type": "news_update",
                "data": _news_cache[:50],
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }, default=str))
        if _sec_cache:
            await websocket.send_text(json.dumps({
                "type": "sec_update",
                "data": _sec_cache,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }, default=str))
        if _calendar_cache:
            await websocket.send_text(json.dumps({
                "type": "calendar_update",
                "data": _calendar_cache,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }, default=str))

        while True:
            data = await websocket.receive_text()
            msg = json.loads(data)
            if msg.get("type") == "ping":
                await websocket.send_text(json.dumps({"type": "pong"}))
    except WebSocketDisconnect:
        await manager.disconnect(websocket)
    except Exception:
        await manager.disconnect(websocket)


# ─── Feishu interactive consumer (WebSocket long connection) ───────

FEISHU_WS_RETRY_SECONDS = 60
_feishu_ws_last_auth_error: float = 0.0
_feishu_ws_task: asyncio.Task | None = None
_feishu_ws_stop: asyncio.Event | None = None


async def _feishu_message_loop(stop: asyncio.Event):
    """Receive messages sent to the bot (e.g. "status", "push") over Feishu WS.

    Runs only when FEISHU_APP_ID/SECRET are set and the app has the long-connection
    event subscription enabled. Any failure stops the loop; pushes do not depend on it.
    """
    try:
        import lark_oapi as lark
        from lark_oapi.api.im.v1 import P2ImMessageReceiveV1
    except ImportError:
        logger.info("lark-oapi not installed; Feishu interactive messages disabled")
        return

    loop = asyncio.get_running_loop()

    def on_message(data: P2ImMessageReceiveV1):
        try:
            msg = data.event.message if data.event else None
            if msg is None:
                return
            content = json.loads(msg.content or "{}")
            text = (content.get("text") or "").strip() or " ".join(
                run.get("text", "") for para in content.get("content", []) for run in para
            ).strip()
            asyncio.run_coroutine_threadsafe(_handle_feishu_command(text, msg.chat_id), loop)
        except Exception as e:
            logger.warning("Feishu message handling failed: %s", e)

    handler = (
        lark.EventDispatcherHandler.builder("", "")
        .register_p2_im_message_receive_v1(on_message)
        .build()
    )
    # The WS client owns its own event loop; run client.start() in a dedicated
    # thread so it does not clash with the FastAPI/asyncio loop. Handlers reach
    # this loop through run_coroutine_threadsafe above.
    client = lark.ws.Client(
        settings.FEISHU_APP_ID,
        settings.FEISHU_APP_SECRET,
        event_handler=handler,
        log_level=lark.LogLevel.INFO,
    )

    def _run_client():
        while not stop.is_set():
            try:
                client.start()
                return
            except Exception as e:  # pragma: no cover - depends on the remote endpoint
                if not _stop_after_retry(e):
                    return
                logger.warning("Feishu interactive bot disconnected (%s); retrying in %ss", e, FEISHU_WS_RETRY_SECONDS)
                if stop.wait(FEISHU_WS_RETRY_SECONDS):
                    return

    thread = threading.Thread(target=_run_client, name="feishu-ws", daemon=True)
    thread.start()
    logger.info("Feishu interactive bot starting (WebSocket long connection)")
    await stop.wait()


def _stop_after_retry(e: Exception) -> bool:
    """Stop retrying on credential/config errors (code 10003 / 10014), retry transient ones."""
    global _feishu_ws_last_auth_error
    lifetime = time.time() - _feishu_ws_last_auth_error
    _feishu_ws_last_auth_error = time.time()
    message = str(e)
    if "10003" in message or "10014" in message or "app_id" in message:
        logger.error("Feishu interactive bot disabled: check FEISHU_APP_ID / FEISHU_APP_SECRET (%s)", message[:160])
        return False
    # Guard against tight reconnect loops on repeated failures
    return lifetime > 30 or lifetime == 0


async def _handle_feishu_command(text: str, chat_id: str):
    """Minimal command surface for messages sent to the Feishu bot."""
    import feishu_bot as fb
    cmd = text.lower()
    if cmd in ("status", "状态"):
        stats = await get_stats()
        reply = (
            f"**Finance Monitor 状态**\n"
            f"推送: {'开' if settings.PUSH_ENABLED else '关'} · 渠道: {', '.join(enabled_channels()) or '无'}\n"
            f"新闻: {stats.get('total_news', 0)} · 行情: {len(_market_cache)} · 预警规则: {stats.get('active_alerts', 0)}"
        )
    elif cmd in ("push", "推送", "行情"):
        if not _market_cache:
            reply = "暂无行情数据"
        else:
            await feishu_bot.send_market_summary(_market_cache)
            return
    else:
        reply = "可用指令：status（状态）/ push（推送行情）"
    await fb.send_feishu_message(reply, chat_id=chat_id)


def start_feishu_ws_consumer():
    global _feishu_ws_task, _feishu_ws_stop
    if not (settings.FEISHU_APP_ID and settings.FEISHU_APP_SECRET):
        return
    _feishu_ws_stop = asyncio.Event()
    _feishu_ws_task = asyncio.create_task(_feishu_message_loop(_feishu_ws_stop))


# ─── Push Config API ────────────────────────────────────────────────

def _push_config_payload() -> dict:
    return {
        "enabled": settings.PUSH_ENABLED,
        "channels": list(settings.PUSH_CHANNELS),
        "min_level": settings.PUSH_MIN_LEVEL,
        "rate_limit": settings.PUSH_RATE_LIMIT,
        "rate_window": settings.PUSH_RATE_WINDOW,
        "quiet_start": settings.PUSH_QUIET_START,
        "quiet_end": settings.PUSH_QUIET_END,
        "market_summary": settings.PUSH_MARKET_SUMMARY,
        "market_cron": settings.PUSH_MARKET_CRON,
        "daily_brief": settings.PUSH_DAILY_BRIEF,
        "daily_brief_cron": settings.PUSH_DAILY_BRIEF_CRON,
        "telegram_configured": bool(settings.TELEGRAM_BOT_TOKEN and settings.TELEGRAM_CHAT_ID),
        "feishu": {
            "app_configured": bool(settings.FEISHU_APP_ID and settings.FEISHU_APP_SECRET),
            "chat_configured": bool(settings.FEISHU_CHAT_ID),
            "chat_id": settings.FEISHU_CHAT_ID,
            "configured": bool(settings.FEISHU_APP_ID and settings.FEISHU_APP_SECRET and settings.FEISHU_CHAT_ID),
        },
        # Legacy Telegram-only fields, kept for older clients
        "bot_configured": bool(settings.TELEGRAM_BOT_TOKEN),
        "chat_id_configured": bool(settings.TELEGRAM_CHAT_ID),
        "stats": get_push_stats(),
    }


async def _apply_push_update(
    enabled: bool | None = None,
    channels: str | None = None,
    min_level: str | None = None,
    rate_limit: int | None = None,
    rate_window: int | None = None,
    quiet_start: str | None = None,
    quiet_end: str | None = None,
    market_summary: bool | None = None,
    market_cron: str | None = None,
    daily_brief: bool | None = None,
    daily_brief_cron: str | None = None,
):
    to_persist: dict[str, str] = {}
    if enabled is not None:
        settings.PUSH_ENABLED = enabled
        to_persist["PUSH_ENABLED"] = str(enabled)
    if channels is not None:
        # e.g. "telegram,feishu"; unknown names are ignored
        parsed = [c.strip().lower() for c in channels.split(",") if c.strip().lower() in ("telegram", "feishu")]
        settings.PUSH_CHANNELS = parsed
        to_persist["PUSH_CHANNELS"] = ",".join(parsed)
    if min_level is not None and min_level in ("info", "warning", "critical"):
        settings.PUSH_MIN_LEVEL = min_level
        to_persist["PUSH_MIN_LEVEL"] = min_level
    if rate_limit is not None and 1 <= rate_limit <= 1000:
        settings.PUSH_RATE_LIMIT = rate_limit
        to_persist["PUSH_RATE_LIMIT"] = str(rate_limit)
    if rate_window is not None and 10 <= rate_window <= 3600:
        settings.PUSH_RATE_WINDOW = rate_window
        to_persist["PUSH_RATE_WINDOW"] = str(rate_window)
    if quiet_start is not None:
        settings.PUSH_QUIET_START = quiet_start
        to_persist["PUSH_QUIET_START"] = quiet_start
    if quiet_end is not None:
        settings.PUSH_QUIET_END = quiet_end
        to_persist["PUSH_QUIET_END"] = quiet_end
    if market_summary is not None:
        settings.PUSH_MARKET_SUMMARY = market_summary
        to_persist["PUSH_MARKET_SUMMARY"] = str(market_summary)
    if market_cron is not None:
        settings.PUSH_MARKET_CRON = market_cron
        to_persist["PUSH_MARKET_CRON"] = market_cron
        _schedule_push_times("push_market", _parse_hhmm_list(market_cron), push_market_summary)
    if daily_brief is not None:
        settings.PUSH_DAILY_BRIEF = daily_brief
        to_persist["PUSH_DAILY_BRIEF"] = str(daily_brief)
    if daily_brief_cron is not None:
        settings.PUSH_DAILY_BRIEF_CRON = daily_brief_cron
        to_persist["PUSH_DAILY_BRIEF_CRON"] = daily_brief_cron
        _schedule_push_times("push_brief", _parse_hhmm_list(daily_brief_cron), push_daily_brief)
    if to_persist:
        await save_settings(to_persist)
    return {"status": "ok"}


@app.get("/api/config/push")
async def api_get_push_config():
    return _push_config_payload()


@app.post("/api/config/push")
async def api_update_push_config(
    enabled: bool | None = None,
    channels: str | None = None,
    min_level: str | None = None,
    rate_limit: int | None = None,
    rate_window: int | None = None,
    quiet_start: str | None = None,
    quiet_end: str | None = None,
    market_summary: bool | None = None,
    market_cron: str | None = None,
    daily_brief: bool | None = None,
    daily_brief_cron: str | None = None,
):
    return await _apply_push_update(
        enabled=enabled, channels=channels, min_level=min_level,
        rate_limit=rate_limit, rate_window=rate_window,
        quiet_start=quiet_start, quiet_end=quiet_end,
        market_summary=market_summary, market_cron=market_cron,
        daily_brief=daily_brief, daily_brief_cron=daily_brief_cron,
    )


@app.post("/api/config/feishu")
async def api_update_feishu_config(
    app_id: str = "",
    app_secret: str = "",
    chat_id: str = "",
):
    """Save Feishu bot credentials / target chat. Empty fields are left unchanged."""
    to_persist: dict[str, str] = {}
    if app_id:
        settings.FEISHU_APP_ID = app_id.strip()
        to_persist["FEISHU_APP_ID"] = settings.FEISHU_APP_ID
    if app_secret:
        settings.FEISHU_APP_SECRET = app_secret.strip()
        to_persist["FEISHU_APP_SECRET"] = settings.FEISHU_APP_SECRET
        feishu_bot._forget_token()
    if chat_id:
        settings.FEISHU_CHAT_ID = chat_id.strip()
        to_persist["FEISHU_CHAT_ID"] = settings.FEISHU_CHAT_ID
    if to_persist:
        await save_settings(to_persist)
    return {"status": "ok", "feishu": _push_config_payload()["feishu"]}


@app.post("/api/feishu/test")
async def api_feishu_test():
    """Send a test alert to the configured Feishu chat and report what happened."""
    if not feishu_bot.is_configured():
        return {"sent": False, "error": "Feishu not configured: set FEISHU_APP_ID, FEISHU_APP_SECRET and FEISHU_CHAT_ID"}
    chat = await feishu_bot.check_bot_in_chat()
    text = (
        "**Finance Monitor 测试消息**\n\n"
        "飞书推送配置正常，关键词预警、定时行情与 AI 简报将通过此机器人推送。\n"
        f"🕐 {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}"
    )
    sent = await feishu_bot.send_alert(text=text, level=AlertLevel.INFO, source="Feishu test")
    return {"sent": sent, "chat_check": chat}


@app.post("/api/feishu/send-market")
async def api_feishu_send_market():
    if not _market_cache:
        return {"error": "No market data available yet."}
    return {"sent": await feishu_bot.send_market_summary(_market_cache)}


# ─── LLM Config API ─────────────────────────────────────────────────

@app.get("/api/config/llm")
async def api_get_llm_config():
    return {
        "api_key": bool(settings.OPENAI_API_KEY),
        "api_key_preview": settings.OPENAI_API_KEY[:8] + "..." if settings.OPENAI_API_KEY else "",
        "base_url": settings.OPENAI_BASE_URL,
        "model": settings.OPENAI_MODEL,
        "brief_language": settings.BRIEF_LANGUAGE,
    }


@app.post("/api/config/llm")
async def api_update_llm_config(
    api_key: str = "",
    base_url: str = "",
    model: str = "",
    brief_language: str = "",
):
    updated = {}
    to_persist = {}
    if api_key:
        settings.OPENAI_API_KEY = api_key
        to_persist["OPENAI_API_KEY"] = api_key
        import ai_service
        ai_service._client = None
        updated["api_key"] = True
    if base_url:
        settings.OPENAI_BASE_URL = base_url
        to_persist["OPENAI_BASE_URL"] = base_url
        import ai_service
        ai_service._client = None
        updated["base_url"] = base_url
    if model:
        settings.OPENAI_MODEL = model
        to_persist["OPENAI_MODEL"] = model
        updated["model"] = model
    if brief_language and brief_language in ("zh", "en"):
        settings.BRIEF_LANGUAGE = brief_language
        to_persist["BRIEF_LANGUAGE"] = brief_language
        updated["brief_language"] = brief_language
    if to_persist:
        await save_settings(to_persist)
    return {"status": "ok", "updated": updated}


# ─── Telegram Auth API ───────────────────────────────────────────────

@app.get("/api/telegram/auth")
async def api_telegram_auth_status():
    return get_auth_status()


@app.post("/api/telegram/auth/request-code")
async def api_telegram_request_code():
    return await request_login_code()


@app.post("/api/telegram/auth/verify-code")
async def api_telegram_verify_code(code: str = ""):
    if not code:
        return {"success": False, "error": "Code is required"}
    result = await verify_code(code.strip())
    if result.get("success"):
        await start_monitor_after_auth(callback=on_telegram_message)
    return result


@app.post("/api/telegram/auth/verify-password")
async def api_telegram_verify_password(password: str = ""):
    if not password:
        return {"success": False, "error": "Password is required"}
    result = await verify_password(password)
    if result.get("success"):
        await start_monitor_after_auth(callback=on_telegram_message)
    return result


# ─── REST API ────────────────────────────────────────────────────────

@app.get("/api/kline/{symbol}")
async def api_get_kline(symbol: str, period: str = "3mo", interval: str = "1d"):
    """Fetch OHLCV kline data for a symbol via yfinance."""
    import asyncio
    from functools import partial

    def _fetch(sym: str, prd: str, intv: str):
        import yfinance as yf
        ticker = yf.Ticker(sym)
        hist = ticker.history(period=prd, interval=intv)
        if hist.empty:
            return []
        records = []
        for idx, row in hist.iterrows():
            records.append({
                "date": idx.strftime("%Y-%m-%d %H:%M") if intv in ("1h", "30m", "15m", "5m") else idx.strftime("%Y-%m-%d"),
                "open": round(row["Open"], 4),
                "high": round(row["High"], 4),
                "low": round(row["Low"], 4),
                "close": round(row["Close"], 4),
                "volume": int(row["Volume"]),
            })
        return records

    # Map symbols from other sources to yfinance format
    yf_map = {
        "BTC": "BTC-USD", "ETH": "ETH-USD", "SOL": "SOL-USD", "XRP": "XRP-USD",
        "BNB": "BNB-USD", "ADA": "ADA-USD", "DOGE": "DOGE-USD", "DOT": "DOT-USD",
        "AVAX": "AVAX-USD", "LINK": "LINK-USD", "TRX": "TRX-USD", "LTC": "LTC-USD",
        "UNI": "UNI-USD", "MATIC": "MATIC-USD", "APT": "APT-USD", "ARB": "ARB-USD",
        "OP": "OP-USD", "SUI": "SUI-USD",
        "EURUSD": "EURUSD=X", "GBPUSD": "GBPUSD=X", "USDJPY": "USDJPY=X",
        "USDCNY": "USDCNY=X", "USDCHF": "USDCHF=X", "AUDUSD": "AUDUSD=X",
    }
    yf_symbol = yf_map.get(symbol, symbol)

    loop = asyncio.get_event_loop()
    data = await loop.run_in_executor(None, partial(_fetch, yf_symbol, period, interval))
    return {"symbol": symbol, "period": period, "interval": interval, "data": data}


@app.get("/api/news")
async def api_get_news(
    limit: int = Query(100, ge=1, le=500),
    category: str = Query(""),
    offset: int = Query(0, ge=0),
):
    items = await get_news(limit=limit, category=category, offset=offset)
    return {"items": items, "total": len(items)}


@app.get("/api/markets")
async def api_get_markets():
    if _market_cache:
        return {"quotes": _market_cache, "sources": get_source_status()}
    quotes = await fetch_all_market_data()
    return {"quotes": [q.model_dump(mode="json") for q in quotes], "sources": get_source_status()}


@app.post("/api/markets/refresh")
async def api_refresh_markets():
    await refresh_markets()
    return {"status": "ok", "count": len(_market_cache)}


@app.get("/api/telegram")
async def api_get_telegram(limit: int = Query(100, ge=1, le=500)):
    messages = await get_telegram_messages(limit=limit)
    return {"messages": messages, "monitor_active": tg_is_running()}


@app.get("/api/alerts")
async def api_get_alerts():
    rules = await get_alert_rules()
    return {"rules": rules}


@app.post("/api/alerts")
async def api_create_alert(rule: AlertRule):
    if not rule.id:
        rule.id = str(uuid.uuid4())[:8]
    await save_alert_rule(rule.model_dump())
    return {"status": "created", "rule": rule.model_dump()}


@app.delete("/api/alerts/{rule_id}")
async def api_delete_alert(rule_id: str):
    await delete_alert_rule(rule_id)
    return {"status": "deleted"}


@app.get("/api/brief")
async def api_get_brief():
    brief = await get_latest_brief()
    return {"brief": brief}


@app.post("/api/brief/generate")
async def api_generate_brief():
    news = await get_news(limit=30)
    brief = await generate_brief(news)
    if brief:
        await save_brief(brief.model_dump(mode="json"))
        return {"brief": brief.model_dump(mode="json")}
    return {"brief": None, "error": "AI not configured or generation failed"}


@app.post("/api/push/send")
async def api_send_push(text: str = "", channel: str = ""):
    """Send a plain text message through one push channel (or all enabled ones)."""
    if not text:
        return {"error": "text is required"}
    channels = [channel] if channel in ("telegram", "feishu") else enabled_channels()
    sent: dict[str, bool] = {}
    for ch in channels:
        if ch == "telegram":
            sent[ch] = await telegram_bot.send_alert(text)
        elif ch == "feishu":
            sent[ch] = await feishu_bot.send_alert(text, level=AlertLevel.INFO)
    return {"sent": any(sent.values()), "channels": sent}


@app.post("/api/push/send-brief")
async def api_send_brief_push():
    brief = await get_latest_brief()
    if not brief:
        return {"error": "No brief available. Generate one first."}
    channels = enabled_channels()
    sent = {}
    if "telegram" in channels:
        sent["telegram"] = await telegram_bot.send_daily_brief(brief["content"])
    if "feishu" in channels:
        sent["feishu"] = await feishu_bot.send_daily_brief(brief["content"])
    return {"sent": any(sent.values()), "channels": sent}


@app.post("/api/push/send-market")
async def api_send_market_push():
    if not _market_cache:
        return {"error": "No market data available yet."}
    channels = enabled_channels()
    sent = {}
    if "telegram" in channels:
        sent["telegram"] = await telegram_bot.send_market_summary(_market_cache)
    if "feishu" in channels:
        sent["feishu"] = await feishu_bot.send_market_summary(_market_cache)
    return {"sent": any(sent.values()), "channels": sent}


# ─── Telegram send API (Telegram-only, kept for existing clients) ───

@app.post("/api/telegram/send")
async def api_send_telegram(text: str = "", chat_id: str = ""):
    if not text:
        return {"error": "text is required"}
    success = await telegram_bot.send_alert(text=text, chat_id=chat_id or None)
    return {"sent": success}


@app.post("/api/telegram/send-brief")
async def api_send_brief_telegram():
    brief = await get_latest_brief()
    if not brief:
        return {"error": "No brief available. Generate one first."}
    success = await telegram_bot.send_daily_brief(brief["content"])
    return {"sent": success}


@app.post("/api/telegram/send-market")
async def api_send_market_telegram():
    if not _market_cache:
        return {"error": "No market data available yet."}
    success = await telegram_bot.send_market_summary(_market_cache)
    return {"sent": success}


@app.get("/api/stats")
async def api_get_stats():
    stats = await get_stats()
    stats["markets_tracked"] = len(_market_cache)
    stats["feeds_active"] = sum(len(feeds) for feeds in settings.RSS_FEEDS.values())
    stats["telegram_monitor"] = tg_is_running()
    stats["push_channels"] = enabled_channels()
    stats["last_update"] = datetime.now(timezone.utc).isoformat()
    return stats


@app.get("/api/events")
async def api_get_events():
    if _events_cache:
        return _events_cache
    return await fetch_all_events()


@app.get("/api/sec")
async def api_get_sec():
    if _sec_cache:
        return _sec_cache
    return await fetch_all_sec_data()


@app.get("/api/calendar")
async def api_get_calendar():
    if _calendar_cache:
        return _calendar_cache
    return await fetch_all_calendar_data()


@app.get("/api/sources")
async def api_get_sources():
    return {"sources": get_source_status()}


@app.post("/api/sources/keys")
async def api_update_source_keys(
    finnhub: str = "",
    alphavantage: str = "",
    twelvedata: str = "",
    tushare: str = "",
    tiingo: str = "",
):
    incoming = {
        "finnhub": finnhub,
        "alphavantage": alphavantage,
        "twelvedata": twelvedata,
        "tushare": tushare,
        "tiingo": tiingo,
    }
    to_persist: dict[str, str] = {}
    updated: list[str] = []
    for src, value in incoming.items():
        if not value:
            continue
        attr = SOURCE_KEY_MAP.get(src)
        if attr:
            setattr(settings, attr, value)
            to_persist[attr] = value
            updated.append(src)
    if to_persist:
        await save_settings(to_persist)
    if updated:
        asyncio.create_task(_refresh_market_after_key_change())
    return {"status": "ok", "updated": updated, "sources": get_source_status()}


@app.get("/api/config/feeds")
async def api_get_feeds():
    return {"feeds": settings.RSS_FEEDS}


@app.get("/api/config/keywords")
async def api_get_keywords():
    return {"keywords": settings.DEFAULT_KEYWORDS}


# ─── Serve Frontend (production) ────────────────────────────────────

import os
frontend_dist = os.path.join(os.path.dirname(__file__), "..", "frontend", "dist")
if os.path.isdir(frontend_dist):
    app.mount("/assets", StaticFiles(directory=os.path.join(frontend_dist, "assets")), name="assets")

    @app.get("/{full_path:path}")
    async def serve_frontend(full_path: str):
        file_path = os.path.join(frontend_dist, full_path)
        if os.path.isfile(file_path):
            return FileResponse(file_path)
        return FileResponse(os.path.join(frontend_dist, "index.html"))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host=settings.HOST, port=settings.PORT, reload=True)
