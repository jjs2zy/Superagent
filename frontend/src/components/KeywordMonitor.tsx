import { useState, useEffect, useMemo } from "react";
import { Search, Tag } from "lucide-react";
import { useLocale } from "../i18n";
import type { NewsItem } from "../types";

interface Props { news: NewsItem[]; }

export default function KeywordMonitor({ news }: Props) {
  const [keywords, setKeywords] = useState<string[]>([]);
  const { t } = useLocale();

  useEffect(() => {
    fetch("/api/config/keywords").then((r) => r.json()).then((d) => setKeywords(d.keywords || [])).catch(() => {});
  }, []);

  const keywordCounts = useMemo(() => {
    const counts: Record<string, number> = {};
    for (const kw of keywords) counts[kw] = 0;
    for (const item of news) {
      const text = `${item.title} ${item.summary}`.toLowerCase();
      for (const kw of keywords) if (text.includes(kw.toLowerCase())) counts[kw] = (counts[kw] || 0) + 1;
    }
    return Object.entries(counts).sort((a, b) => b[1] - a[1]).filter(([, c]) => c > 0);
  }, [news, keywords]);

  return (
    <div className="panel" style={{ minHeight: 200 }}>
      <div className="panel-header">
        <div className="panel-title"><Search size={16} />{t("keywords.title")}</div>
        <span style={{ fontSize: 12, color: "var(--text-muted)" }}>{keywords.length} {t("keywords.tracked")}</span>
      </div>
      <div className="panel-body" style={{ padding: 12 }}>
        {keywordCounts.length === 0 ? (
          <div className="empty-state"><Tag /><p>{t("keywords.no_matches")}</p></div>
        ) : (
          <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
            {keywordCounts.map(([kw, count]) => (
              <div key={kw} style={{
                display: "flex", alignItems: "center", gap: 6, padding: "6px 12px",
                background: count > 5 ? "rgba(239,68,68,0.15)" : count > 2 ? "rgba(245,158,11,0.15)" : "rgba(59,130,246,0.1)",
                borderRadius: 6, fontSize: 13, fontWeight: 500,
                color: count > 5 ? "var(--accent-red)" : count > 2 ? "var(--accent-yellow)" : "var(--accent-blue)",
              }}>
                <Tag size={12} />{kw}
                <span style={{ background: "rgba(255,255,255,0.1)", padding: "1px 6px", borderRadius: 10, fontSize: 11 }}>{count}</span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
