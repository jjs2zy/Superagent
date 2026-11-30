"""
Finnhub API — Free tier: 60 calls/min.
Covers: US stocks real-time quotes, company profiles.
Requires: Free API key from https://finnhub.io/register
"""
import asyncio
import logging
from datetime import datetime, timezone

import aiohttp

from models import MarketQuote

logger = logging.getLogger(__name__)

BASE_URL = "https://finnhub.io/api/v1"

US_STOCKS = {
    "AAPL": "Apple",
    "MSFT": "Microsoft",
    "GOOGL": "Alphabet",
    "AMZN": "Amazon",
    "NVDA": "NVIDIA",
    "META": "Meta",
    "TSLA": "Tesla",
    "BRK.B": "Berkshire Hathaway",
    "JPM": "JPMorgan Chase",
    "V": "Visa",
    "JNJ": "Johnson & Johnson",
    "WMT": "Walmart",
    "MA": "Mastercard",
    "PG": "Procter & Gamble",
    "HD": "Home Depot",
    "BAC": "Bank of America",
    "DIS": "Disney",
    "NFLX": "Netflix",
    "AMD": "AMD",
    "INTC": "Intel",
}

ETF_SYMBOLS = {
    "SPY": "S&P 500 ETF",
    "QQQ": "NASDAQ 100 ETF",
    "DIA": "Dow Jones ETF",
    "IWM": "Russell 2000 ETF",
    "GLD": "Gold ETF",
    "TLT": "20+ Year Treasury ETF",
    "VIX": "Volatility Index",
}


async def _fetch_quote(session: aiohttp.ClientSession, symbol: str, api_key: str) -> dict | None:
    url = f"{BASE_URL}/quote?symbol={symbol}&token={api_key}"
    try:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=8)) as resp:
            if resp.status == 429:
                logger.warning("Finnhub rate limit hit")
                return None
            if resp.status != 200:
                return None
            return await resp.json()
    except Exception:
        return None


async def fetch_us_stocks(api_key: str) -> list[MarketQuote]:
    """Fetch real-time US stock quotes from Finnhub."""
    if not api_key:
        return []

    quotes = []
    all_symbols = {**US_STOCKS, **ETF_SYMBOLS}

    async with aiohttp.ClientSession() as session:
        # Batch in groups of 10 to respect rate limits
        symbol_list = list(all_symbols.items())
        for i in range(0, len(symbol_list), 10):
            batch = symbol_list[i:i + 10]
            tasks = [_fetch_quote(session, sym, api_key) for sym, _ in batch]
            results = await asyncio.gather(*tasks, return_exceptions=True)

            for (symbol, name), result in zip(batch, results):
                if isinstance(result, dict) and result.get("c"):
                    price = result["c"]       # current price
                    prev = result["pc"] or 0  # previous close
                    change = price - prev
                    change_pct = (change / prev * 100) if prev else 0

                    cat = "etf" if symbol in ETF_SYMBOLS else "us_stock"
                    quotes.append(MarketQuote(
                        symbol=symbol,
                        name=name,
                        price=round(price, 2),
                        change=round(change, 2),
                        change_pct=round(change_pct, 2),
                        volume=0,
                        updated=datetime.now(timezone.utc),
                        category=cat,
                        sparkline=[],
                    ))

            if i + 10 < len(symbol_list):
                await asyncio.sleep(1.1)

    logger.info(f"Finnhub: fetched {len(quotes)} US stock quotes")
    return quotes


async def fetch_market_news(api_key: str, category: str = "general") -> list[dict]:
    """Fetch market news from Finnhub."""
    if not api_key:
        return []
    url = f"{BASE_URL}/news?category={category}&token={api_key}"
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=8)) as resp:
                if resp.status != 200:
                    return []
                return await resp.json()
    except Exception:
        return []
