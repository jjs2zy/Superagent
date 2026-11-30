import logging
from datetime import datetime, timezone

from openai import AsyncOpenAI

from config import settings
from models import WorldBrief

logger = logging.getLogger(__name__)

_client: AsyncOpenAI | None = None


def get_client() -> AsyncOpenAI | None:
    global _client
    if _client is None and settings.OPENAI_API_KEY:
        _client = AsyncOpenAI(
            api_key=settings.OPENAI_API_KEY,
            base_url=settings.OPENAI_BASE_URL,
        )
    return _client


async def _gather_context() -> dict:
    """Gather all available data sources for a comprehensive brief."""
    import asyncio
    context: dict = {}

    async def _safe(name, coro):
        try:
            return name, await coro
        except Exception as e:
            logger.debug(f"Context source '{name}' failed: {e}")
            return name, None

    tasks = [
        _safe("fear_greed", _fetch_source("fear_greed")),
        _safe("sec", _fetch_source("sec")),
        _safe("calendar", _fetch_source("calendar")),
        _safe("markets", _fetch_source("markets")),
        _safe("telegram", _fetch_source("telegram")),
    ]
    results = await asyncio.gather(*tasks)
    for name, data in results:
        if data is not None:
            context[name] = data
    return context


async def _fetch_source(name: str):
    if name == "fear_greed":
        from sources.events import fetch_fear_greed
        return await fetch_fear_greed()
    elif name == "sec":
        from sources.sec_edgar import fetch_all_sec_data
        return await fetch_all_sec_data()
    elif name == "calendar":
        from sources.economic_calendar import fetch_all_calendar_data
        return await fetch_all_calendar_data()
    elif name == "markets":
        from sources.aggregator import fetch_all_market_data
        quotes = await fetch_all_market_data()
        if not quotes:
            return None
        return [{"symbol": q.symbol, "name": q.name, "price": q.price,
                 "change_pct": q.change_pct} for q in quotes[:20]]
    elif name == "telegram":
        from database import get_telegram_messages
        msgs = await get_telegram_messages(limit=15)
        return msgs
    return None


def _build_context_text(context: dict, lang: str) -> str:
    """Build structured context text from all gathered data sources."""
    sections = []

    # Fear & Greed
    fg = context.get("fear_greed")
    if fg:
        val = fg.get("value", "N/A")
        label = fg.get("label", "")
        history = fg.get("history", [])
        prev = ""
        if len(history) >= 2:
            prev = f", 前日: {history[1].get('value', '')}" if lang == "zh" else f", Previous: {history[1].get('value', '')}"
        if lang == "zh":
            sections.append(f"【恐慌贪婪指数】{val}/100 ({label}){prev}")
        else:
            sections.append(f"[Fear & Greed Index] {val}/100 ({label}){prev}")

    # Market data
    markets = context.get("markets")
    if markets:
        lines = []
        for q in markets:
            pct = q.get("change_pct", 0)
            arrow = "↑" if pct >= 0 else "↓"
            lines.append(f"  {q['name']}: {q['price']:,.2f} ({arrow}{abs(pct):.2f}%)")
        header = "【市场行情快照】" if lang == "zh" else "[Market Snapshot]"
        sections.append(f"{header}\n" + "\n".join(lines[:15]))

    # SEC filings
    sec = context.get("sec")
    if sec:
        items = []
        for filing in (sec.get("material_events") or [])[:5]:
            items.append(f"  8-K: {filing.get('title', '')[:80]}")
        for filing in (sec.get("insider_trading") or [])[:3]:
            items.append(f"  Form4: {filing.get('title', '')[:80]}")
        if items:
            header = "【SEC 最新动态】" if lang == "zh" else "[SEC Latest Filings]"
            sections.append(f"{header}\n" + "\n".join(items))

    # Calendar
    cal = context.get("calendar")
    if cal:
        items = []
        for ev in (cal.get("economic_calendar") or [])[:5]:
            impact = ev.get("impact", "")
            actual = f" Actual:{ev['actual']}" if ev.get("actual") is not None else ""
            items.append(f"  [{impact.upper()}] {ev.get('country','')} {ev.get('event','')}{actual}")
        for ev in (cal.get("earnings") or [])[:5]:
            items.append(f"  Earnings: {ev.get('symbol','')} {ev.get('date','')}")
        for ev in (cal.get("fda") or [])[:3]:
            items.append(f"  FDA: {ev.get('event', '')[:80]}")
        if items:
            header = "【财经日历与催化事件】" if lang == "zh" else "[Economic Calendar & Catalysts]"
            sections.append(f"{header}\n" + "\n".join(items))

    # Telegram intelligence
    tg = context.get("telegram")
    if tg:
        items = []
        for msg in tg[:8]:
            text = msg.get("text", "")[:100]
            ch = msg.get("channel", "")
            if text.strip():
                items.append(f"  [{ch}] {text}")
        if items:
            header = "【Telegram 实时情报】" if lang == "zh" else "[Telegram Intelligence]"
            sections.append(f"{header}\n" + "\n".join(items))

    return "\n\n".join(sections)


