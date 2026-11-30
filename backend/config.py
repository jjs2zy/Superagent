import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")


class Settings:
    # Telegram Bot
    TELEGRAM_BOT_TOKEN: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    TELEGRAM_CHAT_ID: str = os.getenv("TELEGRAM_CHAT_ID", "")

    # Telegram User Client (for monitoring channels)
    # If not provided, uses Telegram Desktop's public API credentials
    TELEGRAM_API_ID: str = os.getenv("TELEGRAM_API_ID", "2040")
    TELEGRAM_API_HASH: str = os.getenv("TELEGRAM_API_HASH", "b18441a1ff607e10a989891a5462e627")
    TELEGRAM_PHONE: str = os.getenv("TELEGRAM_PHONE", "")
    # Feishu (Lark) bot — push alerts to a Feishu chat
    FEISHU_APP_ID: str = os.getenv("FEISHU_APP_ID", "")
    FEISHU_APP_SECRET: str = os.getenv("FEISHU_APP_SECRET", "")
    # chat_id (oc_...) of a chat the bot is in, or "user:<open_id>" to DM the bot user
    FEISHU_CHAT_ID: str = os.getenv("FEISHU_CHAT_ID", "")
    # Optional custom base URL (e.g. for a Lark data region); defaults to Feishu open platform
    FEISHU_API_BASE: str = os.getenv("FEISHU_API_BASE", "https://open.feishu.cn")

    TELEGRAM_CHANNELS: list[str] = [
        ch.strip()
        for ch in os.getenv("TELEGRAM_CHANNELS", "").split(",")
        if ch.strip()
    ]

    # OpenAI / LLM
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    OPENAI_BASE_URL: str = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
    OPENAI_MODEL: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    BRIEF_LANGUAGE: str = os.getenv("BRIEF_LANGUAGE", "zh")

    # Market Data — yfinance symbols (fallback source)
    MARKET_SYMBOLS: list[str] = [
        s.strip()
        for s in os.getenv(
            "MARKET_SYMBOLS",
            "^GSPC,^DJI,^IXIC,^HSI,000001.SS,^N225,^FTSE,^GDAXI,BTC-USD,ETH-USD,EURUSD=X,GBPUSD=X,USDJPY=X,GC=F,CL=F",
        ).split(",")
    ]

    # Data Source API Keys (all free tiers)
    FINNHUB_API_KEY: str = os.getenv("FINNHUB_API_KEY", "")
    ALPHAVANTAGE_API_KEY: str = os.getenv("ALPHAVANTAGE_API_KEY", "")
    TWELVEDATA_API_KEY: str = os.getenv("TWELVEDATA_API_KEY", "")
    TUSHARE_TOKEN: str = os.getenv("TUSHARE_TOKEN", "")
    TIINGO_API_KEY: str = os.getenv("TIINGO_API_KEY", "")

    # Google News RSS trick (same as WorldMonitor) — always fresh, bypasses paywalls
    @staticmethod
    def _gn(q: str) -> str:
        from urllib.parse import quote
        return f"https://news.google.com/rss/search?q={quote(q)}&hl=en-US&gl=US&ceid=US:en"

    @staticmethod
    def _gn_zh(q: str) -> str:
        from urllib.parse import quote
        return f"https://news.google.com/rss/search?q={quote(q)}&hl=zh-CN&gl=CN&ceid=CN:zh-Hans"

    # RSS Feeds — real-time first, Google News as supplement
    @property
    def RSS_FEEDS(self) -> dict[str, list[dict[str, str]]]:
        gn = self._gn
        gn_zh = self._gn_zh
        return {
            "Breaking & Wire Services": [
                {"name": "Reuters", "url": gn("site:reuters.com when:1h")},
                {"name": "AP News", "url": gn("site:apnews.com when:3h")},
                {"name": "Bloomberg", "url": "https://feeds.bloomberg.com/markets/news.rss"},
                {"name": "BBC World", "url": "https://feeds.bbci.co.uk/news/world/rss.xml"},
                {"name": "BBC Business", "url": "https://feeds.bbci.co.uk/news/business/rss.xml"},
                {"name": "CNN", "url": gn("site:cnn.com when:3h")},
                {"name": "NPR News", "url": "https://feeds.npr.org/1001/rss.xml"},
                {"name": "ABC News", "url": "https://abcnews.go.com/abcnews/topstories"},
                {"name": "CBS News", "url": "https://www.cbsnews.com/latest/rss/main"},
                {"name": "NBC News", "url": "https://feeds.nbcnews.com/nbcnews/public/news"},
                {"name": "Sky News", "url": "https://feeds.skynews.com/feeds/rss/world.xml"},
            ],
            "Global Markets & Finance": [
                {"name": "CNBC Top", "url": "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100003114"},
                {"name": "CNBC Markets", "url": "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=20910258"},
                {"name": "CNBC World", "url": "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100727362"},
                {"name": "MarketWatch", "url": "https://feeds.marketwatch.com/marketwatch/topstories"},
                {"name": "Yahoo Finance", "url": gn("site:finance.yahoo.com when:3h")},
                {"name": "FT", "url": gn("site:ft.com when:6h")},
                {"name": "Seeking Alpha", "url": "https://seekingalpha.com/market_currents.xml"},
                {"name": "Zero Hedge", "url": "https://feeds.feedburner.com/zerohedge/feed"},
                {"name": "Investing.com", "url": "https://www.investing.com/rss/news.rss"},
                {"name": "Benzinga", "url": "https://www.benzinga.com/feed"},
                {"name": "Motley Fool", "url": "https://www.fool.com/feeds/index.aspx?id=foolwatch-feed"},
            ],
            "Finnhub Real-time": [],
            "US Government & Policy": [
                {"name": "White House", "url": gn("site:whitehouse.gov when:1d")},
                {"name": "State Dept", "url": gn('site:state.gov OR "State Department" when:1d')},
                {"name": "Pentagon", "url": gn("site:defense.gov OR Pentagon when:1d")},
                {"name": "Treasury", "url": gn('site:treasury.gov OR "Treasury Department" when:1d')},
                {"name": "Federal Reserve", "url": "https://www.federalreserve.gov/feeds/press_all.xml"},
                {"name": "SEC", "url": "https://www.sec.gov/news/pressreleases.rss"},
                {"name": "DOJ", "url": gn('site:justice.gov OR "Justice Department" DOJ when:1d')},
                {"name": "CISA", "url": "https://www.cisa.gov/cybersecurity-advisories/all.xml"},
                {"name": "Politico", "url": "https://rss.politico.com/politics-news.xml"},
            ],
            "Central Banks & Intl Orgs": [
                {"name": "ECB Press", "url": "https://www.ecb.europa.eu/rss/press.html"},
                {"name": "Bank of England", "url": "https://www.bankofengland.co.uk/rss/news"},
                {"name": "IMF News", "url": "https://www.imf.org/en/News/rss"},
                {"name": "UN News", "url": "https://news.un.org/feed/subscribe/en/news/all/rss.xml"},
                {"name": "WHO", "url": "https://www.who.int/rss-feeds/news-english.xml"},
                {"name": "IAEA", "url": "https://www.iaea.org/feeds/topnews"},
            ],
            "金十快讯": [
                {"name": "金十快讯", "url": gn_zh("site:flash.jin10.com")},
            ],
            "Crypto & Digital Assets": [
                {"name": "CoinDesk", "url": gn("site:coindesk.com when:6h")},
                {"name": "CoinTelegraph", "url": "https://cointelegraph.com/rss"},
                {"name": "The Block", "url": "https://www.theblock.co/rss.xml"},
                {"name": "Decrypt", "url": "https://decrypt.co/feed"},
                {"name": "Bitcoin Magazine", "url": "https://bitcoinmagazine.com/.rss/full/"},
                {"name": "Crypto Regulation", "url": gn('(crypto regulation OR "digital asset" regulation OR stablecoin) when:1d')},
            ],
            "China & Asia": [
                {"name": "SCMP Economy", "url": "https://www.scmp.com/rss/5/feed"},
                {"name": "SCMP China", "url": "https://www.scmp.com/rss/4/feed"},
                {"name": "36kr", "url": "https://36kr.com/feed"},
                {"name": "Nikkei Asia", "url": gn("site:asia.nikkei.com when:1d")},
                {"name": "Caixin Global", "url": gn("site:caixinglobal.com when:1d")},
                {"name": "BBC Asia", "url": "https://feeds.bbci.co.uk/news/world/asia/rss.xml"},
                {"name": "CNA Singapore", "url": "https://www.channelnewsasia.com/api/v1/rss-outbound-feed?_format=xml"},
                {"name": "The Diplomat", "url": "https://thediplomat.com/feed/"},
                {"name": "Yonhap News", "url": gn("site:en.yna.co.kr when:1d")},
                {"name": "Xinhua", "url": gn("site:news.cn OR Xinhua when:6h")},
                {"name": "Dawn Asia", "url": "https://www.dawn.com/feeds/home"},
            ],
            "Middle East & Africa": [
                {"name": "BBC Middle East", "url": "https://feeds.bbci.co.uk/news/world/middle_east/rss.xml"},
                {"name": "Al Jazeera", "url": gn("site:aljazeera.com when:3h")},
                {"name": "Guardian ME", "url": "https://www.theguardian.com/world/middleeast/rss"},
                {"name": "Iran International", "url": gn("site:iranintl.com when:1d")},
                {"name": "Arab News", "url": gn("site:arabnews.com when:1d")},
                {"name": "BBC Africa", "url": "https://feeds.bbci.co.uk/news/world/africa/rss.xml"},
            ],
            "Europe & Russia": [
                {"name": "France 24", "url": "https://www.france24.com/en/rss"},
                {"name": "EuroNews", "url": "https://www.euronews.com/rss?format=xml"},
                {"name": "DW News", "url": "https://rss.dw.com/xml/rss-en-all"},
                {"name": "Le Monde", "url": "https://www.lemonde.fr/en/rss/une.xml"},
                {"name": "Guardian World", "url": "https://www.theguardian.com/world/rss"},
                {"name": "Kyiv Independent", "url": gn("site:kyivindependent.com when:1d")},
                {"name": "Moscow Times", "url": "https://www.themoscowtimes.com/rss/news"},
                {"name": "TASS", "url": gn("site:tass.com OR TASS Russia when:6h")},
            ],
            "Defense & Intelligence": [
                {"name": "Defense One", "url": "https://www.defenseone.com/rss/all/"},
                {"name": "Breaking Defense", "url": "https://breakingdefense.com/feed/"},
                {"name": "The War Zone", "url": "https://www.twz.com/feed"},
                {"name": "Defense News", "url": "https://www.defensenews.com/arc/outboundfeeds/rss/?outputType=xml"},
                {"name": "Military Times", "url": "https://www.militarytimes.com/arc/outboundfeeds/rss/?outputType=xml"},
                {"name": "USNI News", "url": "https://news.usni.org/feed"},
                {"name": "Oryx OSINT", "url": "https://www.oryxspioenkop.com/feeds/posts/default?alt=rss"},
                {"name": "Bellingcat", "url": gn("site:bellingcat.com when:7d")},
            ],
            "Think Tanks & Analysis": [
                {"name": "Foreign Policy", "url": "https://foreignpolicy.com/feed/"},
                {"name": "Foreign Affairs", "url": "https://www.foreignaffairs.com/rss.xml"},
                {"name": "Atlantic Council", "url": "https://www.atlanticcouncil.org/feed/"},
                {"name": "CrisisWatch", "url": "https://www.crisisgroup.org/rss"},
                {"name": "Brookings", "url": gn("site:brookings.edu when:3d")},
                {"name": "CSIS", "url": gn("site:csis.org when:3d")},
                {"name": "Krebs Security", "url": "https://krebsonsecurity.com/feed/"},
            ],
            "Commodities & Energy": [
                {"name": "Oil & Gas", "url": gn('(oil price OR OPEC OR "natural gas" OR LNG) when:6h')},
                {"name": "Gold & Metals", "url": gn('("gold price" OR "silver price" OR "precious metals") when:6h')},
                {"name": "OilPrice.com", "url": "https://oilprice.com/rss/main"},
                {"name": "Mining.com", "url": "https://www.mining.com/feed/"},
            ],
            "Macro & Economics": [
                {"name": "Economic Data", "url": gn('(CPI OR inflation OR GDP OR "economic data" OR "jobs report") when:6h')},
                {"name": "Forex News", "url": gn('(forex OR currency OR "exchange rate" OR "US dollar") when:6h')},
                {"name": "Bond Market", "url": gn('("bond market" OR "treasury yield" OR "bond yield") when:1d')},
                {"name": "Project Syndicate", "url": "https://www.project-syndicate.org/rss"},
                {"name": "FRED Blog", "url": "https://fredblog.stlouisfed.org/feed/"},
                {"name": "BIS Speeches", "url": "https://www.bis.org/doclist/cbspeeches.rss"},
            ],
            "SEC & Insider Trading": [
                {"name": "SEC Press Releases", "url": "https://www.sec.gov/news/pressreleases.rss"},
                {"name": "SEC Litigation", "url": "https://www.sec.gov/rss/litigation/litreleases.xml"},
                {"name": "SEC Trading Suspensions", "url": "https://www.sec.gov/rss/news/trading-suspensions.xml"},
                {"name": "Insider Buying", "url": gn('("insider buying" OR "insider purchase" OR "Form 4" CEO buying) when:1d')},
                {"name": "13F Filings", "url": gn('("13F filing" OR "institutional holdings" OR "hedge fund position") when:1d')},
                {"name": "SEC Enforcement", "url": gn('("SEC enforcement" OR "SEC charges" OR "SEC investigation") when:1d')},
            ],
            "IPO & M&A": [
                {"name": "IPO News", "url": gn('(IPO OR "initial public offering" OR "goes public" OR SPAC) when:1d')},
                {"name": "M&A News", "url": gn('(acquisition OR merger OR takeover OR buyout) when:1d')},
                {"name": "PE & VC", "url": gn('("private equity" OR "venture capital" OR "funding round") when:1d')},
            ],
            "Earnings & Analysts": [
                {"name": "Earnings Reports", "url": gn('("earnings report" OR "quarterly results" OR "beats estimates" OR "misses estimates") when:6h')},
                {"name": "Analyst Ratings", "url": gn('("price target" OR upgrade OR downgrade OR "analyst rating") when:1d')},
                {"name": "Guidance", "url": gn('("raises guidance" OR "lowers guidance" OR "profit warning") when:1d')},
            ],
            "FDA & Biotech Catalysts": [
                {"name": "FDA Press Releases", "url": "https://www.fda.gov/about-fda/contact-fda/stay-informed/rss-feeds/press-releases/rss.xml"},
                {"name": "FDA Drug Approvals", "url": gn('(FDA approval OR "FDA approves" OR PDUFA OR NDA OR BLA) when:1d')},
                {"name": "FDA Advisory Committee", "url": gn('("FDA advisory committee" OR "FDA panel" OR "adcom") when:3d')},
                {"name": "Clinical Trials", "url": gn('("Phase 3 results" OR "Phase 3 data" OR "clinical trial results") when:1d')},
                {"name": "Biotech Catalysts", "url": gn('(PDUFA OR "breakthrough therapy" OR "fast track" OR "priority review") when:1d')},
                {"name": "MedWatch Safety", "url": "https://www.fda.gov/about-fda/contact-fda/stay-informed/rss-feeds/medwatch/rss.xml"},
            ],
            "Options & Derivatives": [
                {"name": "Options Flow", "url": gn('("unusual options" OR "options activity" OR "call sweep" OR "put sweep") when:1d')},
                {"name": "VIX & Volatility", "url": gn('(VIX OR volatility OR "fear index" OR "volatility spike") when:1d')},
            ],
            "Tech & AI": [
                {"name": "TechCrunch", "url": "https://techcrunch.com/feed/"},
                {"name": "Hacker News", "url": "https://hnrss.org/frontpage"},
                {"name": "Ars Technica", "url": "https://feeds.arstechnica.com/arstechnica/technology-lab"},
                {"name": "Wired", "url": "https://www.wired.com/feed/rss"},
                {"name": "AI News", "url": gn('(OpenAI OR Anthropic OR Google AI OR "large language model" OR ChatGPT) when:1d')},
                {"name": "VentureBeat AI", "url": "https://venturebeat.com/category/ai/feed/"},
                {"name": "MIT Tech Review", "url": "https://www.technologyreview.com/feed/"},
            ],
            "Disasters & Crisis": [
                {"name": "USGS Earthquakes", "url": "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/4.5_day.atom"},
                {"name": "GDACS Alerts", "url": "https://www.gdacs.org/xml/rss.xml"},
                {"name": "ReliefWeb", "url": "https://reliefweb.int/updates/rss.xml"},
                {"name": "FAO News", "url": "https://www.fao.org/feeds/fao-newsroom-rss"},
            ],
        }

    # Alert keywords — triggers breaking news alerts
    DEFAULT_KEYWORDS: list[str] = [
        "breaking", "just in", "urgent", "flash",
        "crash", "plunge", "collapse", "surge", "rally", "soar",
        "fed", "rate cut", "rate hike", "fomc", "powell",
        "recession", "inflation", "cpi", "gdp", "unemployment",
        "tariff", "sanctions", "trade war", "embargo",
        "default", "bank run", "liquidity crisis", "black swan", "circuit breaker",
        "war", "invasion", "missile", "attack", "ceasefire",
        "halted", "delisted", "fraud", "sec", "indictment",
        "earthquake", "pandemic", "shutdown",
        "insider buying", "insider selling", "13f", "whale",
        "ipo", "acquisition", "merger", "buyout", "takeover",
        "beats estimates", "misses estimates", "profit warning",
        "upgrade", "downgrade", "price target",
        "unusual options", "short squeeze", "margin call",
    ]

    # Server
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", "8000"))
    DB_PATH: str = os.getenv("DB_PATH", str(Path(__file__).resolve().parent / "finance_monitor.db"))

    # Refresh intervals (seconds) — news-first defaults
    RSS_REFRESH_INTERVAL: int = int(os.getenv("RSS_REFRESH_INTERVAL", "120"))
    MARKET_REFRESH_INTERVAL: int = int(os.getenv("MARKET_REFRESH_INTERVAL", "120"))
    TELEGRAM_CHECK_INTERVAL: int = int(os.getenv("TELEGRAM_CHECK_INTERVAL", "15"))

    # Telegram push configuration (runtime, modifiable via API)
    PUSH_ENABLED: bool = True
    PUSH_CHANNELS: list[str] = [      # where alerts go: "telegram", "feishu"
        ch.strip().lower()
        for ch in os.getenv("PUSH_CHANNELS", "telegram").split(",")
        if ch.strip()
    ]
    PUSH_MIN_LEVEL: str = "warning"       # info | warning | critical
    PUSH_RATE_LIMIT: int = 10             # max messages per PUSH_RATE_WINDOW seconds
    PUSH_RATE_WINDOW: int = 60            # rate limit window in seconds
    PUSH_QUIET_START: str = ""            # quiet hours start (HH:MM, e.g. "23:00"), empty = disabled
    PUSH_QUIET_END: str = ""              # quiet hours end (HH:MM, e.g. "07:00")
    PUSH_MARKET_SUMMARY: bool = True      # auto-push market summary
    PUSH_MARKET_CRON: str = "09:30,16:00" # times to auto-push market summary (HH:MM, comma-separated)
    PUSH_DAILY_BRIEF: bool = False        # auto-push daily AI brief
    PUSH_DAILY_BRIEF_CRON: str = "08:00"  # time to auto-push daily brief


settings = Settings()
