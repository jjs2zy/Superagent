"""
Binance Public API — Free, no API key required.
Covers: Crypto real-time prices and 24h stats.
Rate limit: 1200 requests/min for public endpoints.
"""
import logging
from datetime import datetime, timezone

import aiohttp

from models import MarketQuote

logger = logging.getLogger(__name__)

BASE_URL = "https://api.binance.com/api/v3"

TRACKED_PAIRS = {
    "BTCUSDT": ("BTC", "Bitcoin"),
    "ETHUSDT": ("ETH", "Ethereum"),
    "SOLUSDT": ("SOL", "Solana"),
    "XRPUSDT": ("XRP", "XRP"),
    "BNBUSDT": ("BNB", "BNB"),
    "ADAUSDT": ("ADA", "Cardano"),
    "DOGEUSDT": ("DOGE", "Dogecoin"),
    "DOTUSDT": ("DOT", "Polkadot"),
    "AVAXUSDT": ("AVAX", "Avalanche"),
    "LINKUSDT": ("LINK", "Chainlink"),
    "TRXUSDT": ("TRX", "TRON"),
    "LTCUSDT": ("LTC", "Litecoin"),
    "UNIUSDT": ("UNI", "Uniswap"),
    "MATICUSDT": ("MATIC", "Polygon"),
    "APTUSDT": ("APT", "Aptos"),
    "ARBUSDT": ("ARB", "Arbitrum"),
    "OPUSDT": ("OP", "Optimism"),
    "SUIUSDT": ("SUI", "Sui"),
}


async def fetch_crypto_prices() -> list[MarketQuote]:
    """Fetch 24h ticker stats from Binance."""
    symbols_param = ",".join(f'"{s}"' for s in TRACKED_PAIRS.keys())
    url = f'{BASE_URL}/ticker/24hr?symbols=[{symbols_param}]'

    quotes = []
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                if resp.status != 200:
                    logger.warning(f"Binance returned {resp.status}")
                    return quotes
                data = await resp.json()

        for item in data:
            symbol_pair = item.get("symbol", "")
            if symbol_pair not in TRACKED_PAIRS:
                continue

            symbol, name = TRACKED_PAIRS[symbol_pair]
            price = float(item.get("lastPrice", 0))
            change = float(item.get("priceChange", 0))
            change_pct = float(item.get("priceChangePercent", 0))
            volume = float(item.get("quoteVolume", 0))

            quotes.append(MarketQuote(
                symbol=symbol,
                name=name,
                price=round(price, 2) if price >= 1 else round(price, 6),
                change=round(change, 2) if abs(change) >= 0.01 else round(change, 6),
                change_pct=round(change_pct, 2),
                volume=round(volume, 0),
                updated=datetime.now(timezone.utc),
                category="crypto",
                sparkline=[],
            ))

        logger.info(f"Binance: fetched {len(quotes)} crypto prices")
    except Exception as e:
        logger.error(f"Binance fetch failed: {e}")

    return quotes


async def fetch_klines(symbol: str = "BTCUSDT", interval: str = "1d", limit: int = 7) -> list[float]:
    """Fetch kline/candlestick data for sparklines."""
    url = f"{BASE_URL}/klines?symbol={symbol}&interval={interval}&limit={limit}"
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=8)) as resp:
                if resp.status != 200:
                    return []
                data = await resp.json()
        return [round(float(k[4]), 2) for k in data]  # close prices
    except Exception:
        return []


async def fetch_all_sparklines() -> dict[str, list[float]]:
    """Fetch 7-day daily klines for all tracked pairs."""
    import asyncio
    result = {}

    async def _fetch_one(pair: str, symbol: str):
        prices = await fetch_klines(pair, "1d", 7)
        if prices:
            result[symbol] = prices

    tasks = [_fetch_one(pair, TRACKED_PAIRS[pair][0]) for pair in list(TRACKED_PAIRS.keys())[:10]]
    await asyncio.gather(*tasks, return_exceptions=True)
    return result
