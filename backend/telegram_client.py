"""
Telegram channel monitor using Telethon.
Supports web-based authentication flow (no terminal input needed).
"""
import asyncio
import os
import logging
from datetime import datetime, timezone

from config import settings
from models import TelegramMessage, AlertLevel

logger = logging.getLogger(__name__)

_client = None
_message_callback = None
_running = False
_auth_state = "unknown"  # unknown | not_configured | need_code | need_password | authenticated | error
_auth_error = ""
_phone_code_hash = ""

SESSION_PATH = os.path.join(os.path.dirname(__file__), "finance_monitor_session")


def _check_keywords(text: str, keywords: list[str]) -> tuple[list[str], AlertLevel]:
    text_lower = text.lower()
    matched = [kw for kw in keywords if kw.lower() in text_lower]
    if not matched:
        return [], AlertLevel.INFO
    critical_words = {"crash", "black swan", "circuit breaker", "bank run", "breaking"}
    if any(kw.lower() in critical_words for kw in matched):
        return matched, AlertLevel.CRITICAL
    return matched, AlertLevel.WARNING


def _has_session() -> bool:
    return os.path.exists(SESSION_PATH + ".session")


def get_auth_status() -> dict:
    return {
        "state": _auth_state,
        "running": _running,
        "error": _auth_error,
        "has_session": _has_session(),
        "configured": bool(settings.TELEGRAM_PHONE),
        "phone": settings.TELEGRAM_PHONE[:4] + "****" + settings.TELEGRAM_PHONE[-2:] if settings.TELEGRAM_PHONE else "",
        "channels": settings.TELEGRAM_CHANNELS,
        "channels_count": len(settings.TELEGRAM_CHANNELS),
    }


async def _ensure_client():
    """Create the Telethon client if not already created."""
    global _client
    if _client is not None:
        return _client

    if not settings.TELEGRAM_API_ID or not settings.TELEGRAM_API_HASH:
        return None

    try:
        from telethon import TelegramClient
        _client = TelegramClient(
            SESSION_PATH,
            int(settings.TELEGRAM_API_ID),
            settings.TELEGRAM_API_HASH,
        )
        await _client.connect()
        return _client
    except Exception as e:
        logger.error(f"Failed to create Telegram client: {e}")
        return None


async def request_login_code() -> dict:
    """Step 1: Send verification code to the user's phone."""
    global _auth_state, _auth_error, _phone_code_hash

    if not settings.TELEGRAM_API_ID or not settings.TELEGRAM_API_HASH:
        _auth_state = "not_configured"
        return {"success": False, "error": "Telegram API credentials not configured in .env"}

    if not settings.TELEGRAM_PHONE:
        _auth_state = "not_configured"
        return {"success": False, "error": "TELEGRAM_PHONE not configured in .env"}

    try:
        client = await _ensure_client()
        if not client:
            return {"success": False, "error": "Failed to create Telegram client"}

        if await client.is_user_authorized():
            _auth_state = "authenticated"
            return {"success": True, "already_authorized": True}

        result = await client.send_code_request(settings.TELEGRAM_PHONE)
        _phone_code_hash = result.phone_code_hash
        _auth_state = "need_code"
        _auth_error = ""
        logger.info("Telegram verification code sent")
        return {"success": True, "already_authorized": False}
    except Exception as e:
        _auth_state = "error"
        _auth_error = str(e)
        logger.error(f"Failed to request login code: {e}")
        return {"success": False, "error": str(e)}


async def verify_code(code: str) -> dict:
    """Step 2: Verify the code the user received."""
    global _auth_state, _auth_error

    client = await _ensure_client()
    if not client:
        return {"success": False, "error": "No Telegram client"}

    try:
        await client.sign_in(settings.TELEGRAM_PHONE, code, phone_code_hash=_phone_code_hash)
        _auth_state = "authenticated"
        _auth_error = ""
        logger.info("Telegram authentication successful")
        return {"success": True}
    except Exception as e:
        err_str = str(e)
        if "Two-steps verification" in err_str or "password" in err_str.lower():
            _auth_state = "need_password"
            return {"success": False, "need_password": True, "error": "2FA enabled, please provide password"}
        _auth_state = "error"
        _auth_error = err_str
        logger.error(f"Code verification failed: {e}")
        return {"success": False, "error": err_str}


