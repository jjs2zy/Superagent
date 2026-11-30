export interface NewsItem {
  id: string;
  title: string;
  summary: string;
  url: string;
  source: string;
  category: string;
  published: string;
  origin: "rss" | "telegram" | "system";
  alert_level: "info" | "warning" | "critical";
  keywords_matched: string[];
  ai_summary: string;
}

export interface MarketQuote {
  symbol: string;
  name: string;
  price: number;
  change: number;
  change_pct: number;
  volume: number;
  market_cap: number;
  updated: string;
  category: string;
  sparkline: number[];
}

export interface TelegramMessage {
  id: number;
  channel: string;
  text: string;
  date: string;
  media_type: string;
  url: string;
  alert_level: "info" | "warning" | "critical";
  keywords_matched: string[];
}

export interface AlertRule {
  id: string;
  keywords: string[];
  sources: string[];
  level: "info" | "warning" | "critical";
  notify_telegram: boolean;
  active: boolean;
}

export interface WorldBrief {
  content: string;
  generated_at: string;
  headlines_used: number;
  model: string;
}

export interface DashboardStats {
  total_news: number;
  total_telegram: number;
  active_alerts: number;
  markets_tracked: number;
  feeds_active: number;
  telegram_monitor: boolean;
  last_update: string;
}

export interface WSMessage {
  type: string;
  data: unknown;
  timestamp: string;
}
