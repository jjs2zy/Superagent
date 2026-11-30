from __future__ import annotations
from datetime import datetime
from enum import Enum
from pydantic import BaseModel, Field


class MessageSource(str, Enum):
    RSS = "rss"
    TELEGRAM = "telegram"
    SYSTEM = "system"
    JIN10 = "jin10"
    XUANGUBAO = "xuangubao"


class AlertLevel(str, Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class NewsItem(BaseModel):
    id: str
    title: str
    summary: str = ""
    url: str = ""
    source: str = ""
    category: str = ""
    published: datetime = Field(default_factory=datetime.utcnow)
    origin: MessageSource = MessageSource.RSS
    alert_level: AlertLevel = AlertLevel.INFO
    keywords_matched: list[str] = []
    ai_summary: str = ""


class MarketQuote(BaseModel):
    symbol: str
    name: str = ""
    price: float = 0.0
    change: float = 0.0
    change_pct: float = 0.0
    volume: float = 0.0
    market_cap: float = 0.0
    updated: datetime = Field(default_factory=datetime.utcnow)
    category: str = ""
    sparkline: list[float] = []


class TelegramMessage(BaseModel):
    id: int
    channel: str
    text: str
    date: datetime
    media_type: str = ""
    url: str = ""
    alert_level: AlertLevel = AlertLevel.INFO
    keywords_matched: list[str] = []


class AlertRule(BaseModel):
    id: str = ""
    keywords: list[str] = []
    sources: list[str] = []
    level: AlertLevel = AlertLevel.WARNING
    notify_telegram: bool = True
    active: bool = True


class WorldBrief(BaseModel):
    content: str
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    headlines_used: int = 0
    model: str = ""


class WSMessage(BaseModel):
    type: str
    data: dict | list | str
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class DashboardStats(BaseModel):
    total_news: int = 0
    total_telegram: int = 0
    active_alerts: int = 0
    markets_tracked: int = 0
    feeds_active: int = 0
    last_update: datetime = Field(default_factory=datetime.utcnow)
