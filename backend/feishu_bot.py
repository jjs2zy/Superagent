"""
Feishu (Lark) push notifications — the Feishu counterpart of telegram_bot.py.

Messages are delivered as rich-text `post` messages via the Feishu Open Platform
"send message" API (POST /open-apis/im/v1/messages), using the tenant access token
of a self-built app that has the bot ability enabled and is a member of the target
chat. Push alerts, daily briefs and market snapshots share the same Markdown subset
as the Telegram renderer, so message content is produced once in alert_service.py.

Configuration (.env):
  FEISHU_APP_ID, FEISHU_APP_SECRET — credentials of the bot app
  FEISHU_CHAT_ID                  — target chat (oc_...), or reply the app's DM with
                                    FEISHU_CHAT_ID=user:<open_id>
"""
import json
import logging
import re
import time
from datetime import datetime, timezone

import aiohttp

from config import settings
from models import AlertLevel

logger = logging.getLogger(__name__)

API_BASE = settings.FEISHU_API_BASE.rstrip("/")
# Feishu limits one post message body to ~30 KB; keep a safe margin around it.
MAX_CONTENT_BYTES = 30_000
HTTP_TIMEOUT = aiohttp.ClientTimeout(total=15)

LEVEL_EMOJI = {
    AlertLevel.INFO: "ℹ️",
    AlertLevel.WARNING: "⚠️",
    AlertLevel.CRITICAL: "🚨",
}

_token_cache: dict[str, float | str | None] = {"value": None, "expires": 0.0}


def is_configured() -> bool:
    return bool(settings.FEISHU_APP_ID and settings.FEISHU_APP_SECRET and settings.FEISHU_CHAT_ID)


def _forget_token():
    _token_cache["value"] = None
    _token_cache["expires"] = 0.0


async def get_tenant_token(session: aiohttp.ClientSession | None = None, force: bool = False) -> str | None:
    """Return a cached tenant_access_token, refreshing it shortly before expiry."""
    now = time.time()
    if not force and _token_cache["value"] and float(_token_cache["expires"]) > now:
        return str(_token_cache["value"])
    if not settings.FEISHU_APP_ID or not settings.FEISHU_APP_SECRET:
        logger.warning("Feishu app credentials not configured, skipping alert")
        return None

    own_session = session is None
    if own_session:
        session = aiohttp.ClientSession(timeout=HTTP_TIMEOUT)
    try:
        async with session.post(
            f"{API_BASE}/open-apis/auth/v3/tenant_access_token/internal",
            json={"app_id": settings.FEISHU_APP_ID, "app_secret": settings.FEISHU_APP_SECRET},
        ) as resp:
            data = await resp.json(content_type=None)
        if data.get("code") != 0 or not data.get("tenant_access_token"):
            logger.error("Feishu tenant token request failed: %s %s", data.get("code"), data.get("msg"))
            return None
        _token_cache["value"] = data["tenant_access_token"]
        # expire_in is in seconds; refresh 60s early
        _token_cache["expires"] = now + max(int(data.get("expire", 7200)) - 60, 60)
        return str(_token_cache["value"])
    except Exception as e:
        logger.error("Feishu tenant token request error: %s", e)
        return None
    finally:
        if own_session:
            await session.close()


# ─── Markdown → Feishu post ──────────────────────────────────────────

_INLINE_PATTERNS = [
    ("bold", re.compile(r"\*\*(.+?)\*\*")),
    ("italic", re.compile(r"(?<!\*)\*([^*\n]+?)\*(?!\*)")),
    ("code", re.compile(r"`([^`\n]+?)`")),
    ("link", re.compile(r"\[([^\]\n]+?)\]\((https?://[^\s)]+?)\)")),
]
_DELIMS = {"bold": "****", "italic": "**", "code": "``"}
# One alternation so matches keep source order. The link alternative comes first with
# plain groups, so a [label](url) is never split by bold/italic inside the label.
_LINK_RE = re.compile(r"\[([^\]\n]+?)\]\((https?://[^\s)]+?)\)")
_INLINE_RE = re.compile(
    "|".join(
        [f"(?P<link>{_LINK_RE.pattern})"]
        + [
            f"(?P<{name}>{pattern.pattern.replace('(?P<link>', '(').replace('(?P<link_href>', '(')})"
            for name, pattern in _INLINE_PATTERNS
            if name != "link"
        ]
    )
)


