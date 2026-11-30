import { useState } from "react";
import { Calendar, TrendingUp, Rocket, Newspaper, Pill, ExternalLink, Syringe } from "lucide-react";
import { useLocale } from "../i18n";

interface EconomicEvent {
  event: string;
  country: string;
  date: string;
  impact: string;
  actual: number | null;
  estimate: number | null;
  previous: number | null;
  unit: string;
  type: string;
}

interface EarningsEvent {
  symbol: string;
  date: string;
  hour: string;
  eps_estimate: number | null;
  eps_actual: number | null;
  revenue_estimate: number | null;
  revenue_actual: number | null;
  type: string;
}

interface IpoEvent {
  name: string;
  symbol: string;
  date: string;
  exchange: string;
  price_range: string;
  shares: number | null;
  type: string;
}

interface FdaEvent {
  event: string;
  date: string;
  to_date: string;
  url: string;
  type: string;
}

interface PdufaEvent {
  ticker: string;
  drug: string;
  indication: string;
  therapeutic_area: string;
  date: string;
  odin_score: number | null;
  tier: string;
  type: string;
}

interface CalendarData {
  economic_calendar: EconomicEvent[];
  earnings: EarningsEvent[];
  ipo: IpoEvent[];
  fda: FdaEvent[];
  pdufa: PdufaEvent[];
  market_news: unknown[];
}

type Tab = "economic_calendar" | "earnings" | "ipo" | "fda" | "pdufa";

const IMPACT_COLOR: Record<string, { bg: string; color: string }> = {
  high: { bg: "rgba(239,68,68,0.15)", color: "var(--accent-red)" },
  medium: { bg: "rgba(245,158,11,0.15)", color: "var(--accent-yellow)" },
  low: { bg: "rgba(59,130,246,0.12)", color: "var(--accent-blue)" },
};

const TIER_COLORS: Record<string, { color: string; bg: string }> = {
  TIER_1: { color: "#22c55e", bg: "rgba(34,197,94,0.12)" },
  TIER_2: { color: "#eab308", bg: "rgba(234,179,8,0.12)" },
  TIER_3: { color: "#f97316", bg: "rgba(249,115,22,0.12)" },
  TIER_4: { color: "#ef4444", bg: "rgba(239,68,68,0.12)" },
};

function scoreColor(score: number | null): string {
  if (score == null) return "var(--text-muted)";
  if (score >= 85) return "#22c55e";
  if (score >= 60) return "#eab308";
  if (score >= 40) return "#f97316";
  return "#ef4444";
}

