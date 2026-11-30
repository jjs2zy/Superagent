"""
Tushare Pro API — Free tier with registration.
Covers: A-shares, HK stocks, futures, funds.
Requires: Free token from https://tushare.pro/register
Note: Uses HTTP API directly (no tushare package needed).
"""
import logging
from datetime import datetime, timezone

import aiohttp

from models import MarketQuote

logger = logging.getLogger(__name__)

BASE_URL = "http://api.tushare.pro"

A_SHARE_INDICES = {
    "000001.SH": ("上证指数", "Shanghai Composite"),
    "399001.SZ": ("深证成指", "Shenzhen Component"),
    "399006.SZ": ("创业板指", "ChiNext Index"),
    "000300.SH": ("沪深300", "CSI 300"),
    "000016.SH": ("上证50", "SSE 50"),
    "000905.SH": ("中证500", "CSI 500"),
    "000852.SH": ("中证1000", "CSI 1000"),
}

HK_INDICES = {
    "HSI": ("恒生指数", "Hang Seng Index"),
    "HSCEI": ("国企指数", "Hang Seng China Enterprises"),
    "HSTECH": ("恒生科技", "Hang Seng TECH"),
}


async def _call_tushare(api_name: str, token: str, params: dict = None, fields: str = "") -> list[dict]:
    payload = {
        "api_name": api_name,
        "token": token,
        "params": params or {},
        "fields": fields,
    }
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(BASE_URL, json=payload, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                if resp.status != 200:
                    return []
                data = await resp.json()

        if data.get("code") != 0:
            msg = data.get("msg", "Unknown error")
            if "每分钟" in msg or "权限" in msg:
                logger.warning(f"Tushare limit: {msg}")
            else:
                logger.debug(f"Tushare error: {msg}")
            return []

        fields_list = data.get("data", {}).get("fields", [])
        items_list = data.get("data", {}).get("items", [])
        return [dict(zip(fields_list, row)) for row in items_list]
    except Exception as e:
        logger.error(f"Tushare API call failed: {e}")
        return []


async def fetch_a_share_indices(token: str) -> list[MarketQuote]:
    """Fetch A-share index real-time quotes."""
    if not token:
        return []

    today = datetime.now().strftime("%Y%m%d")
    quotes = []

    for ts_code, (cn_name, en_name) in A_SHARE_INDICES.items():
        rows = await _call_tushare(
            "index_daily",
            token,
            params={"ts_code": ts_code, "start_date": today, "end_date": today},
            fields="ts_code,trade_date,close,pre_close,change,pct_chg,vol,amount",
        )
        if not rows:
            # Try previous trading day
            rows = await _call_tushare(
                "index_daily",
                token,
                params={"ts_code": ts_code, "limit": 1},
                fields="ts_code,trade_date,close,pre_close,change,pct_chg,vol,amount",
            )

        if rows:
            r = rows[0]
            quotes.append(MarketQuote(
                symbol=ts_code,
                name=f"{en_name} ({cn_name})",
                price=round(float(r.get("close", 0)), 2),
                change=round(float(r.get("change", 0)), 2),
                change_pct=round(float(r.get("pct_chg", 0)), 2),
                volume=float(r.get("vol", 0)) * 100,  # tushare vol unit is 手
                updated=datetime.now(timezone.utc),
                category="cn_index",
                sparkline=[],
            ))

    logger.info(f"Tushare: fetched {len(quotes)} A-share indices")
    return quotes


async def fetch_a_share_sparklines(token: str) -> dict[str, list[float]]:
    """Fetch recent close prices for sparklines."""
    if not token:
        return {}

    result = {}
    for ts_code in list(A_SHARE_INDICES.keys())[:4]:
        rows = await _call_tushare(
            "index_daily",
            token,
            params={"ts_code": ts_code, "limit": 7},
            fields="close",
        )
        if rows:
            prices = [float(r["close"]) for r in reversed(rows)]
            result[ts_code] = prices

    return result


async def fetch_hk_connect_top10(token: str, direction: str = "north") -> list[dict]:
    """Fetch top 10 northbound/southbound holdings — useful as market sentiment indicator."""
    if not token:
        return []

    api = "hsgt_top10" if direction == "north" else "ggt_top10"
    rows = await _call_tushare(
        api,
        token,
        params={"limit": 10},
        fields="trade_date,ts_code,name,close,change,rank,market_type,amount,net_amount",
    )
    return rows
