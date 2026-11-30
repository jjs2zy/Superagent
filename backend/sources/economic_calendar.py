"""
Economic Calendar — upcoming market-moving events.
Uses Finnhub (free tier, 60 calls/min) if API key is available,
otherwise falls back to Trading Economics RSS + manual Fed schedule.
"""
import logging
from datetime import datetime, timezone, timedelta

import aiohttp

from config import settings

logger = logging.getLogger(__name__)


async def _fetch_json(url: str, headers: dict | None = None, timeout: int = 12) -> dict | list | None:
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=headers, timeout=aiohttp.ClientTimeout(total=timeout)) as resp:
                if resp.status != 200:
                    return None
                return await resp.json(content_type=None)
    except Exception as e:
        logger.debug(f"Economic calendar fetch failed ({url[:60]}): {e}")
        return None


async def fetch_finnhub_calendar() -> list[dict]:
    """Finnhub economic calendar — free tier, requires API key."""
    if not settings.FINNHUB_API_KEY:
        return []

    today = datetime.now(timezone.utc)
    from_date = today.strftime("%Y-%m-%d")
    to_date = (today + timedelta(days=7)).strftime("%Y-%m-%d")

    url = f"https://finnhub.io/api/v1/calendar/economic?from={from_date}&to={to_date}&token={settings.FINNHUB_API_KEY}"
    data = await _fetch_json(url)
    if not data:
        return []

    events = data.get("economicCalendar", [])
    results = []
    for e in events:
        impact = e.get("impact", "low")
        results.append({
            "event": e.get("event", ""),
            "country": e.get("country", ""),
            "date": e.get("time", e.get("date", "")),
            "impact": impact,
            "actual": e.get("actual"),
            "estimate": e.get("estimate"),
            "previous": e.get("prev"),
            "unit": e.get("unit", ""),
            "type": "economic_event",
        })

    logger.info(f"Finnhub calendar: fetched {len(results)} economic events")
    return results


async def fetch_finnhub_earnings() -> list[dict]:
    """Finnhub earnings calendar — upcoming earnings reports."""
    if not settings.FINNHUB_API_KEY:
        return []

    today = datetime.now(timezone.utc)
    from_date = today.strftime("%Y-%m-%d")
    to_date = (today + timedelta(days=7)).strftime("%Y-%m-%d")

    url = f"https://finnhub.io/api/v1/calendar/earnings?from={from_date}&to={to_date}&token={settings.FINNHUB_API_KEY}"
    data = await _fetch_json(url)
    if not data:
        return []

    earnings = data.get("earningsCalendar", [])
    results = []
    for e in earnings:
        results.append({
            "symbol": e.get("symbol", ""),
            "date": e.get("date", ""),
            "hour": e.get("hour", ""),
            "eps_estimate": e.get("epsEstimate"),
            "eps_actual": e.get("epsActual"),
            "revenue_estimate": e.get("revenueEstimate"),
            "revenue_actual": e.get("revenueActual"),
            "type": "earnings_event",
        })

    logger.info(f"Finnhub earnings: fetched {len(results)} upcoming earnings")
    return results


async def fetch_finnhub_ipo() -> list[dict]:
    """Finnhub IPO calendar — upcoming IPOs."""
    if not settings.FINNHUB_API_KEY:
        return []

    today = datetime.now(timezone.utc)
    from_date = today.strftime("%Y-%m-%d")
    to_date = (today + timedelta(days=30)).strftime("%Y-%m-%d")

    url = f"https://finnhub.io/api/v1/calendar/ipo?from={from_date}&to={to_date}&token={settings.FINNHUB_API_KEY}"
    data = await _fetch_json(url)
    if not data:
        return []

    ipos = data.get("ipoCalendar", [])
    results = []
    for e in ipos:
        results.append({
            "name": e.get("name", ""),
            "symbol": e.get("symbol", ""),
            "date": e.get("date", ""),
            "exchange": e.get("exchange", ""),
            "price_range": f"{e.get('priceRangeLow', '')}-{e.get('priceRangeHigh', '')}",
            "shares": e.get("numberOfShares"),
            "type": "ipo_event",
        })

    logger.info(f"Finnhub IPO: fetched {len(results)} upcoming IPOs")
    return results


