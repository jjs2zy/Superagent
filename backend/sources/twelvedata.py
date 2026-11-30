"""
Twelve Data API — Free tier: 800 calls/day, 8/min.
Covers: Stocks, forex, crypto, ETFs, indices.
Requires: Free API key from https://twelvedata.com/register
"""
import asyncio
import logging
from datetime import datetime, timezone

import aiohttp

from models import MarketQuote

logger = logging.getLogger(__name__)

BASE_URL = "https://api.twelvedata.com"

TRACKED_SYMBOLS = {
    "EUR/USD": ("EUR/USD", "forex"),
    "GBP/USD": ("GBP/USD", "forex"),
    "USD/JPY": ("USD/JPY", "forex"),
    "USD/CNH": ("USD/CNH", "forex"),
    "AUD/USD": ("AUD/USD", "forex"),
    "USD/CHF": ("USD/CHF", "forex"),
    "GLD": ("Gold (ETF)", "commodities"),
    "USO": ("Oil (ETF)", "commodities"),
    "SLV": ("Silver (ETF)", "commodities"),
    "SPY": ("S&P 500 ETF", "etf"),
    "QQQ": ("NASDAQ 100 ETF", "etf"),
    "VIX": ("VIX", "indices"),
}


async def _fetch_quote(session: aiohttp.ClientSession, symbol: str, api_key: str) -> dict | None:
    url = f"{BASE_URL}/quote?symbol={symbol}&apikey={api_key}"
    try:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=8)) as resp:
            if resp.status == 429:
                logger.warning("Twelve Data rate limit hit")
                return None
            if resp.status != 200:
                return None
            data = await resp.json()
            if data.get("code") == 400 or data.get("status") == "error":
                logger.debug(f"Twelve Data error for {symbol}: {data.get('message', '')}")
                return None
            return data
    except Exception:
        return None


async def fetch_prices(api_key: str) -> list[MarketQuote]:
    """Fetch quotes from Twelve Data using individual /quote calls in batches."""
    if not api_key:
        return []

    quotes: list[MarketQuote] = []
    symbol_list = list(TRACKED_SYMBOLS.items())

    async with aiohttp.ClientSession() as session:
        for i in range(0, len(symbol_list), 6):
            batch = symbol_list[i:i + 6]
            tasks = [_fetch_quote(session, sym, api_key) for sym, _ in batch]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            for (symbol, (name, cat)), result in zip(batch, results):
                if isinstance(result, Exception) or result is None:
                    continue
                price = _extract_price(result)
                if not price:
                    continue

                prev = float(result.get("previous_close", 0) or 0)
                change = float(result.get("change", 0) or 0)
                change_pct = float(result.get("percent_change", 0) or 0)
                volume = float(result.get("volume", 0) or 0)

                quotes.append(MarketQuote(
                    symbol=symbol.replace("/", ""),
                    name=name,
                    price=round(price, 4),
                    change=round(change, 4),
                    change_pct=round(change_pct, 2),
                    volume=volume,
                    updated=datetime.now(timezone.utc),
                    category=cat,
                ))

            if i + 6 < len(symbol_list):
                await asyncio.sleep(1.5)

    logger.info(f"Twelve Data: fetched {len(quotes)} quotes")
    return quotes


def _extract_price(data: dict) -> float | None:
    for key in ("close", "price", "last"):
        val = data.get(key)
        if val:
            try:
                return float(val)
            except (ValueError, TypeError):
                continue
    return None


async def fetch_time_series(api_key: str, symbol: str, interval: str = "1day", outputsize: int = 7) -> list[float]:
    """Fetch time series data for sparklines."""
    if not api_key:
        return []

    url = (
        f"{BASE_URL}/time_series?symbol={symbol}&interval={interval}"
        f"&outputsize={outputsize}&apikey={api_key}"
    )
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                if resp.status != 200:
                    return []
                data = await resp.json()

        values = data.get("values", [])
        closes = [float(v["close"]) for v in reversed(values) if "close" in v]
        return closes
    except Exception:
        return []


async def fetch_quote_detail(api_key: str, symbol: str) -> MarketQuote | None:
    """Fetch detailed quote with change data."""
    if not api_key:
        return None

    url = f"{BASE_URL}/quote?symbol={symbol}&apikey={api_key}"
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                if resp.status != 200:
                    return None
                data = await resp.json()

        if data.get("status") == "error":
            return None

        price = _extract_price(data)
        if not price:
            return None

        name = data.get("name", symbol)
        change = float(data.get("change", 0) or 0)
        change_pct = float(data.get("percent_change", 0) or 0)
        volume = float(data.get("volume", 0) or 0)

        return MarketQuote(
            symbol=symbol.replace("/", ""),
            name=name,
            price=round(price, 4),
            change=round(change, 4),
            change_pct=round(change_pct, 2),
            volume=volume,
            updated=datetime.now(timezone.utc),
            category="other",
        )
    except Exception:
        return None