export default function EconomicCalendar({ data }: { data: CalendarData | null }) {
  const [tab, setTab] = useState<Tab>("pdufa");
  const { t } = useLocale();

  if (!data) return null;

  const hasCalendar = data.economic_calendar?.length > 0;
  const hasEarnings = data.earnings?.length > 0;
  const hasIpo = data.ipo?.length > 0;
  const hasFda = data.fda?.length > 0;
  const hasPdufaData = data.pdufa?.length > 0;

  if (!hasCalendar && !hasEarnings && !hasIpo && !hasFda && !hasPdufaData) {
    return (
      <div className="panel">
        <div className="panel-header">
          <div className="panel-title"><Calendar size={16} />{t("cal.title")}</div>
        </div>
        <div className="panel-body">
          <div className="empty-state" style={{ padding: 20 }}>
            <Calendar />
            <p>{t("cal.no_data")}</p>
            <p style={{ fontSize: 11 }}>{t("cal.hint")}</p>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="panel">
      <div className="panel-header">
        <div className="panel-title">
          <Calendar size={16} />
          {t("cal.title")}
        </div>
      </div>
      <div style={{ padding: "0 12px 8px", display: "flex", gap: 4, flexWrap: "wrap" }}>
        {hasPdufaData && (
          <button className={`category-tab ${tab === "pdufa" ? "active" : ""}`}
            onClick={() => setTab("pdufa")} style={{ padding: "4px 10px", fontSize: 11 }}>
            <Syringe size={11} style={{ marginRight: 3 }} />{t("cal.pdufa")}
            <span style={{ marginLeft: 4, opacity: 0.6 }}>{data.pdufa.length}</span>
          </button>
        )}
        {hasCalendar && (
          <button className={`category-tab ${tab === "economic_calendar" ? "active" : ""}`}
            onClick={() => setTab("economic_calendar")} style={{ padding: "4px 10px", fontSize: 11 }}>
            <Newspaper size={11} style={{ marginRight: 3 }} />{t("cal.economic")}
            <span style={{ marginLeft: 4, opacity: 0.6 }}>{data.economic_calendar.length}</span>
          </button>
        )}
        {hasEarnings && (
          <button className={`category-tab ${tab === "earnings" ? "active" : ""}`}
            onClick={() => setTab("earnings")} style={{ padding: "4px 10px", fontSize: 11 }}>
            <TrendingUp size={11} style={{ marginRight: 3 }} />{t("cal.earnings")}
            <span style={{ marginLeft: 4, opacity: 0.6 }}>{data.earnings.length}</span>
          </button>
        )}
        {hasIpo && (
          <button className={`category-tab ${tab === "ipo" ? "active" : ""}`}
            onClick={() => setTab("ipo")} style={{ padding: "4px 10px", fontSize: 11 }}>
            <Rocket size={11} style={{ marginRight: 3 }} />{t("cal.ipo")}
            <span style={{ marginLeft: 4, opacity: 0.6 }}>{data.ipo.length}</span>
          </button>
        )}
        {hasFda && (
          <button className={`category-tab ${tab === "fda" ? "active" : ""}`}
            onClick={() => setTab("fda")} style={{ padding: "4px 10px", fontSize: 11 }}>
            <Pill size={11} style={{ marginRight: 3 }} />{t("cal.fda")}
            <span style={{ marginLeft: 4, opacity: 0.6 }}>{data.fda.length}</span>
          </button>
        )}
      </div>
      <div className="panel-body" style={{ maxHeight: 350, overflowY: "auto" }}>
        {tab === "pdufa" && data.pdufa && (
          <div style={{ overflowX: "auto" }}>
            <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 12 }}>
              <thead>
                <tr style={{ borderBottom: "1px solid var(--border)" }}>
                  <th style={{ padding: "6px 8px", textAlign: "left", fontSize: 10, color: "var(--text-muted)", fontWeight: 600 }}>
                    {t("cal.pdufa_ticker")}
                  </th>
                  <th style={{ padding: "6px 8px", textAlign: "left", fontSize: 10, color: "var(--text-muted)", fontWeight: 600 }}>
                    {t("cal.pdufa_drug")}
                  </th>
                  <th style={{ padding: "6px 8px", textAlign: "left", fontSize: 10, color: "var(--text-muted)", fontWeight: 600 }}>
                    {t("cal.pdufa_date")}
                  </th>
                  <th style={{ padding: "6px 8px", textAlign: "center", fontSize: 10, color: "var(--text-muted)", fontWeight: 600 }}>
                    ODIN
                  </th>
                  <th style={{ padding: "6px 8px", textAlign: "center", fontSize: 10, color: "var(--text-muted)", fontWeight: 600 }}>
                    Tier
                  </th>
                </tr>
              </thead>
              <tbody>
                {data.pdufa.map((p, i) => {
                  const tc = TIER_COLORS[p.tier] || { color: "var(--text-muted)", bg: "transparent" };
                  const today = new Date().toISOString().slice(0, 10);
                  const isToday = p.date === today;
                  const isPast = p.date < today;
                  return (
                    <tr key={i} style={{
                      borderBottom: "1px solid var(--border)",
                      background: isToday ? "rgba(59,130,246,0.08)" : "transparent",
                      opacity: isPast ? 0.5 : 1,
                    }}>
                      <td style={{ padding: "7px 8px" }}>
                        <span style={{ fontWeight: 700, color: "var(--accent-blue)", fontSize: 12 }}>
                          {p.ticker}
                        </span>
                      </td>
                      <td style={{ padding: "7px 8px" }}>
                        <div style={{ fontSize: 12, color: "var(--text-primary)", fontWeight: 500 }}>
                          {p.drug}
                        </div>
                        {p.indication && (
                          <div style={{ fontSize: 10, color: "var(--text-muted)", marginTop: 1 }}>
                            {p.indication}
                            {p.therapeutic_area && (
                              <span style={{ marginLeft: 6, padding: "1px 4px", borderRadius: 3, fontSize: 9, background: "rgba(139,92,246,0.1)", color: "var(--accent-purple)" }}>
                                {p.therapeutic_area}
                              </span>
                            )}
                          </div>
                        )}
                      </td>
                      <td style={{ padding: "7px 8px", fontSize: 11, color: "var(--text-muted)", whiteSpace: "nowrap" }}>
                        {isToday && <span style={{ marginRight: 4, fontSize: 9, padding: "1px 4px", borderRadius: 3, background: "rgba(59,130,246,0.2)", color: "var(--accent-blue)", fontWeight: 600 }}>TODAY</span>}
                        {p.date}
                      </td>
                      <td style={{ padding: "7px 8px", textAlign: "center" }}>
                        {p.odin_score != null ? (
                          <span style={{
                            fontWeight: 700, fontSize: 12, fontFamily: "monospace",
                            color: scoreColor(p.odin_score),
                          }}>
                            {p.odin_score.toFixed(1)}%
                          </span>
                        ) : (
                          <span style={{ fontSize: 10, color: "var(--text-muted)" }}>—</span>
                        )}
                      </td>
                      <td style={{ padding: "7px 8px", textAlign: "center" }}>
                        {p.tier ? (
                          <span style={{
                            padding: "2px 6px", borderRadius: 3, fontSize: 10, fontWeight: 600,
                            background: tc.bg, color: tc.color,
                          }}>
                            {p.tier}
                          </span>
                        ) : (
                          <span style={{ fontSize: 10, color: "var(--text-muted)" }}>—</span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
            <div style={{ padding: "6px 8px", fontSize: 10, color: "var(--text-muted)", textAlign: "right" }}>
              {t("cal.pdufa_source")}
            </div>
          </div>
        )}

        {tab === "economic_calendar" && data.economic_calendar.map((e, i) => {
          const ic = IMPACT_COLOR[e.impact] || IMPACT_COLOR.low;
          return (
            <div key={i} style={{ padding: "7px 0", borderBottom: "1px solid var(--border)", display: "flex", gap: 8, alignItems: "center" }}>
              <div style={{ width: 50, flexShrink: 0, textAlign: "center" }}>
                <span style={{ padding: "2px 5px", borderRadius: 3, fontSize: 10, fontWeight: 600, background: ic.bg, color: ic.color }}>
                  {e.impact?.toUpperCase() || "LOW"}
                </span>
              </div>
              <div style={{ flex: 1, minWidth: 0 }}>
                <div style={{ fontSize: 12, fontWeight: 500, color: "var(--text-primary)" }}>
                  {e.country && <span style={{ opacity: 0.6, marginRight: 4 }}>{e.country}</span>}
                  {e.event}
                </div>
                <div style={{ fontSize: 10, color: "var(--text-muted)", marginTop: 2 }}>
                  {e.date}
                  {e.actual != null && <span style={{ marginLeft: 8 }}>{t("cal.actual")}: <b>{e.actual}{e.unit}</b></span>}
                  {e.estimate != null && <span style={{ marginLeft: 8 }}>{t("cal.est")}: {e.estimate}{e.unit}</span>}
                  {e.previous != null && <span style={{ marginLeft: 8 }}>{t("cal.prev")}: {e.previous}{e.unit}</span>}
                </div>
              </div>
            </div>
          );
        })}

        {tab === "earnings" && data.earnings.map((e, i) => (
          <div key={i} style={{ padding: "7px 0", borderBottom: "1px solid var(--border)", display: "flex", gap: 8, alignItems: "center" }}>
            <div style={{ width: 60, flexShrink: 0 }}>
              <span style={{ fontSize: 13, fontWeight: 700, color: "var(--accent-blue)" }}>{e.symbol}</span>
            </div>
            <div style={{ flex: 1 }}>
              <div style={{ fontSize: 11, color: "var(--text-muted)" }}>
                {e.date} {e.hour === "bmo" ? "🌅 BMO" : e.hour === "amc" ? "🌙 AMC" : ""}
              </div>
              <div style={{ fontSize: 11, marginTop: 2 }}>
                {e.eps_estimate != null && <span>EPS Est: <b>${e.eps_estimate.toFixed(2)}</b></span>}
                {e.eps_actual != null && (
                  <span style={{ marginLeft: 8, color: e.eps_actual >= (e.eps_estimate || 0) ? "var(--accent-green)" : "var(--accent-red)" }}>
                    Actual: <b>${e.eps_actual.toFixed(2)}</b>
                  </span>
                )}
              </div>
            </div>
          </div>
        ))}

        {tab === "ipo" && data.ipo.map((e, i) => (
          <div key={i} style={{ padding: "7px 0", borderBottom: "1px solid var(--border)" }}>
            <div style={{ display: "flex", justifyContent: "space-between" }}>
              <div>
                <span style={{ fontSize: 12, fontWeight: 600, color: "var(--text-primary)" }}>{e.name}</span>
                {e.symbol && <span style={{ marginLeft: 6, fontSize: 11, color: "var(--accent-blue)" }}>{e.symbol}</span>}
              </div>
              <span style={{ fontSize: 10, color: "var(--text-muted)" }}>{e.date}</span>
            </div>
            <div style={{ fontSize: 10, color: "var(--text-muted)", marginTop: 3 }}>
              {e.exchange && <span>{e.exchange}</span>}
              {e.price_range && e.price_range !== "-" && <span style={{ marginLeft: 8 }}>${e.price_range}</span>}
            </div>
          </div>
        ))}

        {tab === "fda" && data.fda.map((e, i) => (
          <div key={i} style={{ padding: "7px 0", borderBottom: "1px solid var(--border)" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: 8 }}>
              <div style={{ flex: 1, minWidth: 0 }}>
                <div style={{ fontSize: 12, fontWeight: 500, color: "var(--text-primary)", lineHeight: 1.4 }}>
                  <Pill size={11} style={{ marginRight: 4, color: "var(--accent-purple)", verticalAlign: "middle" }} />
                  {e.url ? (
                    <a href={e.url} target="_blank" rel="noopener noreferrer"
                      style={{ color: "var(--text-primary)", textDecoration: "none" }}>
                      {e.event}
                      <ExternalLink size={10} style={{ marginLeft: 4, opacity: 0.5, verticalAlign: "middle" }} />
                    </a>
                  ) : e.event}
                </div>
              </div>
              <div style={{ fontSize: 10, color: "var(--text-muted)", whiteSpace: "nowrap", flexShrink: 0 }}>
                <span style={{
                  padding: "2px 6px", borderRadius: 3, fontSize: 10, fontWeight: 600,
                  background: "rgba(139,92,246,0.15)", color: "var(--accent-purple)",
                }}>FDA</span>
                <div style={{ marginTop: 3 }}>{e.date}</div>
                {e.to_date && e.to_date !== e.date && <div>→ {e.to_date}</div>}
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
