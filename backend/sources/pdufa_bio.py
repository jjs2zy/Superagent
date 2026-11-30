"""
PDUFA.bio scraper — FDA drug approval calendar with ODIN AI scores.
Extracts upcoming PDUFA dates from pdufa.bio structured data (JSON-LD)
and HTML tables.  No API key needed.
"""
import logging
import re
import json
from datetime import datetime, timezone

import aiohttp

logger = logging.getLogger(__name__)

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml",
}

CALENDAR_URL = "https://www.pdufa.bio/pdufa-calendar-2026"
TABLE_URL = "https://www.pdufa.bio/calendar"


def _parse_description(desc: str) -> dict:
    """Extract ticker, drug, indication, therapeutic area from LD+JSON description."""
    info: dict = {"ticker": "", "drug": "", "indication": "", "therapeutic_area": ""}

    m = re.match(r"FDA PDUFA target action date for (.+?) \((.+?)\) by (\w+)\.", desc)
    if m:
        info["drug"] = m.group(1).strip()
        info["indication"] = m.group(2).strip()
        info["ticker"] = m.group(3).strip()

    ta = re.search(r"Therapeutic area:\s*(.+?)\.?\s*$", desc)
    if ta:
        info["therapeutic_area"] = ta.group(1).strip()

    return info


def _parse_jsonld_events(html: str) -> list[dict]:
    """Extract PDUFA events from Schema.org JSON-LD embedded in the page."""
    events: list[dict] = []
    scripts = re.findall(
        r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>',
        html, re.DOTALL,
    )

    for raw in scripts:
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            continue

        if data.get("@type") == "ItemList":
            for item in data.get("itemListElement", []):
                ev = item.get("item", {})
                name = ev.get("name", "")
                date = ev.get("startDate", "")
                desc = ev.get("description", "")
                info = _parse_description(desc)
                if not info["ticker"]:
                    m = re.match(r"(\w+)\s", name)
                    if m:
                        info["ticker"] = m.group(1)

                events.append({
                    "ticker": info["ticker"],
                    "drug": info["drug"],
                    "indication": info["indication"],
                    "therapeutic_area": info["therapeutic_area"],
                    "date": date,
                    "odin_score": None,
                    "tier": "",
                    "type": "pdufa_event",
                })

        elif data.get("@type") == "Event":
            name = data.get("name", "")
            date = data.get("startDate", "")
            desc = data.get("description", "")
            about = data.get("about", {})
            info = _parse_description(desc)
            if not info["drug"] and about.get("name"):
                info["drug"] = about["name"]
            if not info["therapeutic_area"] and about.get("administrationRoute"):
                info["therapeutic_area"] = about["administrationRoute"]
            if not info["ticker"]:
                m = re.match(r"(\w+)\s", name)
                if m:
                    info["ticker"] = m.group(1)
            if info["ticker"] and date:
                exists = any(
                    e["ticker"] == info["ticker"] and e["date"] == date
                    for e in events
                )
                if not exists:
                    events.append({
                        "ticker": info["ticker"],
                        "drug": info["drug"],
                        "indication": info["indication"],
                        "therapeutic_area": info["therapeutic_area"],
                        "date": date,
                        "odin_score": None,
                        "tier": "",
                        "type": "pdufa_event",
                    })

    return events


def _parse_table_scores(html: str) -> dict[str, dict]:
    """Extract ODIN scores from the visible HTML table on /calendar."""
    scores: dict[str, dict] = {}
    rows = re.findall(
        r'<td[^>]*>(\w+)</td>'
        r'<td[^>]*>([^<]+)</td>'
        r'<td[^>]*>([A-Z][a-z]+ \d+, \d{4})</td>'
        r'<td[^>]*>(\d+\.?\d*)%</td>'
        r'<td[^>]*>(TIER_\d)</td>',
        html,
    )
    for ticker, drug, date, score, tier in rows:
        scores[ticker.strip()] = {
            "odin_score": float(score),
            "tier": tier,
            "drug_alt": drug.strip(),
        }
    return scores


def _parse_calendar_button_scores(html: str) -> dict[str, float]:
    """Extract ODIN scores from interactive calendar buttons on /pdufa-calendar-2026.
    Pattern: <span>TICKER</span><span>XX.X<!-- -->%</span>
    """
    scores: dict[str, float] = {}
    pairs = re.findall(
        r'<span[^>]*>(\w{2,5})</span>'
        r'<span[^>]*>(\d+\.?\d*)<!-- -->%</span>',
        html,
    )
    for ticker, score in pairs:
        scores[ticker.strip()] = float(score)
    return scores


async def _fetch_html(url: str) -> str:
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(
                url, headers=_HEADERS, timeout=aiohttp.ClientTimeout(total=20)
            ) as resp:
                if resp.status != 200:
                    logger.warning(f"PDUFA.bio returned {resp.status} for {url}")
                    return ""
                return await resp.text()
    except Exception as e:
        logger.warning(f"PDUFA.bio fetch failed ({url}): {e}")
        return ""


def _score_to_tier(score: float) -> str:
    if score >= 85:
        return "TIER_1"
    elif score >= 60:
        return "TIER_2"
    elif score >= 40:
        return "TIER_3"
    return "TIER_4"


async def fetch_pdufa_calendar() -> list[dict]:
    """Fetch upcoming PDUFA dates with ODIN scores from pdufa.bio."""
    html_cal = await _fetch_html(CALENDAR_URL)
    html_table = await _fetch_html(TABLE_URL)

    events = _parse_jsonld_events(html_cal) if html_cal else []

    table_scores = _parse_table_scores(html_table) if html_table else {}
    button_scores = _parse_calendar_button_scores(html_cal) if html_cal else {}

    if html_table and not events:
        events = _parse_jsonld_events(html_table)

    for ev in events:
        ticker = ev["ticker"]
        if ticker in table_scores:
            if not ev["drug"]:
                ev["drug"] = table_scores[ticker]["drug_alt"]
            ev["odin_score"] = table_scores[ticker]["odin_score"]
            ev["tier"] = table_scores[ticker]["tier"]

        if ticker in button_scores:
            ev["odin_score"] = button_scores[ticker]
            ev["tier"] = _score_to_tier(button_scores[ticker])

    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    events = [e for e in events if e["date"] >= today]
    events.sort(key=lambda e: e["date"])

    logger.info(f"PDUFA.bio: fetched {len(events)} upcoming PDUFA events")
    return events
