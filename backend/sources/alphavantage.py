"""
Alpha Vantage API — Free tier: 25 requests/day.
Covers: Global stocks, forex, crypto, economic indicators.
Requires: Free API key from https://www.alphavantage.co/support/#api-key
Note: Very limited free tier — used primarily for forex and economic data.
"""
import logging
from datetime import datetime, timezone

import aiohttp

from models import MarketQuote

logger = logging.getLogger(__name__)

BASE_URL = "https://www.alphavantage.co/query"

FOREX_PAIRS = {
    ("EUR", "USD"): "EUR/USD",
    ("GBP", "USD"): "GBP/USD",
    ("USD", "JPY"): "USD/JPY",
    ("USD", "CNY"): "USD/CNY",
    ("USD", "CHF"): "USD/CHF",
    ("AUD", "USD"): "AUD/USD",
    ("USD", "CAD"): "USD/CAD",
    ("USD", "HKD"): "USD/HKD",
}


async def fetch_forex_rate(
    session: aiohttp.ClientSession,
    from_currency: str,
    to_currency: str,
    api_key: str,
) -> MarketQuote | None:
    """Fetch a single forex rate."""
    url = (
        f"{BASE_URL}?function=CURRENCY_EXCHANGE_RATE"
        f"&from_currency={from_currency}&to_currency={to_currency}"
        f"&apikey={api_key}"
    )
    try:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
            if resp.status != 200:
                return None
            data = await resp.json()

        rate_data = data.get("Realtime Currency Exchange Rate")
        if not rate_data:
            if "Note" in data or "Information" in data:
                logger.warning("Alpha Vantage rate limit reached")
            return None

        price = float(rate_data.get("5. Exchange Rate", 0))
        pair_name = FOREX_PAIRS.get((from_currency, to_currency), f"{from_currency}/{to_currency}")

        return MarketQuote(
            symbol=f"{from_currency}{to_currency}",
            name=pair_name,
            price=round(price, 4),
            change=0,
            change_pct=0,
            updated=datetime.now(timezone.utc),
            category="forex",
            sparkline=[],
        )
    except Exception as e:
        logger.debug(f"Alpha Vantage forex fetch failed: {e}")
        return None


_av_call_count = 0
_av_last_reset: datetime | None = None


async def fetch_forex_rates(api_key: str) -> list[MarketQuote]:
    """Fetch forex rates — rotates pairs across refreshes to stay within 25/day quota."""
    global _av_call_count, _av_last_reset
    if not api_key:
        return []

    now = datetime.now(timezone.utc)
    if _av_last_reset is None or (now - _av_last_reset).total_seconds() > 86400:
        _av_call_count = 0
        _av_last_reset = now

    if _av_call_count >= 22:
        logger.info("Alpha Vantage: daily quota nearly exhausted, skipping")
        return []

    all_pairs = list(FOREX_PAIRS.keys())
    offset = (_av_call_count // 3) % len(all_pairs)
    selected = (all_pairs[offset:] + all_pairs[:offset])[:3]

    quotes = []
    async with aiohttp.ClientSession() as session:
        for from_c, to_c in selected:
            q = await fetch_forex_rate(session, from_c, to_c, api_key)
            _av_call_count += 1
            if q:
                quotes.append(q)
            import asyncio
            await asyncio.sleep(1.5)

    logger.info(f"Alpha Vantage: fetched {len(quotes)} forex rates (daily calls: {_av_call_count}/25)")
    return quotes


async def fetch_global_quote(symbol: str, api_key: str) -> MarketQuote | None:
    """Fetch a single stock global quote."""
    if not api_key:
        return None

    url = f"{BASE_URL}?function=GLOBAL_QUOTE&symbol={symbol}&apikey={api_key}"
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                if resp.status != 200:
                    return None
                data = await resp.json()

        gq = data.get("Global Quote")
        if not gq or not gq.get("05. price"):
            return None

        price = float(gq["05. price"])
        change = float(gq.get("09. change", 0))
        change_pct = float(gq.get("10. change percent", "0").rstrip("%"))

        return MarketQuote(
            symbol=symbol,
            name=symbol,
            price=round(price, 2),
            change=round(change, 2),
            change_pct=round(change_pct, 2),
            volume=float(gq.get("06. volume", 0)),
            updated=datetime.now(timezone.utc),
            category="stock",
            sparkline=[],
        )
    except Exception as e:
        logger.debug(f"Alpha Vantage quote fetch failed: {e}")
        return None
