"""
选股宝异动快讯 — HTTP 轮询，带利多/利空与板块
API: https://baoer-api.xuangubao.com.cn/api/v6/message/newsflash
"""
import asyncio
import logging
from datetime import datetime, timezone
from typing import Callable, Awaitable

import aiohttp

from models import NewsItem, MessageSource, AlertLevel

logger = logging.getLogger(__name__)

NEWS_FLASH_URL = "https://baoer-api.xuangubao.com.cn/api/v6/message/newsflash"
SUBJ_IDS = [9, 10, 723, 35, 469]
POLL_INTERVAL = 10


async def run_xuangubao_flash(
    on_items: Callable[[list[NewsItem]], Awaitable[None]],
) -> None:
    latest_id: int = -1
    next_cursor: str = ""

    while True:
        try:
            params = {
                "limit": 40,
                "subj_ids": ",".join(str(s) for s in SUBJ_IDS),
                "platform": "pcweb",
            }
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    NEWS_FLASH_URL,
                    params=params,
                    timeout=aiohttp.ClientTimeout(total=12),
                ) as resp:
                    if resp.status != 200:
                        logger.warning("XuanGuBao flash returned %s", resp.status)
                        await asyncio.sleep(POLL_INTERVAL)
                        continue
                    data = await resp.json()

            if data.get("code") != 20000:
                await asyncio.sleep(POLL_INTERVAL)
                continue

            inner = data.get("data") or {}
            messages = inner.get("messages") or []
            next_cursor = inner.get("next_cursor") or next_cursor

            if not messages:
                await asyncio.sleep(POLL_INTERVAL)
                continue

            new_messages = []
            for msg in messages:
                msg_id = msg.get("id")
                if msg_id is None:
                    continue
                if msg_id == latest_id:
                    break
                new_messages.append(msg)

            if new_messages:
                latest_id = new_messages[0].get("id", latest_id)
                items: list[NewsItem] = []
                for msg in reversed(new_messages):
                    item = _message_to_news_item(msg)
                    if item:
                        items.append(item)
                if items:
                    await on_items(items)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            logger.exception("XuanGuBao flash error: %s", e)
        await asyncio.sleep(POLL_INTERVAL)


def _message_to_news_item(msg: dict) -> NewsItem | None:
    msg_id = msg.get("id")
    title = msg.get("title", "").strip()
    summary = msg.get("summary", "").strip()
    impact = msg.get("impact", 0)
    created_at = msg.get("created_at", 0)
    bkj_infos = msg.get("bkj_infos") or []

    if not title and not summary:
        return None

    impact_label = ""
    if impact == 1:
        impact_label = "【利多】"
        alert_level = AlertLevel.INFO
    elif impact == -1:
        impact_label = "【利空】"
        alert_level = AlertLevel.WARNING
    else:
        alert_level = AlertLevel.INFO

    bkj_str = ""
    if bkj_infos:
        names = [b.get("name", "") for b in bkj_infos if b.get("name")]
        if names:
            bkj_str = f"相关板块：{', '.join(names)}\n"

    full_title = f"{impact_label} {title}".strip() or "选股宝快讯"
    full_summary = f"{summary}\n{bkj_str}".strip()
    if created_at:
        ts = datetime.fromtimestamp(created_at, tz=timezone.utc).isoformat()
        full_summary += f"\n[选股宝 - {ts}]"

    return NewsItem(
        id=f"xuangubao-{msg_id}",
        title=full_title[:300],
        summary=full_summary,
        url="",
        source="选股宝",
        category="选股宝",
        published=datetime.fromtimestamp(created_at, tz=timezone.utc).isoformat() if created_at else datetime.now(timezone.utc).isoformat(),
        origin=MessageSource.XUANGUBAO,
        alert_level=alert_level,
        keywords_matched=[b.get("name", "") for b in bkj_infos if b.get("name")],
    )
