import { useState, useEffect } from "react";
import { Send, Bell, BellOff, Clock, Gauge, BarChart3, Brain, Check } from "lucide-react";
import { useLocale } from "../i18n";
import { api } from "../services/api";
import type { FeishuStatus } from "../services/api";

interface PushState {
  enabled: boolean;
  channels: string[];
  min_level: string;
  rate_limit: number;
  rate_window: number;
  quiet_start: string;
  quiet_end: string;
  market_summary: boolean;
  market_cron: string;
  daily_brief: boolean;
  daily_brief_cron: string;
  telegram_configured: boolean;
  feishu: FeishuStatus;
  stats: { sent_in_window: number; rate_limit: number; rate_window: number };
}

const CHANNELS = ["telegram", "feishu"] as const;

export default function PushConfig() {
  const [config, setConfig] = useState<PushState | null>(null);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  // Feishu credential form (secrets are never sent back by the API)
  const [feishuAppId, setFeishuAppId] = useState("");
  const [feishuSecret, setFeishuSecret] = useState("");
  const [feishuChatId, setFeishuChatId] = useState("");
  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState<"success" | "fail" | null>(null);
  const { t } = useLocale();

  const load = async () => {
    try {
      const res = await fetch("/api/config/push");
      const data: PushState = await res.json();
      setConfig(data);
      setFeishuChatId((prev) => prev || data.feishu?.chat_id || "");
    } catch { /* silent */ }
  };

  useEffect(() => { load(); }, []);

  const save = async (patch: Record<string, unknown>) => {
    setSaving(true);
    setMessage("");
    try {
      const params = new URLSearchParams();
      for (const [k, v] of Object.entries(patch)) params.set(k, String(v));
      await fetch(`/api/config/push?${params.toString()}`, { method: "POST" });
      setMessage(t("push.saved"));
      await load();
    } catch {
      setMessage(t("push.save_failed"));
    } finally {
      setSaving(false);
      setTimeout(() => setMessage(""), 2000);
    }
  };

  const toggleChannel = (channel: string) => {
    if (!config) return;
    const next = config.channels.includes(channel)
      ? config.channels.filter((c) => c !== channel)
      : [...config.channels, channel];
    save({ channels: next.join(",") });
  };

  const saveFeishu = async () => {
    setSaving(true);
    setMessage("");
    try {
      await api.saveFeishuConfig({
        app_id: feishuAppId.trim(),
        app_secret: feishuSecret.trim(),
        chat_id: feishuChatId.trim(),
      });
      setFeishuSecret("");
      setMessage(t("push.saved"));
      await load();
    } catch {
      setMessage(t("push.save_failed"));
    } finally {
      setSaving(false);
      setTimeout(() => setMessage(""), 2000);
    }
  };

  const testFeishu = async () => {
    setTesting(true);
    setTestResult(null);
    try {
      const d = await api.testFeishu();
      setTestResult(d.sent ? "success" : "fail");
    } catch {
      setTestResult("fail");
    } finally {
      setTesting(false);
      setTimeout(() => setTestResult(null), 4000);
    }
  };

  if (!config) return null;

  const channels = config.channels || [];
  const activeChannel = channels.includes("telegram") || channels.includes("feishu");
  const channelReady = (c: string) => (c === "telegram" ? config.telegram_configured : config.feishu.configured);
  const channelLabel = (c: string) => (c === "telegram" ? t("push.telegram") : t("push.feishu"));
  const warnings: string[] = [];
  if (channels.includes("telegram") && !config.telegram_configured) warnings.push(t("push.need_bot_token"));
  if (channels.includes("feishu") && !config.feishu.app_configured) warnings.push(t("push.feishu_need_app"));
  if (channels.includes("feishu") && config.feishu.app_configured && !config.feishu.chat_configured) warnings.push(t("push.feishu_need_chat"));
  const feishuBadge = config.feishu.configured;

  const inputStyle = {
    width: "100%",
    background: "var(--bg-secondary)",
    border: "1px solid var(--border)",
    borderRadius: 6,
    padding: "6px 10px",
    color: "var(--text-primary)",
    fontSize: 13,
    outline: "none",
  } as const;
  const labelStyle = { fontSize: 12, color: "var(--text-muted)", marginBottom: 6, display: "flex", alignItems: "center", gap: 4 } as const;

  return (
    <div className="panel">
      <div className="panel-header">
        <div className="panel-title">
          <Send size={16} />
          {t("push.title")}
          <span className="panel-badge" style={{
            background: config.enabled && activeChannel ? "rgba(16,185,129,0.15)" : "rgba(100,116,139,0.15)",
            color: config.enabled && activeChannel ? "var(--accent-green)" : "var(--text-muted)",
          }}>
            {config.enabled && activeChannel ? t("push.on") : t("push.off")}
          </span>
        </div>
        {config.stats && (
          <span style={{ fontSize: 11, color: "var(--text-muted)" }}>
            {config.stats.sent_in_window}/{config.stats.rate_limit} {t("push.in_window")}
          </span>
        )}
      </div>
      <div className="panel-body" style={{ padding: 16, display: "flex", flexDirection: "column", gap: 16 }}>
        {/* Channel status */}
        {warnings.length > 0 && (
          <div style={{ padding: 10, borderRadius: 6, background: "rgba(245,158,11,0.1)", fontSize: 12, color: "var(--accent-yellow)", display: "flex", flexDirection: "column", gap: 4 }}>
            {warnings.map((w) => <div key={w}>{w}</div>)}
          </div>
        )}

        {/* Push channels */}
        <div>
          <label style={labelStyle}><Send size={13} />{t("push.channels")}</label>
          <div style={{ display: "flex", gap: 6 }}>
            {CHANNELS.map((ch) => {
              const on = channels.includes(ch);
              return (
                <button
                  key={ch}
                  className={`category-tab ${on ? "active" : ""}`}
                  onClick={() => toggleChannel(ch)}
                  disabled={saving}
                  aria-pressed={on}
                  data-channel={ch}
                  data-active={on ? "true" : "false"}
                  style={{ padding: "6px 14px", display: "flex", alignItems: "center", gap: 4 }}
                >
                  {on && <Check size={12} />}
                  {channelLabel(ch)}
                  <span style={{ fontSize: 10, color: channelReady(ch) ? "var(--accent-green)" : "var(--text-muted)" }}>●</span>
                </button>
              );
            })}
          </div>
          <div style={{ fontSize: 11, color: "var(--text-muted)", marginTop: 4 }}>{t("push.channels_desc")}</div>
        </div>

        {/* Feishu bot */}
        <div style={{ padding: 10, borderRadius: 6, border: "1px solid var(--border)", background: "rgba(59,130,246,0.04)", display: "flex", flexDirection: "column", gap: 8 }}>
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
            <div style={{ fontSize: 13, fontWeight: 600 }}>{t("push.feishu")}</div>
            <span className="panel-badge" style={{ background: feishuBadge ? "rgba(16,185,129,0.15)" : "rgba(100,116,139,0.15)", color: feishuBadge ? "var(--accent-green)" : "var(--text-muted)" }}>
              {feishuBadge ? t("push.on") : t("push.off")}
            </span>
          </div>
          <div>
            <label style={labelStyle}>{t("push.feishu_app_id")}</label>
            <input
              type="text"
              value={feishuAppId}
              placeholder={config.feishu.app_configured ? "••••••" : "cli_..."}
              onChange={(e) => setFeishuAppId(e.target.value)}
              style={inputStyle}
            />
          </div>
          <div>
            <label style={labelStyle}>{t("push.feishu_app_secret")}</label>
            <input
              type="password"
              value={feishuSecret}
              placeholder={config.feishu.app_configured ? "••••••" : ""}
              onChange={(e) => setFeishuSecret(e.target.value)}
              style={inputStyle}
            />
          </div>
          <div>
            <label style={labelStyle}>{t("push.feishu_chat_id")}</label>
            <input
              type="text"
              value={feishuChatId}
              placeholder="oc_..."
              onChange={(e) => setFeishuChatId(e.target.value)}
              style={inputStyle}
            />
          </div>
          <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
            <button className="btn btn-primary btn-sm" onClick={saveFeishu} disabled={saving}>
              {t("push.feishu_save")}
            </button>
            <button className="btn btn-sm" onClick={testFeishu} disabled={testing || !feishuBadge}>
              {testing ? t("push.feishu_testing") : t("push.feishu_test")}
            </button>
            {testResult && (
              <span style={{ fontSize: 12, color: testResult === "success" ? "var(--accent-green)" : "var(--accent-red)" }}>
                {testResult === "success" ? t("push.feishu_test_ok") : t("push.feishu_test_fail")}
              </span>
            )}
          </div>
        </div>

        {/* Enable/Disable */}
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            {config.enabled ? <Bell size={16} color="var(--accent-green)" /> : <BellOff size={16} color="var(--text-muted)" />}
            <div>
              <div style={{ fontSize: 13, fontWeight: 600 }}>{t("push.enable_label")}</div>
              <div style={{ fontSize: 11, color: "var(--text-muted)" }}>{t("push.enable_desc")}</div>
            </div>
          </div>
          <button
            className={`btn btn-sm ${config.enabled ? "btn-danger" : "btn-primary"}`}
            onClick={() => save({ enabled: !config.enabled })}
            disabled={saving}
          >
            {config.enabled ? t("push.disable") : t("push.enable")}
          </button>
        </div>

        {/* Min level */}
        <div>
          <label style={labelStyle}>
            <Gauge size={13} />{t("push.min_level")}
          </label>
          <div style={{ display: "flex", gap: 6 }}>
            {["info", "warning", "critical"].map((level) => (
              <button
                key={level}
                className={`category-tab ${config.min_level === level ? "active" : ""}`}
                onClick={() => save({ min_level: level })}
                style={{
                  padding: "6px 14px",
                  borderColor: level === "critical" ? "var(--accent-red)" : level === "warning" ? "var(--accent-yellow)" : "var(--accent-blue)",
                }}
              >
                {level === "info" ? t("push.level_info") : level === "warning" ? t("push.level_warning") : t("push.level_critical")}
              </button>
            ))}
          </div>
          <div style={{ fontSize: 11, color: "var(--text-muted)", marginTop: 4 }}>{t("push.min_level_desc")}</div>
        </div>

        {/* Rate limit */}
        <div>
          <label style={labelStyle}>
            <Gauge size={13} />{t("push.rate_limit")}
          </label>
          <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
            <input
              type="number" min={1} max={100} value={config.rate_limit}
              onChange={(e) => setConfig({ ...config, rate_limit: parseInt(e.target.value) || 10 })}
              onBlur={() => save({ rate_limit: config.rate_limit })}
              style={{ width: 70, background: "var(--bg-secondary)", border: "1px solid var(--border)", borderRadius: 6, padding: "6px 10px", color: "var(--text-primary)", fontSize: 13, textAlign: "center", outline: "none" }}
            />
            <span style={{ fontSize: 12, color: "var(--text-muted)" }}>{t("push.per")}</span>
            <select
              value={config.rate_window}
              onChange={(e) => save({ rate_window: parseInt(e.target.value) })}
              style={{ background: "var(--bg-secondary)", border: "1px solid var(--border)", borderRadius: 6, padding: "6px 10px", color: "var(--text-primary)", fontSize: 13, outline: "none" }}
            >
              <option value={60}>1 {t("push.minute")}</option>
              <option value={300}>5 {t("push.minutes")}</option>
              <option value={600}>10 {t("push.minutes")}</option>
              <option value={1800}>30 {t("push.minutes")}</option>
              <option value={3600}>1 {t("push.hour")}</option>
            </select>
          </div>
        </div>

        {/* Quiet hours */}
        <div>
          <label style={labelStyle}>
            <Clock size={13} />{t("push.quiet_hours")}
          </label>
          <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
            <input
              type="time" value={config.quiet_start}
              onChange={(e) => setConfig({ ...config, quiet_start: e.target.value })}
              onBlur={() => save({ quiet_start: config.quiet_start })}
              style={{ background: "var(--bg-secondary)", border: "1px solid var(--border)", borderRadius: 6, padding: "6px 10px", color: "var(--text-primary)", fontSize: 13, outline: "none" }}
            />
            <span style={{ fontSize: 12, color: "var(--text-muted)" }}>—</span>
            <input
              type="time" value={config.quiet_end}
              onChange={(e) => setConfig({ ...config, quiet_end: e.target.value })}
              onBlur={() => save({ quiet_end: config.quiet_end })}
              style={{ background: "var(--bg-secondary)", border: "1px solid var(--border)", borderRadius: 6, padding: "6px 10px", color: "var(--text-primary)", fontSize: 13, outline: "none" }}
            />
            {(config.quiet_start || config.quiet_end) && (
              <button className="btn btn-sm" onClick={() => save({ quiet_start: "", quiet_end: "" })}>
                {t("push.clear")}
              </button>
            )}
          </div>
          <div style={{ fontSize: 11, color: "var(--text-muted)", marginTop: 4 }}>{t("push.quiet_desc")}</div>
        </div>

        {/* Auto push: market summary */}
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", padding: "8px 0", borderTop: "1px solid var(--border)" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <BarChart3 size={15} color="var(--accent-blue)" />
            <div>
              <div style={{ fontSize: 13, fontWeight: 500 }}>{t("push.market_auto")}</div>
              <div style={{ fontSize: 11, color: "var(--text-muted)" }}>{t("push.market_auto_desc")}</div>
            </div>
          </div>
          <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
            <input
              type="text" value={config.market_cron}
              title={t("push.cron")}
              onChange={(e) => setConfig({ ...config, market_cron: e.target.value })}
              onBlur={() => save({ market_cron: config.market_cron })}
              style={{ width: 110, background: "var(--bg-secondary)", border: "1px solid var(--border)", borderRadius: 6, padding: "6px 10px", color: "var(--text-primary)", fontSize: 13, outline: "none" }}
            />
            <button
              className={`btn btn-sm ${config.market_summary ? "" : "btn-primary"}`}
              onClick={() => save({ market_summary: !config.market_summary })}
              style={{ minWidth: 50 }}
            >
              {config.market_summary ? "ON" : "OFF"}
            </button>
          </div>
        </div>

        {/* Auto push: daily brief */}
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <Brain size={15} color="var(--accent-purple)" />
            <div>
              <div style={{ fontSize: 13, fontWeight: 500 }}>{t("push.brief_auto")}</div>
              <div style={{ fontSize: 11, color: "var(--text-muted)" }}>{t("push.brief_auto_desc")}</div>
            </div>
          </div>
          <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
            <input
              type="text" value={config.daily_brief_cron}
              title={t("push.cron")}
              onChange={(e) => setConfig({ ...config, daily_brief_cron: e.target.value })}
              onBlur={() => save({ daily_brief_cron: config.daily_brief_cron })}
              style={{ width: 110, background: "var(--bg-secondary)", border: "1px solid var(--border)", borderRadius: 6, padding: "6px 10px", color: "var(--text-primary)", fontSize: 13, outline: "none" }}
            />
            <button
              className={`btn btn-sm ${config.daily_brief ? "" : "btn-primary"}`}
              onClick={() => save({ daily_brief: !config.daily_brief })}
              style={{ minWidth: 50 }}
            >
              {config.daily_brief ? "ON" : "OFF"}
            </button>
          </div>
        </div>

        {message && <div style={{ fontSize: 12, color: "var(--accent-green)" }}>{message}</div>}
      </div>
    </div>
  );
}
