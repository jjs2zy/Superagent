# Finance Monitor

Real-time financial intelligence dashboard with Telegram integration — AI-powered news aggregation, market tracking, and alerting.

Inspired by [World Monitor](https://github.com/koala73/worldmonitor).

## Screenshots

### Breaking News & Telegram Intelligence
![Breaking News & Telegram](screenshots/dashboard-top.png)

### News Aggregation
![News Feed](screenshots/dashboard-part2.png)

### Market Overview
![Market Overview](screenshots/dashboard-part3.png)

### Market Data & Events Panel
![Market & Events](screenshots/dashboard-part4.png)

### SEC Filings & Economic Calendar
![SEC & Calendar](screenshots/dashboard-part5.png)

### AI Intelligence Brief
![AI Brief](screenshots/dashboard-part6.png)

## Features

### Real-time News & Alerts
- 115+ curated RSS feeds across 18 categories (Global Markets, SEC & Insider Trading, Earnings, FDA & Biotech, Crypto, Commodities, etc.)
- Breaking news banner with keyword-based alert detection
- Severity classification: info / warning / critical

### Market Data
- Real-time quotes for 34+ instruments: indices, A-shares, US stocks, ETFs, crypto, forex, commodities
- 7 free data sources: CoinGecko, Binance, Finnhub, Alpha Vantage, Twelve Data, Tushare, Tiingo (+ yfinance fallback)
- Interactive K-line candlestick charts (click any symbol)
- One-click push market snapshots to Telegram

### Telegram Integration
- **Receive**: Monitor 16+ Telegram channels in real-time (OSINT, financial news, crypto whale alerts, trading signals)
- **Send**: Push alerts, market snapshots, and AI briefs to any Telegram chat/group
- Web-based Telegram login (no terminal needed)
- Keyword-based auto-alerting to Telegram

### AI Intelligence Brief
- Multi-dimensional analysis: news + market data + Fear & Greed Index + SEC filings + economic calendar + Telegram intelligence
- Configurable model (GPT-4o, DeepSeek, Ollama, Groq, OpenRouter, etc.)
- Chinese/English language selection
- One-click generation and Telegram distribution with visual Fear & Greed gauge

### SEC & Regulatory Monitoring
- Real-time SEC EDGAR filings: 8-K (material events), Form 4 (insider trading), 13F (institutional holdings)
- Free, no API key required, refreshes every 3 minutes

### Economic Calendar
- Finnhub-powered: economic events, earnings calendar, IPO calendar
- FDA Advisory Committee meetings & drug approval tracking
- FDA official RSS fallback (no key needed)

### Global Events & Signals
- Fear & Greed Index with trend tracking
- GDELT global news trends & geopolitical events
- USGS earthquakes (M4.5+), GDACS disaster alerts
- NASA EONET natural events, Cloudflare internet outages

### Alert System
- Custom keyword alert rules with severity levels
- Auto-push critical alerts to Telegram
- Real-time keyword frequency monitoring
- Rate limiting & quiet hours configuration

### Internationalization
- Full Chinese (中文) and English UI
- Language switcher in header

## Quick Start

### Prerequisites
- Python 3.11+
- Node.js 20+
- Telegram Bot Token (from [@BotFather](https://t.me/BotFather))
- Telegram phone number (for channel monitoring)
- OpenAI-compatible API key (optional, for AI briefs)

### Setup

```bash
# 1. Clone and enter directory
cd finance_monitor

# 2. Copy environment config
cp .env.example .env
# Edit .env with your credentials

# 3. One-command startup
chmod +x start.sh
./start.sh
```

Or manually:

```bash
# Backend
python3 -m venv venv
source venv/bin/activate
pip install -r backend/requirements.txt
cd backend && python main.py

# Frontend (new terminal)
cd frontend
npm install
npm run dev
```

### Access
- **Dashboard**: http://localhost:5173
- **API**: http://localhost:8000/docs (Swagger UI)

## Configuration

Edit `.env` to configure:

| Variable | Description |
|----------|-------------|
| `TELEGRAM_BOT_TOKEN` | Bot token from @BotFather |
| `TELEGRAM_CHAT_ID` | Target chat/group for alerts (negative for groups) |
| `TELEGRAM_PHONE` | Phone number for Telegram client |
| `TELEGRAM_CHANNELS` | Comma-separated channel usernames to monitor |
| `OPENAI_API_KEY` | OpenAI-compatible API key for AI briefs |
| `OPENAI_BASE_URL` | LLM endpoint (default: OpenAI) |
| `OPENAI_MODEL` | Model name (default: gpt-4o-mini) |
| `BRIEF_LANGUAGE` | AI brief language: `zh` or `en` (default: zh) |
| `FINNHUB_API_KEY` | Finnhub free tier (economic calendar, earnings, FDA) |
| `MARKET_SYMBOLS` | Comma-separated Yahoo Finance symbols |
| `RSS_REFRESH_INTERVAL` | Seconds between full RSS fetches (default: 120) |
| `MARKET_REFRESH_INTERVAL` | Seconds between market updates (default: 60) |

## Architecture

```
┌─────────────┐     WebSocket      ┌──────────────────┐
│   React UI  │ ◄════════════════► │  FastAPI Backend  │
│ (Vite + TS) │     REST API       │                  │
└─────────────┘                    └────────┬─────────┘
                                            │
          ┌──────────┬──────────┬───────────┼───────────┬──────────┐
          │          │          │           │           │          │
    ┌─────┴────┐ ┌───┴───┐ ┌───┴────┐ ┌───┴────┐ ┌───┴────┐ ┌───┴────┐
    │ 115+ RSS │ │  TG   │ │ Market │ │  SEC   │ │Calendar│ │ Events │
    │  Feeds   │ │Bot +  │ │7 APIs +│ │ EDGAR  │ │Finnhub │ │ GDELT  │
    │          │ │Client │ │yfinance│ │  EFTS  │ │  FDA   │ │USGS etc│
    └──────────┘ └───────┘ └────────┘ └────────┘ └────────┘ └────────┘
                     │
               ┌─────┴──────┐
               │ OpenAI/LLM │
               │ AI Analysis│
               └────────────┘
```

## Data Sources

| Source | Type | Key Required | Refresh |
|--------|------|:---:|---------|
| RSS Feeds (115+) | News | No | 60-120s |
| Telegram Channels | Intelligence | Phone | 15s |
| CoinGecko | Crypto | No | 60s |
| Binance | Crypto | No | 60s |
| yfinance | Stocks/Forex/Commodities | No | 60s |
| Finnhub | Stocks/Calendar/FDA | Free key | 120s |
| Alpha Vantage | Forex | Free key | 120s |
| Twelve Data | Indices/Forex | Free key | 120s |
| Tushare | A-shares/HK | Free key | 120s |
| Tiingo | US Stocks/Crypto | Free key | 120s |
| SEC EDGAR | Filings | No | 180s |
| GDELT | Global Events | No | 300s |
| USGS | Earthquakes | No | 300s |
| Alternative.me | Fear & Greed | No | 300s |
| NASA EONET | Natural Events | No | 300s |
| FDA RSS | Drug Approvals | No | 600s |

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/news` | Get news items |
| GET | `/api/markets` | Get market quotes |
| GET | `/api/kline/{symbol}` | Get K-line OHLCV data |
| POST | `/api/markets/refresh` | Force market refresh |
| GET | `/api/telegram` | Get Telegram messages |
| POST | `/api/telegram/send` | Send message to Telegram |
| POST | `/api/telegram/send-brief` | Push AI brief to Telegram |
| POST | `/api/telegram/send-market` | Push market snapshot to Telegram |
| GET | `/api/brief` | Get latest AI brief |
| POST | `/api/brief/generate` | Generate new AI brief |
| GET | `/api/sec` | Get SEC EDGAR filings |
| GET | `/api/calendar` | Get economic/earnings/FDA calendar |
| GET | `/api/events` | Get global events data |
| GET | `/api/alerts` | Get alert rules |
| POST | `/api/alerts` | Create alert rule |
| DELETE | `/api/alerts/{id}` | Delete alert rule |
| GET | `/api/config/llm` | Get LLM configuration |
| POST | `/api/config/llm` | Update LLM configuration |
| GET | `/api/config/push` | Get push notification settings |
| POST | `/api/config/push` | Update push settings |
| GET | `/api/stats` | Get dashboard stats |
| WS | `/ws` | WebSocket for real-time updates |

## Tech Stack

- **Backend**: Python, FastAPI, WebSocket, APScheduler, aiosqlite
- **Frontend**: React 19, TypeScript, Vite, Lucide Icons
- **Database**: SQLite with async access
- **Data**: yfinance, CoinGecko, Binance, Finnhub, SEC EDGAR EFTS, GDELT, feedparser
- **Telegram**: python-telegram-bot (bot API), Telethon (MTProto client)
- **AI**: OpenAI-compatible API (GPT-4o, DeepSeek, Ollama, Groq, etc.)
- **i18n**: Custom React Context with Chinese/English support

## Feishu (飞书) Push

Besides Telegram, Finance Monitor can push keyword alerts, market snapshots and AI briefs to Feishu through a self-built bot app.

### 1. Create the bot
1. Create a self-built app in the [Feishu Open Platform](https://open.feishu.cn/app).
2. Add the **机器人 (Bot)** capability, publish and release the app version, then add the bot to the group where you want alerts (or DM the bot).
3. Grant permissions & scopes:
   - `im:message:send_as_bot` — required for sending pushes
   - `im:message` + `im:chat:readonly` — optional, lets the bot reply to commands
4. *Optional* — Events & callbacks: subscribe `im.message.receive_v1` over the **long connection (长连接)**, then the bot answers `status` / `push` messages.

### 2. Configure
Set in `.env` (or the Settings page → Push Channels → 飞书):

```bash
FEISHU_APP_ID=cli_xxxxxxxxxxxx
FEISHU_APP_SECRET=xxxxxxxxxxxxxxxx
# Group chat: add the bot to the chat, then copy its chat_id (oc_...)
# Direct message: FEISHU_CHAT_ID=user:<your open_id>
FEISHU_CHAT_ID=oc_xxxxxxxxxxxxxxxx
PUSH_CHANNELS=telegram,feishu   # or just feishu
```

### 3. Verify
Click **发送测试消息** in the settings panel, or call the API:

```bash
curl -X POST http://localhost:8000/api/feishu/test
```

New endpoints: `GET/POST /api/config/push` (`channels`), `POST /api/config/feishu`,
`POST /api/feishu/test`, `GET/POST /api/push/send|send-brief|send-market`.
Scheduled pushes honour `PUSH_MARKET_CRON` (default `09:30,16:00`) and `PUSH_DAILY_BRIEF_CRON`.
