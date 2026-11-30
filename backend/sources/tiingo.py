"""
Tiingo API — Free tier: 1000 requests/day.
Covers: US stocks (IEX real-time), crypto, news.
Requires: Free API key from https://api.tiingo.com/
"""
import asyncio
import logging
from datetime import datetime, timezone

import aiohttp

from models import MarketQuote

logger = logging.getLogger(__name__)

IEX_URL = "https://api.tiingo.com/iex"
CRYPTO_URL = "https://api.tiingo.com/tiingo/crypto/prices"

US_STOCKS = [
    "AAPL", "MSFT", "GOOGL", "AMZN", "NVDA", "META", "TSLA",
    "JPM", "V", "JNJ", "WMT", "MA", "PG", "HD",
    "BAC", "DIS", "NFLX", "AMD", "INTC", "CRM",
    "PYPL", "UBER", "COIN", "SQ", "PLTR",
]

STOCK_NAMES = {
    "AAPL": "Apple", "MSFT": "Microsoft", "GOOGL": "Alphabet",
    "AMZN": "Amazon", "NVDA": "NVIDIA", "META": "Meta",
    "TSLA": "Tesla", "JPM": "JPMorgan", "V": "Visa",
    "JNJ": "J&J", "WMT": "Walmart", "MA": "Mastercard",
    "PG": "P&G", "HD": "Home Depot", "BAC": "BofA",
    "DIS": "Disney", "NFLX": "Netflix", "AMD": "AMD",
    "INTC": "Intel", "CRM": "Salesforce", "PYPL": "PayPal",
    "UBER": "Uber", "COIN": "Coinbase", "SQ": "Block",
    "PLTR": "Palantir",
}


async def fetch_us_stocks(api_key: str) -> list[MarketQuote]:
    """Fetch real-time US stock prices from Tiingo IEX endpoint."""
    if not api_key:
        return []

    symbols = ",".join(US_STOCKS)
    url = f"{IEX_URL}/?tickers={symbols}&token={api_key}"
    headers = {"Content-Type": "application/json"}

    quotes = []
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=headers, timeout=aiohttp.ClientTimeout(total=12)) as resp:
                if resp.status == 429:
                    logger.warning("Tiingo rate limit reached")
                    return quotes
                if resp.status != 200:
                    logger.warning(f"Tiingo returned {resp.status}")
                    return quotes
                data = await resp.json()

        for item in data:
            ticker = item.get("ticker", "").upper()
            last = item.get("last") or item.get("tngoLast") or 0
            prev = item.get("prevClose", 0)
            if not last:
                continue

            change = last - prev if prev else 0
            change_pct = (change / prev * 100) if prev else 0

            quotes.append(MarketQuote(
                symbol=ticker,
                name=STOCK_NAMES.get(ticker, ticker),
                price=round(last, 2),
                change=round(change, 2),
                change_pct=round(change_pct, 2),
                volume=item.get("volume", 0) or 0,
                updated=datetime.now(timezone.utc),
                category="us_stock",
                sparkline=[],
            ))

        logger.info(f"Tiingo: fetched {len(quotes)} US stock quotes")
    except Exception as e:
        logger.error(f"Tiingo stock fetch failed: {e}")

    return quotes


CRYPTO_NAMES = {
    "btcusd": ("BTC", "Bitcoin"),
    "ethusd": ("ETH", "Ethereum"),
    "solusd": ("SOL", "Solana"),
    "xrpusd": ("XRP", "XRP"),
    "bnbusd": ("BNB", "BNB"),
    "adausd": ("ADA", "Cardano"),
    "dogeusd": ("DOGE", "Dogecoin"),
}


async def fetch_crypto(api_key: str) -> list[MarketQuote]:
    """Fetch crypto prices from Tiingo."""
    if not api_key:
        return []

    all_tickers = list(CRYPTO_NAMES.keys())
    headers = {"Content-Type": "application/json", "Authorization": f"Token {api_key}"}

    quotes = []
    try:
        data = []
        async with aiohttp.ClientSession() as session:
            for i in range(0, len(all_tickers), 5):
                batch = all_tickers[i:i + 5]
                tickers = ",".join(batch)
                url = f"{CRYPTO_URL}?tickers={tickers}&resampleFreq=1day&token={api_key}"
                async with session.get(url, headers=headers, timeout=aiohttp.ClientTimeout(total=12)) as resp:
                    if resp.status != 200:
                        text = await resp.text()
                        logger.warning(f"Tiingo crypto batch returned {resp.status}: {text[:200]}")
                        continue
                    batch_data = await resp.json()
                    data.extend(batch_data)
                if i + 5 < len(all_tickers):
                    await asyncio.sleep(0.5)

        for item in data:
            ticker = item.get("ticker", "").lower()
            if ticker not in CRYPTO_NAMES:
                continue

            price_data = item.get("priceData", [])
            if not price_data:
                price = item.get("lastPrice") or item.get("close") or item.get("last")
                if price:
                    symbol, name = CRYPTO_NAMES[ticker]
                    quotes.append(MarketQuote(
                        symbol=symbol, name=name,
                        price=round(float(price), 2) if float(price) >= 1 else round(float(price), 6),
                        updated=datetime.now(timezone.utc), category="crypto",
                    ))
                continue

            latest = price_data[0]
            symbol, name = CRYPTO_NAMES[ticker]
            price = (
                latest.get("close") or latest.get("lastPrice")
                or latest.get("fxClose") or latest.get("open") or 0
            )
            if not price:
                continue

            quotes.append(MarketQuote(
                symbol=symbol,
                name=name,
                price=round(float(price), 2) if float(price) >= 1 else round(float(price), 6),
                updated=datetime.now(timezone.utc),
                category="crypto",
            ))

        logger.info(f"Tiingo: fetched {len(quotes)} crypto quotes")
    except Exception as e:
        logger.error(f"Tiingo crypto fetch failed: {e}")

    return quotes
