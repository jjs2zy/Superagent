import { useEffect, useState } from "react";
import { Wifi, WifiOff, BarChart3, Newspaper, MessageCircle, Bell, Rss, Send } from "lucide-react";
import { useLocale } from "../i18n";
import { api } from "../services/api";

interface Props {
  connected: boolean;
  newsCount: number;
  marketCount: number;
  telegramCount: number;
  alertCount: number;
}

export default function StatusBar({ connected, newsCount, marketCount, telegramCount, alertCount }: Props) {
  const [dbStats, setDbStats] = useState<{ total_news: number; total_telegram: number; feeds_active: number; push_channels?: string[] } | null>(null);
  const { t } = useLocale();

  useEffect(() => {
    const load = async () => {
      try {
        const data = await api.getStats() as { total_news: number; total_telegram: number; feeds_active: number; push_channels?: string[] };
        setDbStats(data);
      } catch {}
    };
    load();
    const interval = setInterval(load, 30000);
    return () => clearInterval(interval);
  }, []);

  return (
    <footer className="status-bar">
      <div className="status-bar-left">
        <span><BarChart3 size={13} /> {marketCount} {t("header.markets")}</span>
        <span><Newspaper size={13} /> {newsCount || dbStats?.total_news || 0} {t("header.news")}</span>
        <span><MessageCircle size={13} /> {telegramCount || dbStats?.total_telegram || 0} {t("header.tg")}</span>
        <span><Bell size={13} /> {alertCount} {t("header.alerts")}</span>
        <span><Rss size={13} /> {dbStats?.feeds_active || 0} Feeds</span>
        {!!dbStats?.push_channels?.length && (
          <span><Send size={13} /> {dbStats.push_channels.map((c) => (c === "feishu" ? "飞书" : "TG")).join(" + ")}</span>
        )}
      </div>
      <div className="status-bar-right">
        <span className={`status-dot ${connected ? "connected" : "disconnected"}`} />
        {connected ? <Wifi size={13} /> : <WifiOff size={13} />}
        {connected ? t("header.live") : t("header.offline")}
      </div>
    </footer>
  );
}
