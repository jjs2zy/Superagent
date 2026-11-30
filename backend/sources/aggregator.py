"""
Unified market data aggregator.
Fetches from all configured sources in parallel, deduplicates, and merges results.
Priority: source-specific data > yfinance fallback.
"""
import asyncio
import logging
from datetime import datetime, timezone

from models import MarketQuote
from config import settings

logger = logging.getLogger(__name__)


def _merge_quotes(all_quotes: list[list[MarketQuote]]) -> list[MarketQuote]:
    """
    Merge quotes from multiple sources.
    Later sources in the list have higher priority for the same symbol.
    """
    seen: dict[str, MarketQuote] = {}

    for source_quotes in all_quotes:
        for q in source_quotes:
            key = q.symbol.upper().replace("/", "")
            existing = seen.get(key)
            if existing is None:
                seen[key] = q
            elif q.price and (not existing.price or q.change_pct != 0):
                # Prefer quotes with change data
                if q.sparkline and not existing.sparkline:
                    pass  # keep sparkline from existing
                elif existing.sparkline and not q.sparkline:
                    q.sparkline = existing.sparkline
                seen[key] = q

    return sorted(seen.values(), key=lambda x: _category_order(x.category))


def _category_order(cat: str) -> int:
    order = {
        "cn_index": 0,
        "indices": 1,
        "us_stock": 2,
        "etf": 3,
        "crypto": 4,
        "forex": 5,
        "commodities": 6,
    }
    return order.get(cat, 99)


async def fetch_all_market_data() -> list[MarketQuote]:
    """
    Fetch data from all configured sources in parallel.
    Sources without API keys are silently skipped.
    """
    from sources import coingecko, binance, finnhub, alphavantage, twelvedata, tushare_source, tiingo
    from market_service import fetch_market_data as fetch_yfinance

    tasks = {}

    # ── Always available (no key needed) ─────────────
    tasks["coingecko"] = coingecko.fetch_crypto_prices()
    tasks["binance"] = binance.fetch_crypto_prices()

    # ── yfinance fallback (no key needed) ────────────
    tasks["yfinance"] = fetch_yfinance()

    # ── Finnhub (free key) ───────────────────────────
    if settings.FINNHUB_API_KEY:
        tasks["finnhub"] = finnhub.fetch_us_stocks(settings.FINNHUB_API_KEY)

    # ── Alpha Vantage (free key, limited quota) ──────
    if settings.ALPHAVANTAGE_API_KEY:
        tasks["alphavantage"] = alphavantage.fetch_forex_rates(settings.ALPHAVANTAGE_API_KEY)

    # ── Twelve Data (free key) ───────────────────────
    if settings.TWELVEDATA_API_KEY:
        tasks["twelvedata"] = twelvedata.fetch_prices(settings.TWELVEDATA_API_KEY)

    # ── Tushare (free token) ─────────────────────────
    if settings.TUSHARE_TOKEN:
        tasks["tushare"] = tushare_source.fetch_a_share_indices(settings.TUSHARE_TOKEN)

    # ── Tiingo (free key) ────────────────────────────
    if settings.TIINGO_API_KEY:
        tasks["tiingo_stocks"] = tiingo.fetch_us_stocks(settings.TIINGO_API_KEY)
        tasks["tiingo_crypto"] = tiingo.fetch_crypto(settings.TIINGO_API_KEY)

    # ── Execute all in parallel ──────────────────────
    keys = list(tasks.keys())
    results = await asyncio.gather(*tasks.values(), return_exceptions=True)

    all_quotes: list[list[MarketQuote]] = []
    source_stats = {}

    for key, result in zip(keys, results):
        if isinstance(result, Exception):
            logger.warning(f"Source '{key}' failed: {result}")
            source_stats[key] = 0
        elif isinstance(result, list):
            all_quotes.append(result)
            source_stats[key] = len(result)
        else:
            source_stats[key] = 0

    merged = _merge_quotes(all_quotes)

    # ── Fetch sparklines separately (lower priority) ─
    asyncio.create_task(_enrich_sparklines(merged))

    active_sources = [k for k, v in source_stats.items() if v > 0]
    total = sum(source_stats.values())
    logger.info(
        f"Aggregator: {len(merged)} unique quotes from {len(active_sources)} sources "
        f"(total raw: {total}) — {source_stats}"
    )

    return merged


async def _enrich_sparklines(quotes: list[MarketQuote]):
    """Background task to fetch sparkline data from available sources."""
    try:
        from sources import coingecko, binance

        cg_sparklines = {}
        bn_sparklines = {}

        try:
            cg_sparklines = await coingecko.fetch_sparklines()
        except Exception:
            pass

        try:
            bn_sparklines = await binance.fetch_all_sparklines()
        except Exception:
            pass

        all_sparklines = {**cg_sparklines, **bn_sparklines}

        for q in quotes:
            key = q.symbol.upper()
            if key in all_sparklines and not q.sparkline:
                q.sparkline = all_sparklines[key]

    except Exception as e:
        logger.debug(f"Sparkline enrichment failed: {e}")


SOURCE_KEY_MAP: dict[str, str] = {
    "finnhub": "FINNHUB_API_KEY",
    "alphavantage": "ALPHAVANTAGE_API_KEY",
    "twelvedata": "TWELVEDATA_API_KEY",
    "tushare": "TUSHARE_TOKEN",
    "tiingo": "TIINGO_API_KEY",
}


def _key_preview(val: str) -> str:
    if not val:
        return ""
    if len(val) <= 8:
        return val[:2] + "***"
    return val[:4] + "***" + val[-4:]


def get_source_status() -> dict:
    """Return which sources are configured, with key previews."""
    result = {
        "coingecko": {"configured": True, "needs_key": False, "key_preview": ""},
        "binance": {"configured": True, "needs_key": False, "key_preview": ""},
        "yfinance": {"configured": True, "needs_key": False, "key_preview": ""},
    }
    for src, attr in SOURCE_KEY_MAP.items():
        val = getattr(settings, attr, "")
        result[src] = {
            "configured": bool(val),
            "needs_key": True,
            "key_preview": _key_preview(val),
        }
    return result
