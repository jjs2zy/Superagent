import asyncio
import logging
from datetime import datetime, timezone
from functools import partial

import yfinance as yf

from config import settings
from models import MarketQuote

logger = logging.getLogger(__name__)

SYMBOL_META = {
    "^GSPC": ("S&P 500", "indices"),
    "^DJI": ("Dow Jones", "indices"),
    "^IXIC": ("NASDAQ", "indices"),
    "^HSI": ("Hang Seng", "indices"),
    "000001.SS": ("Shanghai Composite", "indices"),
    "^N225": ("Nikkei 225", "indices"),
    "^FTSE": ("FTSE 100", "indices"),
    "^GDAXI": ("DAX", "indices"),
    "BTC-USD": ("Bitcoin", "crypto"),
    "ETH-USD": ("Ethereum", "crypto"),
    "SOL-USD": ("Solana", "crypto"),
    "XRP-USD": ("XRP", "crypto"),
    "EURUSD=X": ("EUR/USD", "forex"),
    "GBPUSD=X": ("GBP/USD", "forex"),
    "USDJPY=X": ("USD/JPY", "forex"),
    "USDCNY=X": ("USD/CNY", "forex"),
    "GC=F": ("Gold", "commodities"),
    "CL=F": ("Crude Oil WTI", "commodities"),
    "SI=F": ("Silver", "commodities"),
    "NG=F": ("Natural Gas", "commodities"),
}


def _fetch_quotes_sync(symbols: list[str]) -> list[MarketQuote]:
    quotes = []
    try:
        tickers = yf.Tickers(" ".join(symbols))
        for symbol in symbols:
            try:
                ticker = tickers.tickers.get(symbol)
                if not ticker:
                    continue
                info = ticker.fast_info
                name, category = SYMBOL_META.get(symbol, (symbol, "other"))

                price = getattr(info, "last_price", 0) or 0
                prev_close = getattr(info, "previous_close", 0) or 0
                change = price - prev_close if prev_close else 0
                change_pct = (change / prev_close * 100) if prev_close else 0

                sparkline = []
                try:
                    hist = ticker.history(period="5d", interval="1d")
                    if not hist.empty:
                        sparkline = hist["Close"].tolist()[-5:]
                except Exception:
                    pass

                quotes.append(MarketQuote(
                    symbol=symbol,
                    name=name,
                    price=round(price, 2),
                    change=round(change, 2),
                    change_pct=round(change_pct, 2),
                    volume=getattr(info, "last_volume", 0) or 0,
                    market_cap=getattr(info, "market_cap", 0) or 0,
                    updated=datetime.now(timezone.utc),
                    category=category,
                    sparkline=[round(v, 2) for v in sparkline],
                ))
            except Exception as e:
                logger.debug(f"Failed to fetch {symbol}: {e}")
    except Exception as e:
        logger.error(f"Market data batch fetch failed: {e}")
    return quotes


async def fetch_market_data(symbols: list[str] | None = None) -> list[MarketQuote]:
    if symbols is None:
        symbols = settings.MARKET_SYMBOLS

    loop = asyncio.get_event_loop()
    quotes = await loop.run_in_executor(None, partial(_fetch_quotes_sync, symbols))
    logger.info(f"Fetched {len(quotes)} market quotes")
    return quotes
