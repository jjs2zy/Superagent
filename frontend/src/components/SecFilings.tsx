import { useState } from "react";
import { FileText, Users, Building2, ExternalLink } from "lucide-react";
import { useLocale } from "../i18n";

interface Filing {
  title: string;
  link: string;
  summary: string;
  filing_date: string;
  form_type: string;
  type: string;
}

interface SecData {
  insider_trading: Filing[];
  material_events: Filing[];
  institutional: Filing[];
}

type Tab = "material_events" | "insider_trading" | "institutional";

const TABS: { key: Tab; icon: typeof FileText }[] = [
  { key: "material_events", icon: FileText },
  { key: "insider_trading", icon: Users },
  { key: "institutional", icon: Building2 },
];

export default function SecFilings({ data }: { data: SecData | null }) {
  const [tab, setTab] = useState<Tab>("material_events");
  const { t } = useLocale();

  if (!data) return null;

  const filings = data[tab] || [];

  return (
    <div className="panel">
      <div className="panel-header">
        <div className="panel-title">
          <FileText size={16} />
          {t("sec.title")}
          <span className="panel-badge">{filings.length}</span>
        </div>
      </div>
      <div style={{ padding: "0 12px 8px", display: "flex", gap: 4 }}>
        {TABS.map(({ key, icon: Icon }) => (
          <button
            key={key}
            className={`category-tab ${tab === key ? "active" : ""}`}
            onClick={() => setTab(key)}
            style={{ padding: "4px 10px", fontSize: 11 }}
          >
            <Icon size={11} style={{ marginRight: 3 }} />
            {t(`sec.${key}`)}
          </button>
        ))}
      </div>
      <div className="panel-body" style={{ maxHeight: 350, overflowY: "auto" }}>
        {filings.length === 0 ? (
          <div className="empty-state" style={{ padding: 20 }}>
            <FileText />
            <p>{t("sec.no_data")}</p>
          </div>
        ) : (
          filings.map((f, i) => (
            <div key={i} className="news-item" style={{ padding: "8px 0", borderBottom: "1px solid var(--border)" }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 8 }}>
                <div style={{ flex: 1, minWidth: 0 }}>
                  <a
                    href={f.link}
                    target="_blank"
                    rel="noopener noreferrer"
                    style={{ color: "var(--text-primary)", textDecoration: "none", fontSize: 12, fontWeight: 500, lineHeight: 1.4, display: "block" }}
                  >
                    {f.title}
                    <ExternalLink size={10} style={{ marginLeft: 4, opacity: 0.5, verticalAlign: "middle" }} />
                  </a>
                  {f.summary && (
                    <div style={{ fontSize: 11, color: "var(--text-muted)", marginTop: 3, lineHeight: 1.4 }}>
                      {f.summary.slice(0, 150)}{f.summary.length > 150 ? "..." : ""}
                    </div>
                  )}
                </div>
                <div style={{ fontSize: 10, color: "var(--text-muted)", whiteSpace: "nowrap", flexShrink: 0 }}>
                  <span style={{
                    padding: "2px 5px", borderRadius: 3, fontSize: 10, fontWeight: 600,
                    background: f.form_type === "8-K" ? "rgba(245,158,11,0.15)" : f.form_type === "4" ? "rgba(59,130,246,0.15)" : "rgba(139,92,246,0.15)",
                    color: f.form_type === "8-K" ? "var(--accent-yellow)" : f.form_type === "4" ? "var(--accent-blue)" : "var(--accent-purple)",
                  }}>
                    {f.form_type}
                  </span>
                  {f.filing_date && (
                    <div style={{ marginTop: 4, fontSize: 10 }}>
                      {new Date(f.filing_date).toLocaleDateString()}
                    </div>
                  )}
                </div>
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
