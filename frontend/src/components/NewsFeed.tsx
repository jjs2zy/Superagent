import { useState, useMemo } from "react";
import { Newspaper, ExternalLink } from "lucide-react";
import { useLocale } from "../i18n";
import type { NewsItem } from "../types";

interface Props {
  items: NewsItem[];
}

function timeAgo(dateStr: string): string {
  const diff = Math.floor((Date.now() - new Date(dateStr).getTime()) / 1000);
  if (diff < 60) return `${diff}s`;
  if (diff < 3600) return `${Math.floor(diff / 60)}m`;
  if (diff < 86400) return `${Math.floor(diff / 3600)}h`;
  return `${Math.floor(diff / 86400)}d`;
}

function stripHtml(html: string): string {
  const doc = new DOMParser().parseFromString(html, "text/html");
  return doc.body.textContent || "";
}

function parseKeywords(raw: unknown): string[] {
  if (Array.isArray(raw)) return raw;
  if (typeof raw === "string" && raw) try { return JSON.parse(raw); } catch { return []; }
  return [];
}

type LevelFilter = "all" | "warning" | "critical";

export default function NewsFeed({ items }: Props) {
  const { t } = useLocale();
  const [selectedCategory, setSelectedCategory] = useState(t("news.all"));
  const [searchQuery, setSearchQuery] = useState("");
  const [levelFilter, setLevelFilter] = useState<LevelFilter>("all");

  const categories = useMemo(() => {
    const cats = new Set(items.map((i) => i.category).filter(Boolean));
    return [t("news.all"), ...Array.from(cats)];
  }, [items, t]);

  const filtered = useMemo(() => {
    let result = items;
    if (selectedCategory !== t("news.all")) {
      result = result.filter((i) => i.category === selectedCategory);
    }
    if (levelFilter === "warning") {
      result = result.filter((i) => i.alert_level === "warning" || i.alert_level === "critical");
    } else if (levelFilter === "critical") {
      result = result.filter((i) => i.alert_level === "critical");
    }
    if (searchQuery) {
      const q = searchQuery.toLowerCase();
      result = result.filter((i) =>
        i.title.toLowerCase().includes(q) || i.summary.toLowerCase().includes(q) || i.source.toLowerCase().includes(q)
      );
    }
    return [...result].sort((a, b) => new Date(b.published).getTime() - new Date(a.published).getTime());
  }, [items, selectedCategory, levelFilter, searchQuery, t]);

  const warningCount = items.filter((i) => i.alert_level === "warning" || i.alert_level === "critical").length;
  const criticalCount = items.filter((i) => i.alert_level === "critical").length;

  return (
    <div className="panel" style={{ minHeight: 400, maxHeight: 700 }}>
      <div className="panel-header">
        <div className="panel-title">
          <Newspaper size={16} />
          {t("news.title")}
          <span className="panel-badge" style={{ background: "rgba(16,185,129,0.15)", color: "var(--accent-green)" }}>{items.length}</span>
        </div>
        <input type="text" placeholder={t("news.search")} value={searchQuery} onChange={(e) => setSearchQuery(e.target.value)}
          style={{ background: "var(--bg-secondary)", border: "1px solid var(--border)", borderRadius: 6, padding: "4px 10px", color: "var(--text-primary)", fontSize: 12, outline: "none", width: 160 }}
        />
      </div>
      <div className="category-tabs">
        {categories.map((cat) => (
          <button key={cat} className={`category-tab ${selectedCategory === cat ? "active" : ""}`} onClick={() => setSelectedCategory(cat)}>
            {cat}
          </button>
        ))}
      </div>
      <div className="level-filter-tabs">
        <button className={`level-tab ${levelFilter === "all" ? "active" : ""}`} onClick={() => setLevelFilter("all")}>
          {t("filter.all")} <span className="level-count">{items.length}</span>
        </button>
        <button className={`level-tab level-tab-warning ${levelFilter === "warning" ? "active" : ""}`} onClick={() => setLevelFilter("warning")}>
          {t("filter.warning")} {warningCount > 0 && <span className="level-count warning">{warningCount}</span>}
        </button>
        <button className={`level-tab level-tab-critical ${levelFilter === "critical" ? "active" : ""}`} onClick={() => setLevelFilter("critical")}>
          {t("filter.critical")} {criticalCount > 0 && <span className="level-count critical">{criticalCount}</span>}
        </button>
      </div>
      <div className="panel-body">
        {filtered.length === 0 ? (
          <div className="empty-state"><Newspaper /><p>{t("news.no_items")}</p></div>
        ) : (
          filtered.slice(0, 100).map((item) => {
            const kws = parseKeywords(item.keywords_matched);
            return (
              <div key={item.id} className="news-item">
                <div className="news-item-header">
                  <span className="news-source">{item.source}</span>
                  <span className="news-time">{timeAgo(item.published)}</span>
                  {item.alert_level !== "info" && <span className={`alert-badge ${item.alert_level}`}>{item.alert_level.toUpperCase()}</span>}
                </div>
                <div className="news-title">
                  {item.url ? (
                    <a href={item.url} target="_blank" rel="noopener noreferrer">{item.title}<ExternalLink size={11} style={{ marginLeft: 4, opacity: 0.5 }} /></a>
                  ) : item.title}
                </div>
                {item.summary && <div className="news-summary">{stripHtml(item.summary)}</div>}
                {kws.length > 0 && (
                  <div className="news-keywords">{kws.map((kw: string) => <span key={kw} className="keyword-tag">{kw}</span>)}</div>
                )}
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}