async def verify_password(password: str) -> dict:
    """Step 2b: If 2FA is enabled, verify the password."""
    global _auth_state, _auth_error

    client = await _ensure_client()
    if not client:
        return {"success": False, "error": "No Telegram client"}

    try:
        await client.sign_in(password=password)
        _auth_state = "authenticated"
        _auth_error = ""
        logger.info("Telegram 2FA authentication successful")
        return {"success": True}
    except Exception as e:
        _auth_state = "error"
        _auth_error = str(e)
        return {"success": False, "error": str(e)}


async def _fetch_channel_history(client, callback, limit_per_channel: int = 20):
    """Pull recent messages from each monitored channel on startup."""
    total = 0
    for channel_name in settings.TELEGRAM_CHANNELS:
        try:
            entity = await client.get_entity(channel_name)
            title = getattr(entity, "title", "") or channel_name
            messages = await client.get_messages(entity, limit=limit_per_channel)

            for m in reversed(messages):
                if not m.text:
                    continue

                matched, level = _check_keywords(m.text, settings.DEFAULT_KEYWORDS)

                msg = TelegramMessage(
                    id=m.id,
                    channel=title,
                    text=m.text,
                    date=m.date or datetime.now(timezone.utc),
                    media_type="photo" if m.photo else "",
                    alert_level=level,
                    keywords_matched=matched,
                )

                if callback:
                    await callback(msg)
                total += 1

        except Exception as e:
            logger.warning(f"Failed to fetch history for {channel_name}: {e}")

    logger.info(f"Fetched {total} historical messages from {len(settings.TELEGRAM_CHANNELS)} channels")


async def start_telegram_monitor(callback=None):
    """Start monitoring Telegram channels. Skips if not authenticated."""
    global _client, _message_callback, _running, _auth_state

    if not settings.TELEGRAM_API_ID or not settings.TELEGRAM_API_HASH:
        _auth_state = "not_configured"
        logger.warning("Telegram API credentials not configured.")
        return

    if not settings.TELEGRAM_CHANNELS:
        logger.warning("No Telegram channels configured.")
        return

    _message_callback = callback

    try:
        from telethon import events

        client = await _ensure_client()
        if not client:
            return

        if not await client.is_user_authorized():
            if _has_session():
                # Session exists but expired
                _auth_state = "need_code"
                logger.info("Telegram session expired. Please re-authenticate via the dashboard.")
            else:
                _auth_state = "need_code"
                logger.info("Telegram not authenticated. Please login via the dashboard.")
            return

        _auth_state = "authenticated"

        # Fetch recent history from each channel on startup
        await _fetch_channel_history(client, callback)

        @client.on(events.NewMessage(chats=settings.TELEGRAM_CHANNELS))
        async def handler(event):
            if not event.message or not event.message.text:
                return

            text = event.message.text
            matched, level = _check_keywords(text, settings.DEFAULT_KEYWORDS)

            channel_name = ""
            if event.chat:
                channel_name = getattr(event.chat, "title", "") or getattr(event.chat, "username", "")

            msg = TelegramMessage(
                id=event.message.id,
                channel=channel_name,
                text=text,
                date=event.message.date or datetime.now(timezone.utc),
                media_type="photo" if event.message.photo else "",
                alert_level=level,
                keywords_matched=matched,
            )

            if _message_callback:
                await _message_callback(msg)

        _running = True
        logger.info(f"Telegram monitor started. Watching {len(settings.TELEGRAM_CHANNELS)} channels.")
        await client.run_until_disconnected()
    except Exception as e:
        _auth_state = "error"
        logger.error(f"Telegram monitor error: {e}")
    finally:
        _running = False


async def start_monitor_after_auth(callback=None):
    """Called after successful web-based auth to start monitoring."""
    asyncio.create_task(start_telegram_monitor(callback=callback))


async def stop_telegram_monitor():
    global _client, _running
    if _client:
        await _client.disconnect()
        _running = False
        logger.info("Telegram monitor stopped.")


def is_running() -> bool:
    return _running
