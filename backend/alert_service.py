import hashlib
import logging
import time
from datetime import datetime
from collections import deque

from models import NewsItem, TelegramMessage, AlertLevel
import telegram_bot
import feishu_bot
from database import get_alert_rules
from config import settings

logger = logging.getLogger(__name__)

LEVEL_ORDER = {"info": 0, "warning": 1, "critical": 2}

_send_timestamps: deque[float] = deque()


def _level_ge(level: str, min_level: str) -> bool:
    return LEVEL_ORDER.get(level, 0) >= LEVEL_ORDER.get(min_level, 0)


def _in_quiet_hours() -> bool:
    if not settings.PUSH_QUIET_START or not settings.PUSH_QUIET_END:
        return False
    try:
        now = datetime.now().strftime("%H:%M")
        start = settings.PUSH_QUIET_START
        end = settings.PUSH_QUIET_END
        if start <= end:
            return start <= now <= end
        else:
            return now >= start or now <= end
    except Exception:
        return False


def _plain(text: str) -> str:
    """Neutralise characters that the Markdown renderers would interpret."""
    for ch in ("*", "`", "["):
        text = text.replace(ch, "")
    return text


def _rate_limited() -> bool:
    now = time.time()
    window = settings.PUSH_RATE_WINDOW
    while _send_timestamps and _send_timestamps[0] < now - window:
        _send_timestamps.popleft()
    return len(_send_timestamps) >= settings.PUSH_RATE_LIMIT


def _record_send():
    _send_timestamps.append(time.time())


def enabled_channels() -> list[str]:
    """Push channels switched on: PUSH_CHANNELS entries with credentials present."""
    channels = list(settings.PUSH_CHANNELS)
    if "feishu" in channels and not (
        settings.FEISHU_APP_ID and settings.FEISHU_APP_SECRET and settings.FEISHU_CHAT_ID
    ):
        logger.warning("Feishu push selected but FEISHU_APP_ID / FEISHU_APP_SECRET / FEISHU_CHAT_ID missing")
        channels.remove("feishu")
    return channels


async def _deliver(markdown: str, level: AlertLevel, source: str, uuid: str) -> bool:
    """Send one alert to every enabled channel; True if at least one delivery succeeded."""
    if not enabled_channels():
        logger.warning("No push channel configured, alert dropped")
        return False
    # Markdown is rendered to Telegram HTML or Feishu post by the respective sender.
    results = {
        channel: await sender(text=markdown, level=level, source=source, uuid=f"{uuid}-{channel}")
        for channel, sender in (
            ("telegram", telegram_bot.send_alert),
            ("feishu", feishu_bot.send_alert),
        )
        if channel in enabled_channels()
    }
    if any(results.values()):
        return True
    logger.error("Push failed on every channel: %s", results)
    return False


def _push_uuid(item_id: str, rule_id: str = "") -> str:
    """Stable per-alert id so a retried Feishu request is not posted twice."""
    raw = f"{item_id}:{rule_id}:{int(time.time() // 3600)}"
    return "fm-" + hashlib.sha1(raw.encode()).hexdigest()[:40]


async def _try_send(text: str, level: AlertLevel, source: str = "", uuid: str = "") -> bool:
    if not settings.PUSH_ENABLED:
        return False
    if not _level_ge(level.value, settings.PUSH_MIN_LEVEL):
        return False
    if _in_quiet_hours():
        logger.debug("Push skipped: quiet hours")
        return False
    if _rate_limited():
        logger.warning("Push rate limited: %d/%d in %ds window",
                        len(_send_timestamps), settings.PUSH_RATE_LIMIT, settings.PUSH_RATE_WINDOW)
        return False

    result = await _deliver(markdown=text, level=level, source=source, uuid=uuid or _push_uuid(text[:64]))
    if result:
        _record_send()
    return result


async def process_news_alerts(items: list[NewsItem]):
    """Check news items against alert rules and send push notifications (Telegram / Feishu)."""
    rules = await get_alert_rules()
    if not rules:
        return

    for item in items:
        if item.alert_level == AlertLevel.INFO:
            continue

        for rule in rules:
            if not rule.get("active"):
                continue

            keywords = rule.get("keywords", [])
            if not keywords:
                continue

            text_to_check = f"{item.title} {item.summary}".lower()
            matched = [kw for kw in keywords if kw.lower() in text_to_check]

            if matched and rule.get("notify_telegram"):
                alert_text = (
                    f"**{_plain(item.title)}**\n\n"
                    f"{_plain(item.summary[:300])}\n\n"
                    f"🏷 Keywords: {', '.join(matched)}"
                )
                if item.url:
                    alert_text += f"\n🔗 {item.url}"
                await _try_send(
                    text=alert_text,
                    level=AlertLevel(rule.get("level", "warning")),
                    source=item.source,
                    uuid=_push_uuid(item.id, rule.get("id", "")),
                )


async def process_telegram_alerts(msg: TelegramMessage):
    """Check Telegram messages against alert rules."""
    if msg.alert_level == AlertLevel.INFO:
        return

    if msg.keywords_matched:
        alert_text = (
            f"**Telegram Alert** from {msg.channel}\n\n"
            f"{_plain(msg.text[:500])}\n\n"
            f"🏷 Keywords: {', '.join(msg.keywords_matched)}"
        )
        await _try_send(
            text=alert_text,
            level=msg.alert_level,
            source=f"Telegram: {msg.channel}",
            uuid=_push_uuid(f"tg-{msg.id}", msg.channel),
        )


def get_push_stats() -> dict:
    now = time.time()
    window = settings.PUSH_RATE_WINDOW
    recent = sum(1 for ts in _send_timestamps if ts > now - window)
    return {
        "sent_in_window": recent,
        "rate_limit": settings.PUSH_RATE_LIMIT,
        "rate_window": settings.PUSH_RATE_WINDOW,
        "channels": enabled_channels(),
    }
