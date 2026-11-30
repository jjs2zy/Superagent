"""
Free event data APIs — same sources as WorldMonitor.
All free, no API key needed.
"""
import asyncio
import logging
from datetime import datetime, timezone

import aiohttp

logger = logging.getLogger(__name__)


async def _fetch_json(url: str, timeout: int = 12) -> dict | list | None:
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=timeout)) as resp:
                if resp.status != 200:
                    return None
                return await resp.json(content_type=None)
    except Exception as e:
        logger.debug(f"Event API fetch failed ({url[:60]}): {e}")
        return None


# ─── GDELT: Global events and news trends ────────────────
async def fetch_gdelt_trending() -> list[dict]:
    """GDELT GKG — trending themes and locations in global news. Free, no key."""
    url = "https://api.gdeltproject.org/api/v2/doc/doc?query=&mode=ArtList&maxrecords=30&format=json&sort=DateDesc"
    data = await _fetch_json(url)
    if not data:
        return []

    articles = data.get("articles", [])
    results = []
    for a in articles[:30]:
        results.append({
            "title": a.get("title", ""),
            "url": a.get("url", ""),
            "source": a.get("domain", "GDELT"),
            "date": a.get("seendate", ""),
            "language": a.get("language", ""),
            "tone": a.get("tone", 0),
            "type": "gdelt_article",
        })
    logger.info(f"GDELT: fetched {len(results)} trending articles")
    return results


async def fetch_gdelt_geo_events(theme: str = "PROTEST") -> list[dict]:
    """GDELT GEO events — protests, conflicts, etc. Free, no key."""
    url = (
        f"https://api.gdeltproject.org/api/v2/geo/geo?query={theme}"
        "&mode=PointData&format=GeoJSON&maxpoints=50&last24h=yes"
    )
    data = await _fetch_json(url)
    if not data:
        return []

    features = data.get("features", [])
    results = []
    for f in features[:50]:
        props = f.get("properties", {})
        coords = f.get("geometry", {}).get("coordinates", [0, 0])
        results.append({
            "name": props.get("name", ""),
            "url": props.get("url", ""),
            "source": props.get("domain", ""),
            "lat": coords[1] if len(coords) > 1 else 0,
            "lon": coords[0] if len(coords) > 0 else 0,
            "count": props.get("count", 1),
            "tone": props.get("tone", 0),
            "type": f"gdelt_{theme.lower()}",
        })
    logger.info(f"GDELT GEO: fetched {len(results)} {theme} events")
    return results


# ─── USGS Earthquakes ────────────────────────────────────
async def fetch_earthquakes(min_magnitude: float = 4.5) -> list[dict]:
    """USGS earthquake feed — M4.5+ in last 24h. Free, no key."""
    url = f"https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/{min_magnitude}_day.geojson"
    data = await _fetch_json(url)
    if not data:
        return []

    features = data.get("features", [])
    results = []
    for f in features:
        props = f.get("properties", {})
        coords = f.get("geometry", {}).get("coordinates", [0, 0, 0])
        results.append({
            "title": props.get("title", ""),
            "magnitude": props.get("mag", 0),
            "place": props.get("place", ""),
            "time": datetime.fromtimestamp(props.get("time", 0) / 1000, tz=timezone.utc).isoformat(),
            "url": props.get("url", ""),
            "lat": coords[1] if len(coords) > 1 else 0,
            "lon": coords[0] if len(coords) > 0 else 0,
            "depth": coords[2] if len(coords) > 2 else 0,
            "tsunami": props.get("tsunami", 0),
            "alert": props.get("alert", ""),
            "type": "earthquake",
        })
    logger.info(f"USGS: fetched {len(results)} earthquakes (M{min_magnitude}+)")
    return results


