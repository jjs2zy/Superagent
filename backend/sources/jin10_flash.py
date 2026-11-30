"""
金十快讯 — 实时财经快讯（请求方式与 AKShare 一致）
1) WebSocket 推送: wss://wss-flash-2.jin10.com/，使用与 AKShare 相同的请求头
2) HTTP 轮询备用: flash-api 拉取快讯列表，使用 AKShare 风格的 x-app-id / x-version / referer
"""
import asyncio
import hashlib
import inspect
import json
import logging
import re
from datetime import datetime, timezone
from typing import Callable, Awaitable
from zoneinfo import ZoneInfo

import aiohttp
import websockets
from bs4 import BeautifulSoup
from websockets.exceptions import ConnectionClosed

from models import NewsItem, MessageSource, AlertLevel

logger = logging.getLogger(__name__)

JIN10_WS_URL = "wss://wss-flash-2.jin10.com/"
JIN10_HTTP_URL = "https://flash-api.jin10.com/get_flash_list"
MSG_NEWS_FLASH = 1000
HEARTBEAT_INTERVAL = 10
RECONNECT_DELAY = 10
HTTP_POLL_INTERVAL = 120
JIN10_FLASH_PAGE_URL = "https://flash.jin10.com/"

# 与 AKShare 一致的金十请求头（datacenter 风格，优先用于 WS）
JIN10_HEADERS_AKSHARE = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "x-app-id": "rU6QIu7JHe2gOUeR",
    "x-version": "1.0.0",
    "x-csrf-token": "",
    "Origin": "https://datacenter.jin10.com",
    "Referer": "https://datacenter.jin10.com/",
}

# flash-api 历史接口更偏向 flash 站点请求头，作为 HTTP 兜底
JIN10_HEADERS_FLASH_LEGACY = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0",
    "Accept": "application/json",
    "Referer": "https://flash.jin10.com/",
}


def _ws_connect_headers() -> dict[str, str]:
    return {
        "User-Agent": JIN10_HEADERS_AKSHARE["User-Agent"],
        "Origin": JIN10_HEADERS_AKSHARE["Origin"],
        "x-app-id": JIN10_HEADERS_AKSHARE["x-app-id"],
        "x-version": JIN10_HEADERS_AKSHARE["x-version"],
    }


def _ws_connect_kwargs() -> dict:
    """
    websockets 版本差异兼容:
    - 旧版本参数: extra_headers
    - 新版本参数: additional_headers
    """
    sig = inspect.signature(websockets.connect)
    header_key = "additional_headers" if "additional_headers" in sig.parameters else "extra_headers"
    return {
        "ping_interval": None,
        "ping_timeout": None,
        "close_timeout": 2,
        header_key: _ws_connect_headers(),
    }


def _format_content(content: str) -> str:
    if not content:
        return ""
    # Remove HTML tags
    text = re.sub(r"<[^>]+>", "", content)
    # Replace spaces with newline + indent for readability
    text = text.replace(" ", "\n　　").strip()
    if text and text[0] != "【":
        text = "　　" + text
    return text


def _is_ad(content: str) -> bool:
    return bool(re.match(r"^\s*</a>\s*$", content or ""))


def _parse_published(ts: str | int | None) -> str:
    if ts is None:
        return datetime.now(timezone.utc).isoformat()
    if isinstance(ts, (int, float)):
        return datetime.fromtimestamp(ts / 1000.0 if ts > 1e12 else ts, tz=timezone.utc).isoformat()
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00")).isoformat()
    except Exception:
        return datetime.now(timezone.utc).isoformat()


def _parse_cn_time_to_iso(time_str: str) -> str:
    """将金十页面的 HH:MM:SS 转为 ISO 时间（Asia/Shanghai 时区）."""
    try:
        hh, mm, ss = [int(x) for x in time_str.split(":")]
        now_cn = datetime.now(ZoneInfo("Asia/Shanghai"))
        dt_cn = now_cn.replace(hour=hh, minute=mm, second=ss, microsecond=0)
        return dt_cn.isoformat()
    except Exception:
        return datetime.now(timezone.utc).isoformat()


