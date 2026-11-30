"""
CoinGecko API — Free, no API key required.
Covers: Crypto (BTC, ETH, SOL, XRP, etc.)
Rate limit: ~10-30 calls/min
"""
import logging
from datetime import datetime, timezone

import aiohttp

from models import MarketQuote

logger = logging.getLogger(__name__)

BASE_URL = "https://api.coingecko.com/api/v3"

CRYPTO_IDS = {
    "bitcoin": ("BTC", "Bitcoin"),
    "ethereum": ("ETH", "Ethereum"),
    "solana": ("SOL", "Solana"),
    "ripple": ("XRP", "XRP"),
    "binancecoin": ("BNB", "BNB"),
    "cardano": ("ADA", "Cardano"),
    "dogecoin": ("DOGE", "Dogecoin"),
    "polkadot": ("DOT", "Polkadot"),
    "avalanche-2": ("AVAX", "Avalanche"),
    "chainlink": ("LINK", "Chainlink"),
    "tron": ("TRX", "TRON"),
    "polygon-ecosystem-token": ("POL", "Polygon"),
    "litecoin": ("LTC", "Litecoin"),
    "uniswap": ("UNI", "Uniswap"),
}


async def fetch_crypto_prices() -> list[MarketQuote]:
    """Fetch crypto prices from CoinGecko."""
    ids = ",".join(CRYPTO_IDS.keys())
    url = f"{BASE_URL}/simple/price?ids={ids}&vs_currencies=usd&include_24hr_change=true&include_24hr_vol=true&include_market_cap=true"

    quotes = []
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                if resp.status != 200:
                    logger.warning(f"CoinGecko returned {resp.status}")
                    return quotes
                data = await resp.json()

        for coin_id, (symbol, name) in CRYPTO_IDS.items():
            info = data.get(coin_id)
            if not info:
                continue
            price = info.get("usd", 0)
            change_pct = info.get("usd_24h_change", 0) or 0
            prev_price = price / (1 + change_pct / 100) if change_pct != -100 else price
            change = price - prev_price

            quotes.append(MarketQuote(
                symbol=symbol,
                name=name,
                price=round(price, 2) if price >= 1 else round(price, 6),
                change=round(change, 2) if abs(change) >= 0.01 else round(change, 6),
                change_pct=round(change_pct, 2),
                volume=info.get("usd_24h_vol", 0) or 0,
                market_cap=info.get("usd_market_cap", 0) or 0,
                updated=datetime.now(timezone.utc),
                category="crypto",
                sparkline=[],
            ))

        logger.info(f"CoinGecko: fetched {len(quotes)} crypto prices")
    except Exception as e:
        logger.error(f"CoinGecko fetch failed: {e}")

    return quotes


async def fetch_sparklines() -> dict[str, list[float]]:
    """Fetch 7-day sparkline data for top cryptos."""
    ids = ",".join(list(CRYPTO_IDS.keys())[:10])
    url = f"{BASE_URL}/coins/markets?vs_currency=usd&ids={ids}&sparkline=true&price_change_percentage=7d"

    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=15)) as resp:
                if resp.status != 200:
                    return {}
                data = await resp.json()

        result = {}
        for coin in data:
            coin_id = coin.get("id")
            if coin_id in CRYPTO_IDS:
                symbol = CRYPTO_IDS[coin_id][0]
                sparkline = coin.get("sparkline_in_7d", {}).get("price", [])
                if sparkline:
                    # Downsample to ~20 points
                    step = max(1, len(sparkline) // 20)
                    result[symbol] = [round(v, 2) for v in sparkline[::step]][-20:]
        return result
    except Exception as e:
        logger.debug(f"CoinGecko sparkline fetch failed: {e}")
        return {}