# ─── GDACS: Global disaster alerts ──────────────────────
async def fetch_gdacs_alerts() -> list[dict]:
    """GDACS disaster alerts. Free, no key."""
    url = "https://www.gdacs.org/xml/rss.xml"
    try:
        import feedparser
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                if resp.status != 200:
                    return []
                text = await resp.text()

        feed = feedparser.parse(text)
        results = []
        for entry in feed.entries[:20]:
            results.append({
                "title": getattr(entry, "title", ""),
                "summary": getattr(entry, "summary", "")[:300],
                "link": getattr(entry, "link", ""),
                "published": getattr(entry, "published", ""),
                "type": "disaster_alert",
            })
        logger.info(f"GDACS: fetched {len(results)} disaster alerts")
        return results
    except Exception as e:
        logger.debug(f"GDACS fetch failed: {e}")
        return []


# ─── NASA EONET: Natural events ─────────────────────────
async def fetch_nasa_events() -> list[dict]:
    """NASA EONET natural events. Free, no key."""
    url = "https://eonet.gsfc.nasa.gov/api/v3/events?status=open&limit=20"
    data = await _fetch_json(url)
    if not data:
        return []

    events = data.get("events", [])
    results = []
    for e in events[:20]:
        geo = e.get("geometry", [{}])
        coords = geo[0].get("coordinates", [0, 0]) if geo else [0, 0]
        results.append({
            "title": e.get("title", ""),
            "category": e.get("categories", [{}])[0].get("title", "") if e.get("categories") else "",
            "source_url": e.get("sources", [{}])[0].get("url", "") if e.get("sources") else "",
            "date": geo[0].get("date", "") if geo else "",
            "lat": coords[1] if len(coords) > 1 else 0,
            "lon": coords[0] if len(coords) > 0 else 0,
            "type": "natural_event",
        })
    logger.info(f"NASA EONET: fetched {len(results)} natural events")
    return results


# ─── Fear & Greed Index ─────────────────────────────────
async def fetch_fear_greed() -> dict | None:
    """Alternative.me Fear & Greed Index. Free, no key."""
    url = "https://api.alternative.me/fng/?limit=7&format=json"
    data = await _fetch_json(url)
    if not data:
        return None

    entries = data.get("data", [])
    if not entries:
        return None

    current = entries[0]
    history = [
        {"value": int(e["value"]), "label": e["value_classification"], "date": e["timestamp"]}
        for e in entries
    ]

    result = {
        "value": int(current["value"]),
        "label": current["value_classification"],
        "history": history,
        "type": "fear_greed",
    }
    logger.info(f"Fear & Greed: {result['value']} ({result['label']})")
    return result


# ─── Cloudflare Radar: Internet outages ─────────────────
async def fetch_internet_outages() -> list[dict]:
    """Cloudflare Radar outages (public RSS summary). Free, no key."""
    url = "https://radar.cloudflare.com/api/v1/annotations/outages?dateRange=1d&format=json"
    data = await _fetch_json(url)
    if not data:
        return []

    outages = data.get("annotations", [])
    results = []
    for o in outages[:20]:
        results.append({
            "location": o.get("locations", ""),
            "description": o.get("description", ""),
            "start": o.get("startDate", ""),
            "end": o.get("endDate", ""),
            "scope": o.get("scope", ""),
            "type": "internet_outage",
        })
    logger.info(f"Cloudflare Radar: fetched {len(results)} outage events")
    return results


# ─── Aggregate all events ───────────────────────────────
async def fetch_all_events() -> dict:
    """Fetch all event data in parallel."""
    tasks = {
        "gdelt": fetch_gdelt_trending(),
        "earthquakes": fetch_earthquakes(),
        "gdacs": fetch_gdacs_alerts(),
        "nasa": fetch_nasa_events(),
        "fear_greed": fetch_fear_greed(),
        "outages": fetch_internet_outages(),
    }

    keys = list(tasks.keys())
    results = await asyncio.gather(*tasks.values(), return_exceptions=True)

    all_events = {}
    for key, result in zip(keys, results):
        if isinstance(result, Exception):
            logger.warning(f"Event source '{key}' failed: {result}")
            all_events[key] = [] if key != "fear_greed" else None
        else:
            all_events[key] = result

    return all_events
