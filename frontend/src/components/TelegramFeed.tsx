import { useState, useEffect, useRef } from "react";
import { MessageCircle, Send, Radio, Check, X, Loader2 } from "lucide-react";
import { useLocale } from "../i18n";
import type { TelegramMessage } from "../types";
import { api } from "../services/api";

type SendState = "idle" | "sending" | "ok" | "fail";

interface Props {
  messages: TelegramMessage[];
}

function timeAgo(dateStr: string): string {
  const diff = Math.floor((Date.now() - new Date(dateStr).getTime()) / 1000);
  if (diff < 60) return `${diff}s`;
  if (diff < 3600) return `${Math.floor(diff / 60)}m`;
  if (diff < 86400) return `${Math.floor(diff / 3600)}h`;
  return `${Math.floor(diff / 86400)}d`;
}

function parseKeywords(raw: unknown): string[] {
  if (Array.isArray(raw)) return raw;
  if (typeof raw === "string" && raw) try { return JSON.parse(raw); } catch { return []; }
  return [];
}

type LevelFilter = "all" | "warning" | "critical";

export default function TelegramFeed({ messages: wsMessages }: Props) {
  const [messages, setMessages] = useState<TelegramMessage[]>([]);
  const [sendText, setSendText] = useState("");
  const [sendState, setSendState] = useState<SendState>("idle");
  const [monitorActive, setMonitorActive] = useState(false);
  const [levelFilter, setLevelFilter] = useState<LevelFilter>("all");
  const resetTimer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const { t } = useLocale();

  useEffect(() => {
    const load = async () => {
      try {
        const data = await api.getTelegram(100);
        setMessages(data.messages as unknown as TelegramMessage[]);
        setMonitorActive(data.monitor_active);
      } catch { /* silent */ }
    };
    load();
  }, []);

  const allMessages = [...wsMessages, ...messages.filter(
    (m) => !wsMessages.find((w) => w.id === m.id)
  )].sort((a, b) => new Date(b.date).getTime() - new Date(a.date).getTime());

  const filteredMessages = levelFilter === "all"
    ? allMessages
    : allMessages.filter((m) =>
        levelFilter === "warning"
          ? m.alert_level === "warning" || m.alert_level === "critical"
          : m.alert_level === "critical"
      );

  const warningCount = allMessages.filter((m) => m.alert_level === "warning" || m.alert_level === "critical").length;
  const criticalCount = allMessages.filter((m) => m.alert_level === "critical").length;

  const handleSend = async () => {
    if (!sendText.trim() || sendState === "sending") return;
    clearTimeout(resetTimer.current);
    setSendState("sending");
    try {
      await api.sendTelegram(sendText);
      setSendText("");
      setSendState("ok");
    } catch {
      setSendState("fail");
    } finally {
      resetTimer.current = setTimeout(() => setSendState("idle"), 2000);
    }
  };

  return (
    <div className="panel" style={{ minHeight: 400, maxHeight: 700 }}>
      <div className="panel-header">
        <div className="panel-title">
          <MessageCircle size={16} />
          {t("telegram.title")}
          <span className="panel-badge" style={{
            background: monitorActive ? "rgba(16,185,129,0.15)" : "rgba(100,116,139,0.15)",
            color: monitorActive ? "var(--accent-green)" : "var(--text-muted)",
          }}>
            <Radio size={10} style={{ marginRight: 4 }} />
            {monitorActive ? t("telegram.live") : t("telegram.offline")}
          </span>
        </div>
        <span style={{ fontSize: 12, color: "var(--text-muted)" }}>
          {allMessages.length} {t("telegram.messages")}
        </span>
      </div>
      <div className="level-filter-tabs">
        <button className={`level-tab ${levelFilter === "all" ? "active" : ""}`} onClick={() => setLevelFilter("all")}>
          {t("filter.all")} <span className="level-count">{allMessages.length}</span>
        </button>
        <button className={`level-tab level-tab-warning ${levelFilter === "warning" ? "active" : ""}`} onClick={() => setLevelFilter("warning")}>
          {t("filter.warning")} {warningCount > 0 && <span className="level-count warning">{warningCount}</span>}
        </button>
        <button className={`level-tab level-tab-critical ${levelFilter === "critical" ? "active" : ""}`} onClick={() => setLevelFilter("critical")}>
          {t("filter.critical")} {criticalCount > 0 && <span className="level-count critical">{criticalCount}</span>}
        </button>
      </div>
      <div className="panel-body">
        {filteredMessages.length === 0 ? (
          <div className="empty-state">
            <MessageCircle />
            <p>{t("telegram.no_messages")}</p>
            <p style={{ fontSize: 11 }}>{t("telegram.configure_hint")}</p>
          </div>
        ) : (
          filteredMessages.slice(0, 100).map((msg) => {
            const kws = parseKeywords(msg.keywords_matched);
            return (
              <div key={msg.id} className="tg-message">
                <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                  <span className="tg-channel">{msg.channel || t("telegram.unknown_channel")}</span>
                  {msg.alert_level !== "info" && (
                    <span className={`alert-badge ${msg.alert_level}`}>{msg.alert_level.toUpperCase()}</span>
                  )}
                </div>
                <div className="tg-text">{msg.text}</div>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  <span className="tg-time">{timeAgo(msg.date)}</span>
                  {kws.length > 0 && (
                    <div className="news-keywords">
                      {kws.map((kw: string) => <span key={kw} className="keyword-tag">{kw}</span>)}
                    </div>
                  )}
                </div>
              </div>
            );
          })
        )}
      </div>
      <div className="send-panel">
        <textarea
          value={sendText} onChange={(e) => setSendText(e.target.value)}
          placeholder={t("telegram.send_placeholder")} rows={1}
          onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); handleSend(); } }}
        />
        <button
          className={`btn tg-send-btn ${sendState === "ok" ? "tg-send-ok" : sendState === "fail" ? "tg-send-fail" : "btn-primary"}`}
          onClick={handleSend}
          disabled={sendState === "sending"}
        >
          {sendState === "sending" ? <Loader2 size={14} className="spin" /> :
           sendState === "ok" ? <Check size={14} /> :
           sendState === "fail" ? <X size={14} /> :
           <Send size={14} />}
        </button>
      </div>
    </div>
  );
}
