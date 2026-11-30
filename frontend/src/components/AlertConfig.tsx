import { useState, useEffect } from "react";
import { Bell, Plus, Trash2, Shield } from "lucide-react";
import { useLocale } from "../i18n";
import type { AlertRule } from "../types";
import { api } from "../services/api";

export default function AlertConfig() {
  const [rules, setRules] = useState<AlertRule[]>([]);
  const [newKeywords, setNewKeywords] = useState("");
  const [newLevel, setNewLevel] = useState<"warning" | "critical">("warning");
  const [showForm, setShowForm] = useState(false);
  const { t } = useLocale();

  useEffect(() => {
    (async () => { try { const d = await api.getAlerts(); setRules(d.rules as unknown as AlertRule[]); } catch {} })();
  }, []);

  const handleCreate = async () => {
    if (!newKeywords.trim()) return;
    const keywords = newKeywords.split(",").map((k) => k.trim()).filter(Boolean);
    try {
      const result = await api.createAlert({ keywords, level: newLevel, notify_telegram: true, active: true });
      setRules((prev) => [...prev, result.rule as unknown as AlertRule]);
      setNewKeywords(""); setShowForm(false);
    } catch {}
  };

  const handleDelete = async (id: string) => {
    try { await api.deleteAlert(id); setRules((prev) => prev.filter((r) => r.id !== id)); } catch {}
  };

  return (
    <div className="panel" style={{ minHeight: 300 }}>
      <div className="panel-header">
        <div className="panel-title">
          <Bell size={16} />{t("alerts.title")}
          <span className="panel-badge" style={{ background: "rgba(245,158,11,0.15)", color: "var(--accent-yellow)" }}>{rules.length} {t("alerts.active")}</span>
        </div>
        <button className="btn btn-sm btn-primary" onClick={() => setShowForm(!showForm)}><Plus size={12} /> {t("alerts.add_rule")}</button>
      </div>
      {showForm && (
        <div className="alert-form">
          <input type="text" placeholder={t("alerts.placeholder")} value={newKeywords} onChange={(e) => setNewKeywords(e.target.value)} onKeyDown={(e) => e.key === "Enter" && handleCreate()} />
          <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
            <select value={newLevel} onChange={(e) => setNewLevel(e.target.value as "warning" | "critical")}>
              <option value="warning">Warning</option>
              <option value="critical">Critical</option>
            </select>
            <label style={{ display: "flex", alignItems: "center", gap: 4, fontSize: 12, color: "var(--text-secondary)" }}><Shield size={12} />{t("alerts.auto_push")}</label>
            <button className="btn btn-primary btn-sm" onClick={handleCreate}>{t("alerts.create")}</button>
          </div>
        </div>
      )}
      <div className="panel-body">
        {rules.length === 0 ? (
          <div className="empty-state"><Bell /><p>{t("alerts.no_rules")}</p><p style={{ fontSize: 11 }}>{t("alerts.no_rules_hint")}</p></div>
        ) : rules.map((rule) => (
          <div key={rule.id} className="alert-rule">
            <div className="alert-rule-info">
              <div className="alert-rule-keywords">{rule.keywords.map((kw) => <span key={kw} className="keyword-tag" style={{ marginRight: 4 }}>{kw}</span>)}</div>
              <div className="alert-rule-meta">{t("alerts.level")}: {rule.level} | {t("alerts.telegram")}: {rule.notify_telegram ? "Yes" : "No"}</div>
            </div>
            <button className="btn btn-sm btn-danger" onClick={() => handleDelete(rule.id)}><Trash2 size={12} /></button>
          </div>
        ))}
      </div>
    </div>
  );
}
