import { useState, useEffect } from "react";
import { Globe, AlertTriangle, Activity, ThermometerSun, Wifi } from "lucide-react";
import { useLocale } from "../i18n";

interface EventsData {
  gdelt: { title: string; url: string; source: string }[];
  earthquakes: { title: string; magnitude: number; place: string; time: string; url: string }[];
  gdacs: { title: string; summary: string; link: string }[];
  nasa: { title: string; category: string; date: string }[];
  fear_greed: { value: number; label: string; history: { value: number; label: string }[] } | null;
  outages: { location: string; description: string; start: string }[];
}

function FearGreedGauge({ value, label, title }: { value: number; label: string; title: string }) {
  const color = value <= 25 ? "var(--accent-red)" : value <= 45 ? "#f97316" : value <= 55 ? "var(--accent-yellow)" : value <= 75 ? "#84cc16" : "var(--accent-green)";
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 12, padding: "8px 0" }}>
      <div style={{ width: 48, height: 48, borderRadius: "50%", border: `3px solid ${color}`, display: "flex", alignItems: "center", justifyContent: "center", fontSize: 18, fontWeight: 700, color }}>{value}</div>
      <div>
        <div style={{ fontSize: 13, fontWeight: 600 }}>{title}</div>
        <div style={{ fontSize: 12, color }}>{label}</div>
      </div>
    </div>
  );
}

export default function EventsFeed() {
  const [events, setEvents] = useState<EventsData | null>(null);
  const [tab, setTab] = useState<"gdelt" | "quakes" | "disasters" | "outages">("gdelt");
  const { t } = useLocale();

  useEffect(() => {
    const load = async () => {
      try { const res = await fetch("/api/events"); setEvents(await res.json()); } catch { /* silent */ }
    };
    load();
    const interval = setInterval(load, 300000);
    return () => clearInterval(interval);
  }, []);

  const tabs = [
    { id: "gdelt" as const, label: t("events.gdelt"), icon: <Globe size={12} /> },
    { id: "quakes" as const, label: t("events.earthquakes"), icon: <Activity size={12} /> },
    { id: "disasters" as const, label: t("events.disasters"), icon: <AlertTriangle size={12} /> },
    { id: "outages" as const, label: t("events.outages"), icon: <Wifi size={12} /> },
  ];

  return (
    <div className="panel" style={{ minHeight: 300, maxHeight: 600 }}>
      <div className="panel-header">
        <div className="panel-title"><ThermometerSun size={16} />{t("events.title")}</div>
        {events?.fear_greed && <FearGreedGauge value={events.fear_greed.value} label={events.fear_greed.label} title={t("events.fear_greed")} />}
      </div>
      <div className="category-tabs">
        {tabs.map((tb) => (
          <button key={tb.id} className={`category-tab ${tab === tb.id ? "active" : ""}`} onClick={() => setTab(tb.id)}>
            {tb.icon} {tb.label}{tb.id === "quakes" && events?.earthquakes?.length ? ` (${events.earthquakes.length})` : ""}
          </button>
        ))}
      </div>
      <div className="panel-body">
        {!events ? <div className="loading-spinner"><div className="spinner" /></div>
        : tab === "gdelt" ? (
          events.gdelt?.length ? events.gdelt.slice(0, 20).map((a, i) => (
            <div key={i} className="news-item">
              <div className="news-item-header"><span className="news-source">{a.source || "GDELT"}</span></div>
              <div className="news-title">{a.url ? <a href={a.url} target="_blank" rel="noopener noreferrer">{a.title}</a> : a.title}</div>
            </div>
          )) : <div className="empty-state"><Globe /><p>{t("events.no_gdelt")}</p></div>
        ) : tab === "quakes" ? (
          events.earthquakes?.length ? events.earthquakes.map((q, i) => (
            <div key={i} className="news-item">
              <div className="news-item-header">
                <span className={`alert-badge ${q.magnitude >= 6 ? "critical" : q.magnitude >= 5 ? "warning" : ""}`}>M{q.magnitude}</span>
                <span className="news-time">{new Date(q.time).toLocaleTimeString()}</span>
              </div>
              <div className="news-title">{q.url ? <a href={q.url} target="_blank" rel="noopener noreferrer">{q.title}</a> : q.title}</div>
            </div>
          )) : <div className="empty-state"><Activity /><p>{t("events.no_quakes")}</p></div>
        ) : tab === "disasters" ? (
          [...(events.gdacs || []), ...(events.nasa || [])].length ? (
            <>
              {events.gdacs?.map((d, i) => (
                <div key={`g${i}`} className="news-item">
                  <div className="news-item-header"><span className="alert-badge warning">GDACS</span></div>
                  <div className="news-title">{d.link ? <a href={d.link} target="_blank" rel="noopener noreferrer">{d.title}</a> : d.title}</div>
                  {d.summary && <div className="news-summary">{d.summary}</div>}
                </div>
              ))}
              {events.nasa?.map((n, i) => (
                <div key={`n${i}`} className="news-item">
                  <div className="news-item-header"><span style={{ fontSize: 11, color: "var(--accent-cyan)" }}>NASA EONET</span><span className="news-time">{n.category}</span></div>
                  <div className="news-title">{n.title}</div>
                </div>
              ))}
            </>
          ) : <div className="empty-state"><AlertTriangle /><p>{t("events.no_disasters")}</p></div>
        ) : events.outages?.length ? events.outages.map((o, i) => (
            <div key={i} className="news-item">
              <div className="news-item-header"><span className="alert-badge warning">Outage</span><span className="news-source">{o.location}</span></div>
              <div className="news-title">{o.description || o.location}</div>
            </div>
          )) : <div className="empty-state"><Wifi /><p>{t("events.no_outages")}</p></div>
        }
      </div>
    </div>
  );
}