async def run_jin10_flash(
    on_items: Callable[[list[NewsItem]], Awaitable[None]],
) -> None:
    seen_ids: set[str] = set()
    max_seen = 5000

    while True:
        try:
            async with websockets.connect(JIN10_WS_URL, **_ws_connect_kwargs()) as ws:
                logger.info("Jin10 flash WebSocket connected")
                heartbeat = asyncio.create_task(_heartbeat_loop(ws))
                try:
                    while True:
                        raw = await ws.recv()
                        if isinstance(raw, str):
                            continue
                        if len(raw) < 4:
                            continue
                        msg_type = int.from_bytes(raw[0:2], "little")
                        data_len = int.from_bytes(raw[2:4], "little")
                        if msg_type != MSG_NEWS_FLASH or data_len <= 0 or len(raw) < 4 + data_len:
                            continue
                        try:
                            body = raw[4 : 4 + data_len].decode("utf-8")
                            data = json.loads(body)
                        except (ValueError, json.JSONDecodeError):
                            continue

                        action = data.get("action")
                        payload_type = data.get("type")
                        if payload_type not in (0, 1):
                            continue
                        if action not in (0, 1):
                            continue

                        msg_id = str(data.get("id", ""))
                        if msg_id in seen_ids:
                            continue
                        seen_ids.add(msg_id)
                        if len(seen_ids) > max_seen:
                            seen_ids.clear()

                        time_str = data.get("time", "")
                        detail_url = f"https://flash.jin10.com/detail/{msg_id}"
                        published = _parse_published(time_str)

                        items_to_send: list[NewsItem] = []

                        if payload_type == 0:
                            content = (data.get("data") or {}).get("content", "")
                            if _is_ad(content):
                                continue
                            formatted = _format_content(content)
                            if not formatted:
                                continue
                            title = formatted.split("\n")[0].strip()[:200]
                            summary = f"{formatted}\n[金十快讯 - {time_str}]"
                            items_to_send.append(
                                NewsItem(
                                    id=f"jin10-{msg_id}",
                                    title=title or "金十快讯",
                                    summary=summary,
                                    url=detail_url,
                                    source="金十快讯",
                                    category="金十快讯",
                                    published=published,
                                    origin=MessageSource.JIN10,
                                    alert_level=AlertLevel.INFO,
                                    keywords_matched=[],
                                )
                            )
                        elif payload_type == 1:
                            d = data.get("data") or {}
                            country = d.get("country", "")
                            time_period = d.get("time_period", "")
                            name = d.get("name", "")
                            actual = d.get("actual", "")
                            unit = d.get("unit", "")
                            title = f"{country}{time_period}{name}: {actual} {unit}"
                            summary = f"{title}\n[金十快讯 - {time_str}]"
                            items_to_send.append(
                                NewsItem(
                                    id=f"jin10-eco-{msg_id}",
                                    title=title[:200],
                                    summary=summary,
                                    url=detail_url,
                                    source="金十快讯",
                                    category="金十快讯",
                                    published=published,
                                    origin=MessageSource.JIN10,
                                    alert_level=AlertLevel.INFO,
                                    keywords_matched=[],
                                )
                            )

                        if items_to_send:
                            await on_items(items_to_send)
                            logger.info("Jin10: pushed %d flash item(s)", len(items_to_send))
                finally:
                    heartbeat.cancel()
                    try:
                        await heartbeat
                    except asyncio.CancelledError:
                        pass
        except ConnectionClosed as e:
            logger.warning("Jin10 WebSocket closed: %s", e)
        except Exception as e:
            logger.exception("Jin10 flash error: %s", e)
        await asyncio.sleep(RECONNECT_DELAY)


async def _heartbeat_loop(ws: "websockets.WebSocketClientProtocol") -> None:
    """金十服务端要求客户端每 10 秒发空帧保活，否则会断开."""
    while True:
        await asyncio.sleep(HEARTBEAT_INTERVAL)
        try:
            if ws.open:
                await ws.send("")
        except Exception:
            break


async def fetch_jin10_http() -> list[NewsItem]:
    """HTTP 拉取金十快讯列表（备用），优先 AKShare 风格，失败回退 flash 头."""
    items: list[NewsItem] = []
    try:
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        params = {"channel": -1, "vip": 0, "max_time": today, "min_time": today}
        async with aiohttp.ClientSession() as session:
            data = None
            for headers in (
                {**JIN10_HEADERS_AKSHARE, "Referer": "https://flash.jin10.com/"},
                JIN10_HEADERS_FLASH_LEGACY,
            ):
                async with session.get(
                    JIN10_HTTP_URL,
                    params=params,
                    headers=headers,
                    timeout=aiohttp.ClientTimeout(total=10),
                ) as resp:
                    if resp.status != 200:
                        logger.debug("Jin10 HTTP %s", resp.status)
                        continue
                    candidate = await resp.json()
                    if (candidate.get("status") in (0, 200, None)) and (
                        candidate.get("data") or candidate.get("list")
                    ):
                        data = candidate
                        break
            if data is None:
                return items
    except Exception as e:
        logger.debug("Jin10 HTTP fetch failed: %s", e)
        return items

    for row in (data.get("data") or data.get("list") or [])[:30]:
        if not isinstance(row, dict):
            continue
        msg_id = str(row.get("id", ""))
        if not msg_id:
            continue
        payload_type = row.get("type", 0)
        time_str = row.get("time", "")
        inner = row.get("data") or {}
        if isinstance(inner, str):
            inner = {}
        detail_url = f"https://flash.jin10.com/detail/{msg_id}"
        published = _parse_published(time_str)

        if payload_type == 0 or "content" in inner:
            content = inner.get("content", "")
            if _is_ad(content):
                continue
            formatted = _format_content(content)
            if not formatted:
                continue
            title = formatted.split("\n")[0].strip()[:200]
            summary = f"{formatted}\n[金十快讯 - {time_str}]"
            items.append(
                NewsItem(
                    id=f"jin10-{msg_id}",
                    title=title or "金十快讯",
                    summary=summary,
                    url=detail_url,
                    source="金十快讯",
                    category="金十快讯",
                    published=published,
                    origin=MessageSource.JIN10,
                    alert_level=AlertLevel.INFO,
                    keywords_matched=[],
                )
            )
        elif payload_type == 1 or "name" in inner:
            country = inner.get("country", "")
            time_period = inner.get("time_period", "")
            name = inner.get("name", "")
            actual = inner.get("actual", "")
            unit = inner.get("unit", "")
            title = f"{country}{time_period}{name}: {actual} {unit}"
            summary = f"{title}\n[金十快讯 - {time_str}]"
            items.append(
                NewsItem(
                    id=f"jin10-eco-{msg_id}",
                    title=title[:200],
                    summary=summary,
                    url=detail_url,
                    source="金十快讯",
                    category="金十快讯",
                    published=published,
                    origin=MessageSource.JIN10,
                    alert_level=AlertLevel.INFO,
                    keywords_matched=[],
                )
            )
        else:
            title = inner.get("title", "") or str(row.get("title", ""))[:200]
            if title:
                items.append(
                    NewsItem(
                        id=f"jin10-{msg_id}",
                        title=title,
                        summary=inner.get("summary", "") or f"[金十快讯 - {time_str}]",
                        url=inner.get("link", "") or detail_url,
                        source="金十快讯",
                        category="金十快讯",
                        published=published,
                        origin=MessageSource.JIN10,
                        alert_level=AlertLevel.INFO,
                        keywords_matched=[],
                    )
                )
    return items


