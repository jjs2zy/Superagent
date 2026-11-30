import { useState } from "react";
import { TrendingUp, RefreshCw, Send } from "lucide-react";
import { useLocale } from "../i18n";
import type { MarketQuote } from "../types";
import { api } from "../services/api";
import KlineChart from "./KlineChart";

interface Props { quotes: MarketQuote[]; }

function Sparkline({ data, positive }: { data: number[]; positive: boolean }) {
  if (!data.length) return null;
  const min = Math.min(...data); const max = Math.max(...data);
  const range = max - min || 1; const w = 80; const h = 24;
  const points = data.map((v, i) => `${(i / (data.length - 1)) * w},${h - ((v - min) / range) * h}`).join(" ");
  return <svg className="sparkline" viewBox={`0 0 ${w} ${h}`} preserveAspectRatio="none"><polyline points={points} style={{ stroke: positive ? "var(--accent-green)" : "var(--accent-red)" }} /></svg>;
}

const CAT_KEYS = ["all", "cn_index", "indices", "us_stock", "etf", "crypto", "forex", "commodities"] as const;
const CAT_I18N: Record<string, string> = {
  all: "market.all", cn_index: "market.cn_index", indices: "market.indices",
  us_stock: "market.us_stock", etf: "market.etf", crypto: "market.crypto",
  forex: "market.forex", commodities: "market.commodities",
};

export default function MarketOverview({ quotes }: Props) {
  const [category, setCategory] = useState("all");
  const [refreshing, setRefreshing] = useState(false);
  const [selectedQuote, setSelectedQuote] = useState<MarketQuote | null>(null);
  const { t } = useLocale();

  const filtered = category === "all" ? quotes : quotes.filter((q) => q.category === category);

  return (
    <>
      <div className="panel panel-full-width">
        <div className="panel-header">
          <div className="panel-title">
            <TrendingUp size={16} />{t("market.title")}
            <span className="panel-badge" style={{ background: "rgba(59,130,246,0.15)", color: "var(--accent-blue)" }}>{quotes.length} {t("market.quotes")}</span>
          </div>
          <div style={{ display: "flex", gap: 4 }}>
            <button className="btn btn-sm" onClick={async () => { setRefreshing(true); try { await api.refreshMarkets(); } finally { setTimeout(() => setRefreshing(false), 1000); } }}>
              <RefreshCw size={12} className={refreshing ? "spinning" : ""} /> {t("market.refresh")}
            </button>
            <button className="btn btn-sm" onClick={() => api.sendMarketPush().catch(() => {})}><Send size={12} /> {t("market.push_tg")}</button>
          </div>
        </div>
        <div className="category-tabs">
          {CAT_KEYS.map((cat) => (
            <button key={cat} className={`category-tab ${category === cat ? "active" : ""}`} onClick={() => setCategory(cat)}>
              {t(CAT_I18N[cat] as keyof typeof import("../i18n/en").default)}
            </button>
          ))}
        </div>
        <div className="market-grid">
          {filtered.map((q) => (
            <div key={q.symbol} className="market-card" onClick={() => setSelectedQuote(q)}
              style={{ cursor: "pointer" }}>
              <div className="market-card-header">
                <span className="market-name">{q.name}</span>
                <span className={`market-category ${q.category}`}>{q.category}</span>
              </div>
              <div className="market-price">{q.price >= 1 ? q.price.toLocaleString(undefined, { maximumFractionDigits: 2 }) : q.price.toFixed(4)}</div>
              <div className={`market-change ${q.change >= 0 ? "positive" : "negative"}`}>
                {q.change >= 0 ? "+" : ""}{q.change.toFixed(2)} ({q.change_pct >= 0 ? "+" : ""}{q.change_pct.toFixed(2)}%)
              </div>
              <Sparkline data={q.sparkline} positive={q.change >= 0} />
            </div>
          ))}
          {filtered.length === 0 && <div className="empty-state" style={{ gridColumn: "1 / -1" }}><TrendingUp /><p>{t("market.loading")}</p></div>}
        </div>
      </div>

      {selectedQuote && (
        <KlineChart
          symbol={selectedQuote.symbol}
          name={selectedQuote.name}
          onClose={() => setSelectedQuote(null)}
        />
      )}
    </>
  );
}