async def fetch_finnhub_news(category: str = "general") -> list[dict]:
    """Finnhub market news — real-time market news feed. Free tier."""
    if not settings.FINNHUB_API_KEY:
        return []

    url = f"https://finnhub.io/api/v1/news?category={category}&token={settings.FINNHUB_API_KEY}"
    data = await _fetch_json(url)
    if not data or not isinstance(data, list):
        return []

    results = []
    for n in data[:30]:
        results.append({
            "title": n.get("headline", ""),
            "summary": n.get("summary", "")[:300],
            "source": n.get("source", "Finnhub"),
            "url": n.get("url", ""),
            "image": n.get("image", ""),
            "datetime": datetime.fromtimestamp(n.get("datetime", 0), tz=timezone.utc).isoformat() if n.get("datetime") else "",
            "category": n.get("category", category),
            "related": n.get("related", ""),
            "type": "finnhub_news",
        })

    logger.info(f"Finnhub news: fetched {len(results)} articles ({category})")
    return results


async def fetch_fda_calendar() -> list[dict]:
    """Finnhub FDA Advisory Committee meeting calendar. Free tier."""
    if not settings.FINNHUB_API_KEY:
        return await _fetch_fda_rss_fallback()

    url = f"https://finnhub.io/api/v1/fda-advisory-committee-calendar?token={settings.FINNHUB_API_KEY}"
    data = await _fetch_json(url)
    if not data or not isinstance(data, list):
        return await _fetch_fda_rss_fallback()

    results = []
    for e in data[:30]:
        results.append({
            "event": e.get("eventDescription", ""),
            "date": e.get("fromDate", ""),
            "to_date": e.get("toDate", ""),
            "url": e.get("url", ""),
            "type": "fda_event",
        })

    logger.info(f"Finnhub FDA: fetched {len(results)} advisory committee events")
    if not results:
        return await _fetch_fda_rss_fallback()
    return results


async def _fetch_fda_rss_fallback() -> list[dict]:
    """Fallback: parse FDA press releases RSS for drug approvals. No key needed."""
    import feedparser

    fda_urls = [
        "https://www.fda.gov/about-fda/contact-fda/stay-informed/rss-feeds/press-releases/rss.xml",
    ]
    results = []
    for url in fda_urls:
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, timeout=aiohttp.ClientTimeout(total=12)) as resp:
                    if resp.status != 200:
                        continue
                    text = await resp.text()
            feed = feedparser.parse(text)
            for entry in feed.entries[:20]:
                title = getattr(entry, "title", "")
                is_fda_relevant = any(kw in title.lower() for kw in [
                    "approv", "pdufa", "fda", "drug", "biologic", "nda", "bla",
                    "advisory committee", "clinical trial", "breakthrough",
                    "fast track", "priority review", "orphan drug",
                ])
                if not is_fda_relevant:
                    continue
                results.append({
                    "event": title,
                    "date": getattr(entry, "published", ""),
                    "to_date": "",
                    "url": getattr(entry, "link", ""),
                    "type": "fda_event",
                })
        except Exception as e:
            logger.debug(f"FDA RSS fallback failed: {e}")

    logger.info(f"FDA RSS fallback: fetched {len(results)} events")
    return results


async def fetch_all_calendar_data() -> dict:
    """Fetch all calendar/scheduling data."""
    import asyncio
    from sources.pdufa_bio import fetch_pdufa_calendar

    tasks: dict = {
        "economic_calendar": fetch_finnhub_calendar(),
        "earnings": fetch_finnhub_earnings(),
        "ipo": fetch_finnhub_ipo(),
        "fda": fetch_fda_calendar(),
        "pdufa": fetch_pdufa_calendar(),
        "market_news": fetch_finnhub_news("general"),
    }

    keys = list(tasks.keys())
    results = await asyncio.gather(*tasks.values(), return_exceptions=True)

    all_data: dict = {}
    for key, result in zip(keys, results):
        if isinstance(result, Exception):
            logger.warning(f"Calendar source '{key}' failed: {result}")
            all_data[key] = []
        else:
            all_data[key] = result

    return all_data
