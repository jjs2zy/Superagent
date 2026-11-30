import { useMemo, useState } from "react";
import { Zap, ChevronDown, ChevronUp, ExternalLink } from "lucide-react";
import { useLocale } from "../i18n";
import type { NewsItem, TelegramMessage } from "../types";

interface Props {
  news: NewsItem[];
  telegramMessages: TelegramMessage[];
}

interface BreakingItem {
  id: string;
  text: string;
  source: string;
  time: string;
  url: string;
  origin: "rss" | "telegram";
  level: "warning" | "critical";
}

function timeAgo(dateStr: string, suffix: string): string {
  const diff = Math.floor((Date.now() - new Date(dateStr).getTime()) / 1000);
  if (diff < 60) return `${diff}s ${suffix}`;
  if (diff < 3600) return `${Math.floor(diff / 60)}m ${suffix}`;
  if (diff < 86400) return `${Math.floor(diff / 3600)}h ${suffix}`;
  return `${Math.floor(diff / 86400)}d ${suffix}`;
}

export default function BreakingNews({ news, telegramMessages }: Props) {
  const [expanded, setExpanded] = useState(false);
  const { t } = useLocale();

  const breakingItems = useMemo<BreakingItem[]>(() => {
    const items: BreakingItem[] = [];
    for (const n of news) {
      if (n.alert_level === "warning" || n.alert_level === "critical") {
        items.push({ id: n.id, text: n.title, source: n.source, time: n.published, url: n.url, origin: "rss", level: n.alert_level });
      }
    }
    for (const m of telegramMessages) {
      if (m.alert_level === "warning" || m.alert_level === "critical") {
        items.push({ id: String(m.id), text: m.text.length > 200 ? m.text.slice(0, 200) + "..." : m.text, source: m.channel || "Telegram", time: m.date, url: "", origin: "telegram", level: m.alert_level });
      }
    }
    items.sort((a, b) => new Date(b.time).getTime() - new Date(a.time).getTime());
    return items;
  }, [news, telegramMessages]);

  if (breakingItems.length === 0) return null;

  const visible = expanded ? breakingItems : breakingItems.slice(0, 3);
  const criticalCount = breakingItems.filter((i) => i.level === "critical").length;

  return (
    <div
      className="panel panel-full-width"
      style={{
        border: criticalCount > 0 ? "1px solid var(--accent-red)" : "1px solid var(--accent-yellow)",
        background: criticalCount > 0
          ? "linear-gradient(135deg, rgba(239,68,68,0.08), var(--bg-card))"
          : "linear-gradient(135deg, rgba(245,158,11,0.06), var(--bg-card))",
      }}
    >
      <div className="panel-header">
        <div className="panel-title">
          <Zap size={16} style={{ color: criticalCount > 0 ? "var(--accent-red)" : "var(--accent-yellow)", animation: "pulse 2s infinite" }} />
          {t("breaking.title")}
          <span className="panel-badge" style={{
            background: criticalCount > 0 ? "rgba(239,68,68,0.2)" : "rgba(245,158,11,0.2)",
            color: criticalCount > 0 ? "var(--accent-red)" : "var(--accent-yellow)",
          }}>{breakingItems.length}</span>
        </div>
        {breakingItems.length > 3 && (
          <button className="btn btn-sm" onClick={() => setExpanded(!expanded)}>
            {expanded ? <ChevronUp size={12} /> : <ChevronDown size={12} />}
            {expanded ? t("breaking.collapse") : `${t("breaking.show_all")} (${breakingItems.length})`}
          </button>
        )}
      </div>
      <div className="panel-body" style={{ padding: 0 }}>
        {visible.map((item) => (
          <div key={item.id} style={{ display: "flex", alignItems: "flex-start", gap: 10, padding: "10px 14px", borderBottom: "1px solid var(--border)" }}>
            <span style={{ flexShrink: 0, marginTop: 2, width: 6, height: 6, borderRadius: "50%", background: item.level === "critical" ? "var(--accent-red)" : "var(--accent-yellow)", boxShadow: item.level === "critical" ? "0 0 6px var(--accent-red)" : "0 0 4px var(--accent-yellow)" }} />
            <div style={{ flex: 1, minWidth: 0 }}>
              <div style={{ fontSize: 13, fontWeight: 500, lineHeight: 1.4 }}>
                {item.url ? (
                  <a href={item.url} target="_blank" rel="noopener noreferrer" style={{ color: "var(--text-primary)" }}>
                    {item.text}<ExternalLink size={10} style={{ marginLeft: 4, opacity: 0.4 }} />
                  </a>
                ) : item.text}
              </div>
              <div style={{ display: "flex", gap: 8, marginTop: 3, fontSize: 11, color: "var(--text-muted)" }}>
                <span style={{ color: item.origin === "telegram" ? "var(--accent-cyan)" : "var(--accent-blue)" }}>{item.source}</span>
                <span>{timeAgo(item.time, t("breaking.ago"))}</span>
                <span className={`alert-badge ${item.level}`} style={{ padding: "0 4px" }}>{item.level}</span>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
