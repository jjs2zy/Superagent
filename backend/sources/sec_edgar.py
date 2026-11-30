"""
SEC EDGAR real-time filings monitor via EFTS full-text search API.
Tracks 8-K (material events), Form 4 (insider trading), 13F (institutional holdings).
Free, no API key — rate limit 10 req/s, requires descriptive User-Agent.
"""
import asyncio
import logging

import aiohttp

logger = logging.getLogger(__name__)

_HEADERS = {
    "User-Agent": "FinanceMonitor/1.0 (finance-monitor-app; contact@finance-monitor.app)",
    "Accept": "application/json",
}

EFTS_URL = "https://efts.sec.gov/LATEST/search-index?forms={forms}&from=0&size={size}"


async def _fetch_json(url: str, timeout: int = 15) -> dict | None:
    try:
        async with aiohttp.ClientSession(headers=_HEADERS) as session:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=timeout)) as resp:
                if resp.status != 200:
                    logger.debug(f"SEC EFTS status {resp.status}")
                    return None
                return await resp.json(content_type=None)
    except Exception as e:
        logger.debug(f"SEC EFTS fetch failed: {e}")
        return None


def _parse_hits(data: dict, form_label: str, limit: int = 15) -> list[dict]:
    hits = data.get("hits", {}).get("hits", [])[:limit]
    results = []
    for h in hits:
        src = h.get("_source", {})
        names = src.get("display_names", [])
        entity = names[0] if names else "Unknown"
        file_date = src.get("file_date", "")
        period = src.get("period_of_report", "")
        desc = src.get("file_description", "") or ""

        accession = h.get("_id", "").replace(":", "-")
        link = f"https://www.sec.gov/Archives/edgar/data/{accession}" if accession else ""

        results.append({
            "title": f"{entity} — {form_label}",
            "link": link,
            "summary": desc[:500] if desc else f"Filed {file_date}" + (f" | Period: {period}" if period else ""),
            "filing_date": file_date,
            "form_type": form_label,
            "entity": entity,
            "type": "sec_filing",
        })
    return results


async def fetch_8k_filings(count: int = 15) -> list[dict]:
    """8-K: material events (earnings, M&A, leadership changes, contract awards)."""
    url = EFTS_URL.format(forms="8-K", size=count)
    data = await _fetch_json(url)
    if not data:
        return []
    results = _parse_hits(data, "8-K", count)
    logger.info(f"SEC EDGAR: fetched {len(results)} 8-K filings")
    return results


async def fetch_insider_trading(count: int = 15) -> list[dict]:
    """Form 4: insider purchases and sales by officers/directors."""
    url = EFTS_URL.format(forms="4", size=count)
    data = await _fetch_json(url)
    if not data:
        return []
    results = _parse_hits(data, "4", count)
    logger.info(f"SEC EDGAR: fetched {len(results)} Form 4 (insider) filings")
    return results


async def fetch_13f_filings(count: int = 10) -> list[dict]:
    """13F: quarterly institutional holdings disclosures (hedge funds, etc.)."""
    url = EFTS_URL.format(forms="13F-HR", size=count)
    data = await _fetch_json(url)
    if not data:
        return []
    results = _parse_hits(data, "13F", count)
    logger.info(f"SEC EDGAR: fetched {len(results)} 13F filings")
    return results


async def fetch_all_sec_data() -> dict:
    tasks = {
        "insider_trading": fetch_insider_trading(15),
        "material_events": fetch_8k_filings(15),
        "institutional": fetch_13f_filings(10),
    }
    keys = list(tasks.keys())
    results = await asyncio.gather(*tasks.values(), return_exceptions=True)

    all_data: dict = {}
    for key, result in zip(keys, results):
        if isinstance(result, Exception):
            logger.warning(f"SEC source '{key}' failed: {result}")
            all_data[key] = []
        else:
            all_data[key] = result

    total = sum(len(v) for v in all_data.values() if isinstance(v, list))
    logger.info(f"SEC EDGAR total: {total} filings")
    return all_data
