import logging
import re
from datetime import datetime, timezone

from telegram import Bot
from telegram.constants import ParseMode

from config import settings
from models import AlertLevel

logger = logging.getLogger(__name__)

_bot: Bot | None = None


def get_bot() -> Bot | None:
    global _bot
    if _bot is None and settings.TELEGRAM_BOT_TOKEN:
        _bot = Bot(token=settings.TELEGRAM_BOT_TOKEN)
    return _bot


LEVEL_EMOJI = {
    AlertLevel.INFO: "ℹ️",
    AlertLevel.WARNING: "⚠️",
    AlertLevel.CRITICAL: "🚨",
}

SECTION_ICONS = {
    "市场情绪总览": "🌡",
    "核心市场动态": "📊",
    "SEC 与监管信号": "🏛",
    "投资机会与风险": "💡",
    "操作建议": "🎯",
    "Market Sentiment": "🌡",
    "Key Market": "📊",
    "SEC": "🏛",
    "Opportunities": "💡",
    "Actionable": "🎯",
}


def _md_to_tg_html(text: str) -> str:
    """Convert Markdown-style formatting to Telegram HTML."""
    # Protect complete [label](url) links so their bold parts are not rewritten,
    # then render them as Telegram <a href> after the other inline formatting.
    links: list[tuple[str, str]] = []

    def _stash(m: re.Match) -> str:
        links.append((m.group(1), m.group(2)))
        return f"\x00{len(links) - 1}\x00"

    text = re.sub(r'\[([^\]\n]+?)\]\((https?://[^\s)]+?)\)', _stash, text)
    text = text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
    text = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', text)
    text = re.sub(r'(?<!\*)\*([^*]+?)\*(?!\*)', r'<i>\1</i>', text)
    text = re.sub(r'`([^`]+?)`', r'<code>\1</code>', text)
    for idx, (label, href) in enumerate(links):
        href = href.replace('&', '&amp;').replace('"', '&quot;')
        label = label.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
        text = text.replace(f"\x00{idx}\x00", f'<a href="{href}">{label}</a>')

    lines = text.split('\n')
    result = []
    for line in lines:
        m = re.match(r'^(\d+)\.\s*<b>(.+?)</b>[：:]\s*(.*)', line)
        if m:
            num, title, rest = m.group(1), m.group(2), m.group(3)
            icon = "📌"
            for keyword, emoji in SECTION_ICONS.items():
                if keyword in title:
                    icon = emoji
                    break
            result.append(f"\n{icon} <b>{title}</b>")
            if rest.strip():
                result.append(rest)
            continue

        m2 = re.match(r'^\s*[-–•]\s+(.*)', line)
        if m2:
            result.append(f"  ▸ {m2.group(1)}")
            continue

        result.append(line)

    return '\n'.join(result)


async def send_alert(
    text: str,
    level: AlertLevel = AlertLevel.WARNING,
    chat_id: str | None = None,
    source: str = "",
    uuid: str | None = None,
):
    bot = get_bot()
    if not bot:
        logger.warning("Telegram bot not configured, skipping alert")
        return False

    target = chat_id or settings.TELEGRAM_CHAT_ID
    if not target:
        logger.warning("No chat_id configured for Telegram alerts")
        return False

    # uuid is a Feishu idempotency key; Telegram needs none.
    emoji = LEVEL_EMOJI.get(level, "ℹ️")
    level_label = level.value.upper()
    ts = datetime.now(timezone.utc).strftime("%H:%M UTC")

    message = f"{emoji} <b>[{level_label}]</b> {ts}\n\n{text}"
    if source:
        message += f"\n\n📡 Source: {source}"

    try:
        await bot.send_message(
            chat_id=target,
            text=message,
            parse_mode=ParseMode.HTML,
            disable_web_page_preview=True,
        )
        logger.info(f"Alert sent to {target}: {text[:80]}...")
        return True
    except Exception as e:
        logger.error(f"Failed to send Telegram alert: {e}")
        return False


def _fg_bar(value: int) -> str:
    """Render a visual gauge bar for Fear & Greed Index."""
    filled = round(value / 100 * 10)
    bar = "█" * filled + "░" * (10 - filled)
    if value <= 25:
        emoji = "😱"
    elif value <= 45:
        emoji = "😟"
    elif value <= 55:
        emoji = "😐"
    elif value <= 75:
        emoji = "😊"
    else:
        emoji = "🤑"
    return f"{emoji} [{bar}] {value}/100"


