import asyncio
import hashlib
import logging
from datetime import datetime, timezone
from time import mktime

import aiohttp
import feedparser

from config import settings
from models import NewsItem, AlertLevel, MessageSource

logger = logging.getLogger(__name__)

_seen_ids: set[str] = set()


def _make_id(title: str, url: str) -> str:
    return hashlib.md5(f"{title}:{url}".encode()).hexdigest()


def _parse_date(entry) -> datetime:
    if hasattr(entry, "published_parsed") and entry.published_parsed:
        return datetime.fromtimestamp(mktime(entry.published_parsed), tz=timezone.utc)
    if hasattr(entry, "updated_parsed") and entry.updated_parsed:
        return datetime.fromtimestamp(mktime(entry.updated_parsed), tz=timezone.utc)
    return datetime.now(timezone.utc)


def _check_keywords(text: str, keywords: list[str]) -> tuple[list[str], AlertLevel]:
    text_lower = text.lower()
    matched = [kw for kw in keywords if kw.lower() in text_lower]
    if not matched:
        return [], AlertLevel.INFO

    critical_words = {
        "crash", "black swan", "circuit breaker", "bank run", "liquidity crisis",
        "default", "war", "invasion", "missile", "attack", "plunge", "collapse",
        "breaking", "just in", "urgent", "flash", "halted",
    }
    if any(kw.lower() in critical_words for kw in matched):
        return matched, AlertLevel.CRITICAL
    return matched, AlertLevel.WARNING


async def fetch_single_feed(
    session: aiohttp.ClientSession,
    feed_info: dict,
    category: str,
    keywords: list[str],
) -> list[NewsItem]:
    items = []
    try:
        async with session.get(feed_info["url"], timeout=aiohttp.ClientTimeout(total=10)) as resp:
            if resp.status != 200:
                return items
            text = await resp.text()
    except Exception as e:
        logger.debug(f"Feed fetch failed: {feed_info['name']} - {e}")
        return items

    feed = feedparser.parse(text)
    for entry in feed.entries[:20]:
        title = getattr(entry, "title", "")
        link = getattr(entry, "link", "")
        summary = getattr(entry, "summary", "")
        if hasattr(entry, "description"):
            summary = summary or entry.description

        if len(summary) > 500:
            summary = summary[:500] + "..."

        item_id = _make_id(title, link)
        if item_id in _seen_ids:
            continue
        _seen_ids.add(item_id)

        matched, level = _check_keywords(f"{title} {summary}", keywords)

        items.append(NewsItem(
            id=item_id,
            title=title,
            summary=summary,
            url=link,
            source=feed_info["name"],
            category=category,
            published=_parse_date(entry),
            origin=MessageSource.RSS,
            alert_level=level,
            keywords_matched=matched,
        ))

    return items


PRIORITY_CATEGORIES = {
    "Breaking & Wire Services",
    "金十快讯",
    "Global Markets & Finance",
    "Finnhub Real-time",
    "SEC & Insider Trading",
    "Earnings & Analysts",
    "Crypto & Digital Assets",
    "Commodities & Energy",
    "Macro & Economics",
}


async def fetch_all_feeds(keywords: list[str] | None = None, priority_only: bool = False) -> list[NewsItem]:
    if keywords is None:
        keywords = settings.DEFAULT_KEYWORDS

    all_items: list[NewsItem] = []
    connector = aiohttp.TCPConnector(limit=50)

    async with aiohttp.ClientSession(connector=connector) as session:
        tasks = []
        for category, feeds in settings.RSS_FEEDS.items():
            if priority_only and category not in PRIORITY_CATEGORIES:
                continue
            for feed_info in feeds:
                tasks.append(fetch_single_feed(session, feed_info, category, keywords))

        results = await asyncio.gather(*tasks, return_exceptions=True)
        for result in results:
            if isinstance(result, list):
                all_items.extend(result)

    all_items.sort(key=lambda x: x.published, reverse=True)
    label = "priority" if priority_only else "all"
    logger.info(f"Fetched {len(all_items)} new items from {label} RSS feeds")
    return all_items


async def fetch_priority_feeds(keywords: list[str] | None = None) -> list[NewsItem]:
    """Fast-refresh: only poll breaking/top news sources."""
    return await fetch_all_feeds(keywords=keywords, priority_only=True)


def clear_seen_cache():
    global _seen_ids
    if len(_seen_ids) > 50000:
        _seen_ids = set()