def _extract_flash_items_from_html(html: str) -> list[tuple[str, str]]:
    """
    从 flash.jin10.com 页面提取 (time, title)。
    这里使用文本结构解析，作为 WS/flash-api 失效时的兜底。
    """
    soup = BeautifulSoup(html, "html.parser")
    lines = [line.strip() for line in soup.get_text("\n").split("\n") if line.strip()]
    time_pattern = re.compile(r"^\d{2}:\d{2}:\d{2}$")
    skip_text = {
        "VIP快讯",
        "分类",
        "语音播报",
        "常规设置",
        "夜间模式",
        "繁体",
        "快讯折叠",
        "桌面通知",
        "声音提示",
        "字体大小",
        "小中大",
        "内容筛选",
        "只看重要",
        "只看文章",
        "热度筛选可多选",
        "全选",
        "恢复默认",
        "火",
        "热",
        "沸",
        "爆",
        "定制",
        "交易时钟",
        "精选分析",
    }
    items: list[tuple[str, str]] = []
    for i, line in enumerate(lines):
        if not time_pattern.match(line):
            continue
        title = ""
        for j in range(i + 1, min(i + 8, len(lines))):
            candidate = lines[j]
            if time_pattern.match(candidate):
                break
            if candidate in skip_text or len(candidate) < 6:
                continue
            if candidate.startswith("登录后查看更多快讯"):
                continue
            title = candidate
            break
        if title:
            items.append((line, title))
    return items[:40]


async def fetch_jin10_page_flash() -> list[NewsItem]:
    """从金十快讯页面抓取最新资讯，作为最终兜底数据源."""
    items: list[NewsItem] = []
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(
                JIN10_FLASH_PAGE_URL,
                headers={"User-Agent": JIN10_HEADERS_AKSHARE["User-Agent"]},
                timeout=aiohttp.ClientTimeout(total=12),
            ) as resp:
                if resp.status != 200:
                    return items
                html = await resp.text(encoding="utf-8", errors="ignore")
    except Exception as e:
        logger.debug("Jin10 page fetch failed: %s", e)
        return items

    for time_str, title in _extract_flash_items_from_html(html):
        published = _parse_cn_time_to_iso(time_str)
        raw_id = f"{published}|{title}"
        item_id = f"jin10-page-{hashlib.md5(raw_id.encode('utf-8')).hexdigest()[:16]}"
        items.append(
            NewsItem(
                id=item_id,
                title=title[:200],
                summary=f"{title}\n[金十快讯 - {time_str}]",
                url=JIN10_FLASH_PAGE_URL,
                source="金十快讯",
                category="金十快讯",
                published=published,
                origin=MessageSource.JIN10,
                alert_level=AlertLevel.INFO,
                keywords_matched=[],
            )
        )
    return items


async def run_jin10_http_poll(
    on_items: Callable[[list[NewsItem]], Awaitable[None]],
) -> None:
    """每 2 分钟 HTTP 拉取一次金十快讯，作为 WebSocket 的备用."""
    await asyncio.sleep(15)
    while True:
        try:
            items = await fetch_jin10_http()
            if not items:
                items = await fetch_jin10_page_flash()
            if items:
                await on_items(items)
                logger.info("Jin10 HTTP/Page: pushed %d flash item(s)", len(items))
        except asyncio.CancelledError:
            raise
        except Exception as e:
            logger.debug("Jin10 HTTP poll error: %s", e)
        await asyncio.sleep(HTTP_POLL_INTERVAL)