async def _get_fg_line() -> str:
    """Build a Fear & Greed summary line for the brief."""
    try:
        from sources.events import fetch_fear_greed
        fg = await fetch_fear_greed()
        if not fg:
            return ""
        val = fg.get("value", 0)
        label = fg.get("label", "")
        bar = _fg_bar(val)
        history = fg.get("history", [])
        trend = ""
        if len(history) >= 2:
            prev = history[1].get("value", val)
            diff = val - prev
            if diff > 0:
                trend = f" ↑{diff}"
            elif diff < 0:
                trend = f" ↓{abs(diff)}"
            else:
                trend = " →"

        if settings.BRIEF_LANGUAGE == "zh":
            label_text = "恐慌贪婪指数"
        else:
            label_text = "Fear &amp; Greed Index"

        return (
            f"\n🎯 <b>{label_text}</b>\n"
            f"   {bar} (<b>{label}</b>){trend}\n"
        )
    except Exception as e:
        logger.debug(f"Failed to fetch Fear & Greed for brief push: {e}")
        return ""


async def send_daily_brief(brief_text: str, chat_id: str | None = None):
    bot = get_bot()
    if not bot:
        return False

    target = chat_id or settings.TELEGRAM_CHAT_ID
    if not target:
        return False

    date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    now_str = datetime.now(timezone.utc).strftime("%H:%M UTC")
    is_zh = settings.BRIEF_LANGUAGE == "zh"

    divider = "━━━━━━━━━━━━━━━━━━━━"
    fg_line = await _get_fg_line()
    formatted_body = _md_to_tg_html(brief_text)

    if is_zh:
        header = (
            f"📊 <b>金融监控 · 每日智能简报</b>\n"
            f"📅 {date_str}  ·  🕐 {now_str}\n"
            f"{divider}"
        )
        footer = (
            f"\n{divider}\n"
            f"🤖 <i>由 AI 自动生成 · Finance Monitor</i>"
        )
    else:
        header = (
            f"📊 <b>Finance Monitor · Daily Brief</b>\n"
            f"📅 {date_str}  ·  🕐 {now_str}\n"
            f"{divider}"
        )
        footer = (
            f"\n{divider}\n"
            f"🤖 <i>Auto-generated by AI · Finance Monitor</i>"
        )

    fg_section = ""
    if fg_line:
        fg_section = f"\n{fg_line}"

    message = f"{header}{fg_section}\n{formatted_body}{footer}"

    try:
        if len(message) > 4096:
            chunks = _split_message(message, 4096)
            for chunk in chunks:
                await bot.send_message(
                    chat_id=target,
                    text=chunk,
                    parse_mode=ParseMode.HTML,
                    disable_web_page_preview=True,
                )
        else:
            await bot.send_message(
                chat_id=target,
                text=message,
                parse_mode=ParseMode.HTML,
                disable_web_page_preview=True,
            )
        return True
    except Exception as e:
        logger.error(f"Failed to send daily brief: {e}")
        return False


def _split_message(text: str, max_len: int = 4096) -> list[str]:
    """Split a long message at paragraph boundaries to preserve formatting."""
    if len(text) <= max_len:
        return [text]

    chunks = []
    while text:
        if len(text) <= max_len:
            chunks.append(text)
            break
        split_at = text.rfind('\n\n', 0, max_len)
        if split_at == -1:
            split_at = text.rfind('\n', 0, max_len)
        if split_at == -1:
            split_at = max_len
        chunks.append(text[:split_at])
        text = text[split_at:].lstrip('\n')
    return chunks


async def send_market_summary(quotes: list[dict], chat_id: str | None = None):
    bot = get_bot()
    if not bot:
        return False

    target = chat_id or settings.TELEGRAM_CHAT_ID
    if not target:
        return False

    lines = ["📈 <b>市场行情快照</b>\n"] if settings.BRIEF_LANGUAGE == "zh" else ["📈 <b>Market Snapshot</b>\n"]
    for q in quotes:
        arrow = "🟢" if q.get("change", 0) >= 0 else "🔴"
        pct = q.get("change_pct", 0)
        lines.append(
            f"{arrow} <b>{q['name']}</b>: {q['price']:,.2f} ({pct:+.2f}%)"
        )

    message = "\n".join(lines)
    try:
        await bot.send_message(
            chat_id=target,
            text=message,
            parse_mode=ParseMode.HTML,
            disable_web_page_preview=True,
        )
        return True
    except Exception as e:
        logger.error(f"Failed to send market summary: {e}")
        return False