def _inline_elements(line: str) -> list[dict]:
    """Convert one line of Markdown-subset text into Feishu post inline elements."""
    elements: list[dict] = []
    pos = 0
    for m in _INLINE_RE.finditer(line):
        if m.start() > pos:
            elements.append({"tag": "text", "text": line[pos:m.start()]})
        if m.group("link") is not None:
            label, href = _LINK_RE.fullmatch(m.group("link")).groups()
            elements.append({"tag": "a", "text": label, "href": href})
        else:
            kind = next(name for name, _ in _INLINE_PATTERNS if name != "link" and m.group(name) is not None)
            elements.append({"tag": kind, "text": m.group(kind)[len(_DELIMS[kind]) // 2:-(len(_DELIMS[kind]) // 2)]})
        pos = m.end()
    if pos < len(line):
        elements.append({"tag": "text", "text": line[pos:]})
    return elements


def markdown_to_post_elements(markdown: str) -> list[list[dict]]:
    """Render the message Markdown subset into Feishu post `content` paragraphs.

    The alerts we send only use line breaks, **bold**, *italic*, `code`,
    [links](url) and dash/arrow bullets, so a line-based conversion keeps the
    formatting while giving Feishu native bold/link styling.
    """
    paragraphs: list[list[dict]] = []
    for raw in markdown.split("\n"):
        line = raw.rstrip()
        line = re.sub(r"^━+$", "─" * 18, line)
        line = re.sub(r"^(\s*)[-•]\s+", r"\1• ", line)
        elements = [e for e in _inline_elements(line) if e.get("text") != ""]
        if not elements:
            elements = [{"tag": "text", "text": ""}]
        paragraphs.append(elements)
    if not paragraphs:
        paragraphs = [[{"tag": "text", "text": ""}]]
    return paragraphs


def _chunk_paragraphs(
    paragraphs: list[list[dict]],
    max_bytes: int = MAX_CONTENT_BYTES,
) -> list[list[list[dict]]]:
    """Split post content into chunks small enough for one API call.

    Splits at line boundaries only when a message grows beyond `max_bytes`.
    """
    chunks: list[list[list[dict]]] = []
    n = len(paragraphs)
    start = 0
    while start < n:
        # Grow the chunk until the serialized post content would exceed the limit.
        lo, hi = start + 1, n
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if len(_post_payload(paragraphs[start:mid]).encode("utf-8")) <= max_bytes:
                lo = mid
            else:
                hi = mid - 1
        chunks.append(paragraphs[start:lo])
        start = lo
    return chunks


def _post_payload(content: list[list[dict]]) -> str:
    return json.dumps({"zh_cn": {"title": "", "content": content}}, ensure_ascii=False)


async def _send_post(
    session: aiohttp.ClientSession,
    token: str,
    receive_id: str,
    receive_id_type: str,
    content: str,
    uuid: str,
) -> tuple[bool, int]:
    """POST one message; return (ok, code). Refreshes the token once on auth errors."""
    for attempt in range(2):
        headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=utf-8"}
        body = {
            "receive_id": receive_id,
            "msg_type": "post",
            "content": content,
            "uuid": uuid,
        }
        try:
            async with session.post(
                f"{API_BASE}/open-apis/im/v1/messages",
                params={"receive_id_type": receive_id_type},
                json=body,
                headers=headers,
            ) as resp:
                data = await resp.json(content_type=None)
        except Exception as e:
            logger.error("Failed to send Feishu message: %s", e)
            return False, -1

        code = data.get("code", -1)
        if code == 0:
            return True, 0
        # 99991663/99991664/99991668: invalid/expired tenant token → refresh once
        if attempt == 0 and code in (99991663, 99991664, 99991668):
            _forget_token()
            token = await get_tenant_token(session, force=True) or ""
            if not token:
                return False, code
            continue
        logger.error("Feishu send failed: code=%s msg=%s", code, data.get("msg"))
        return False, code
    return False, -1


async def send_feishu_message(markdown: str, uuid: str | None = None, chat_id: str | None = None) -> bool:
    """Send Markdown-subset text to the configured Feishu chat as rich-text post(s).

    chat_id overrides the configured target (used to answer bot commands in the
    chat they were sent from).
    """
    if chat_id is None and not is_configured():
        logger.debug("Feishu push not configured, skipping")
        return False

    target = chat_id or settings.FEISHU_CHAT_ID or ""
    if target.startswith("user:"):
        receive_id_type, receive_id = "open_id", target.split(":", 1)[1]
    else:
        receive_id_type, receive_id = "chat_id", target

    paragraphs = markdown_to_post_elements(markdown)
    chunks = _chunk_paragraphs(paragraphs)
    async with aiohttp.ClientSession(timeout=HTTP_TIMEOUT) as session:
        token = await get_tenant_token(session)
        if not token:
            return False
        all_ok = True
        for idx, chunk in enumerate(chunks):
            # Same uuid makes a retried request idempotent; parts of one message get distinct uuids.
            msg_uuid = f"{uuid}-{idx}"[:50] if uuid else f"fm-{int(time.time() * 1000)}-{idx}"[:50]
            ok, _ = await _send_post(session, token, receive_id, receive_id_type, _post_payload(chunk), msg_uuid)
            if not ok:
                all_ok = False
                break
    return all_ok


# ─── High-level senders (mirror telegram_bot) ────────────────────────

async def send_alert(
    text: str,
    level: AlertLevel = AlertLevel.WARNING,
    source: str = "",
    uuid: str | None = None,
) -> bool:
    emoji = LEVEL_EMOJI.get(level, "ℹ️")
    level_label = level.value.upper()
    ts = datetime.now(timezone.utc).strftime("%H:%M UTC")

    message = f"{emoji} **[{level_label}]** {ts}\n\n{text}"
    if source:
        message += f"\n\n📡 Source: {source}"
    ok = await send_feishu_message(message, uuid=uuid)
    if ok:
        logger.info("Feishu alert sent: %s...", text[:80])
    return ok


async def send_market_summary(quotes: list[dict]) -> bool:
    title = "📈 **市场行情快照**" if settings.BRIEF_LANGUAGE == "zh" else "📈 **Market Snapshot**"
    lines = [title, ""]
    for q in quotes:
        arrow = "🟢" if q.get("change", 0) >= 0 else "🔴"
        pct = q.get("change_pct", 0)
        lines.append(f"{arrow} **{q['name']}**: {q['price']:,.2f} ({pct:+.2f}%)")
    return await send_feishu_message("\n".join(lines))


def _fg_bar(value: int) -> str:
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
    try:
        from sources.events import fetch_fear_greed
        fg = await fetch_fear_greed()
        if not fg:
            return ""
        val = fg.get("value", 0)
        label = fg.get("label", "")
        bar = _fg_bar(val)
        trend = ""
        history = fg.get("history", [])
        if len(history) >= 2:
            diff = val - history[1].get("value", val)
            trend = f" ↑{diff}" if diff > 0 else f" ↓{abs(diff)}" if diff < 0 else " →"
        label_text = "恐慌贪婪指数" if settings.BRIEF_LANGUAGE == "zh" else "Fear & Greed Index"
        return f"\n🎯 **{label_text}**\n{bar} (**{label}**){trend}\n"
    except Exception as e:
        logger.debug("Failed to fetch Fear & Greed for brief push: %s", e)
        return ""


async def send_daily_brief(brief_text: str) -> bool:
    """Same layout as telegram_bot.send_daily_brief; brief_text may be Markdown."""
    date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    now_str = datetime.now(timezone.utc).strftime("%H:%M UTC")
    is_zh = settings.BRIEF_LANGUAGE == "zh"
    divider = "━" * 20

    if is_zh:
        header = f"📊 **金融监控 · 每日智能简报**\n📅 {date_str}  ·  🕐 {now_str}\n{divider}"
        footer = f"\n{divider}\n🤖 *由 AI 自动生成 · Finance Monitor*"
    else:
        header = f"📊 **Finance Monitor · Daily Brief**\n📅 {date_str}  ·  🕐 {now_str}\n{divider}"
        footer = f"\n{divider}\n🤖 *Auto-generated by AI · Finance Monitor*"

    fg_section = await _get_fg_line()
    body = _brief_body_to_markdown(brief_text)
    message = f"{header}\n{fg_section}\n{body}{footer}"
    return await send_feishu_message(message)


def _brief_body_to_markdown(text: str) -> str:
    """Normalise the stored brief (HTML or Markdown) into the Markdown subset."""
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
    for tag in ("b", "strong"):
        text = re.sub(rf"</?{tag}>", "**", text, flags=re.I)
    for tag in ("i", "em"):
        text = re.sub(rf"</?{tag}>", "*", text, flags=re.I)
    text = re.sub(r"</?(p|div|ul|ol)>", "\n", text, flags=re.I)
    text = re.sub(r"<li>", "- ", text, flags=re.I)
    text = re.sub(r"</li>", "\n", text, flags=re.I)
    text = re.sub(r"<code>|</code>", "`", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


async def check_bot_in_chat() -> dict:
    """Best-effort check that the bot can see the configured chat."""
    if not is_configured():
        return {"ok": False, "reason": "not_configured"}
    target = settings.FEISHU_CHAT_ID
    if target.startswith("user:"):
        return {"ok": True, "reason": "direct_message"}
    async with aiohttp.ClientSession(timeout=HTTP_TIMEOUT) as session:
        token = await get_tenant_token(session)
        if not token:
            return {"ok": False, "reason": "token_failed"}
        try:
            async with session.get(
                f"{API_BASE}/open-apis/im/v1/chats/{target}",
                headers={"Authorization": f"Bearer {token}"},
            ) as resp:
                data = await resp.json(content_type=None)
        except Exception as e:
            return {"ok": False, "reason": f"error: {e}"}
    return {"ok": data.get("code") == 0, "code": data.get("code"), "msg": data.get("msg")}