async def generate_brief(headlines: list[dict]) -> WorldBrief | None:
    client = get_client()
    if not client:
        logger.warning("OpenAI not configured. AI brief generation disabled.")
        return None

    if not headlines:
        return None

    context = await _gather_context()

    headline_text = "\n".join(
        f"- [{h.get('source', 'Unknown')}] {h.get('title', '')}"
        for h in headlines[:30]
    )

    lang = settings.BRIEF_LANGUAGE
    context_text = _build_context_text(context, lang)

    if lang == "zh":
        prompt = f"""你是一位资深金融分析师和投资顾问。综合以下多维度数据，撰写一份有投资参考价值的智能简报（400-600字）：

===== 实时市场数据 =====
{context_text}

===== 最新新闻标题 =====
{headline_text}

请按以下结构撰写：

1. **市场情绪总览**：基于恐慌贪婪指数、市场行情和新闻基调，判断当前市场情绪（乐观/中性/悲观），用一句话概括
2. **核心市场动态**：今日最具影响力的 2-3 个事件及其对市场的影响
3. **SEC 与监管信号**：值得关注的 SEC 动态、内部交易异动或监管变化
4. **投资机会与风险**：结合财报日历、FDA 催化事件、IPO 等，指出近期的投资机会和需要规避的风险
5. **操作建议**：基于以上分析，给出 2-3 条具体的投资关注方向

请用专业、简洁的中文撰写。使用要点列表提高可读性。
在简报开头展示恐慌贪婪指数仪表盘。
聚焦可操作的投资洞察，避免泛泛而谈。"""
    else:
        prompt = f"""You are a senior financial analyst and investment advisor. Based on the following multi-dimensional data,
write a comprehensive intelligence brief (400-600 words) with investment value:

===== Real-time Market Data =====
{context_text}

===== Latest Headlines =====
{headline_text}

Structure your brief as follows:

1. **Market Sentiment Overview**: Based on Fear & Greed Index, market data, and news tone, assess current sentiment in one line
2. **Key Market Movers**: Top 2-3 most impactful events and their market implications
3. **SEC & Regulatory Signals**: Notable SEC filings, insider trading activity, or regulatory changes
4. **Opportunities & Risks**: Highlight upcoming catalysts (earnings, FDA dates, IPOs) and risks to watch
5. **Actionable Takeaways**: 2-3 specific investment themes or sectors to watch

Write in a professional, concise style. Use bullet points for readability.
Start with a Fear & Greed Index dashboard line.
Focus on actionable investment insights, avoid generic commentary."""

    try:
        response = await client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[
                {"role": "system", "content":
                    "你是一位专业的金融情报分析师和投资顾问，擅长从多维度数据中提炼有投资价值的洞察。"
                    if lang == "zh" else
                    "You are a professional financial intelligence analyst and investment advisor, skilled at extracting actionable insights from multi-dimensional data."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.3,
            max_tokens=1200,
        )
        content = response.choices[0].message.content or ""
        return WorldBrief(
            content=content,
            generated_at=datetime.now(timezone.utc),
            headlines_used=len(headlines[:30]),
            model=settings.OPENAI_MODEL,
        )
    except Exception as e:
        logger.error(f"AI brief generation failed: {e}")
        return None


async def analyze_news_item(title: str, summary: str) -> str:
    client = get_client()
    if not client:
        return ""

    try:
        response = await client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[
                {"role": "system", "content": "Provide a one-sentence market impact analysis."},
                {"role": "user", "content": f"Title: {title}\nSummary: {summary}\n\nWhat is the market impact?"},
            ],
            temperature=0.2,
            max_tokens=100,
        )
        return response.choices[0].message.content or ""
    except Exception as e:
        logger.debug(f"News analysis failed: {e}")
        return ""


async def classify_alert_level(text: str) -> str:
    client = get_client()
    if not client:
        return "info"

    try:
        response = await client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": "Classify the urgency of this financial news as exactly one word: info, warning, or critical.",
                },
                {"role": "user", "content": text},
            ],
            temperature=0,
            max_tokens=10,
        )
        result = (response.choices[0].message.content or "info").strip().lower()
        if result in ("info", "warning", "critical"):
            return result
        return "info"
    except Exception:
        return "info"
