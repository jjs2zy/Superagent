import { useState, useEffect, useCallback } from "react";
import { Brain, RefreshCw, Send, Settings, X, Save, Eye, EyeOff, CheckCircle, Check, AlertTriangle } from "lucide-react";
import { useLocale } from "../i18n";
import { api } from "../services/api";
import type { WorldBrief } from "../types";

interface LLMStatus {
  api_key: boolean;
  api_key_preview: string;
  base_url: string;
  model: string;
  brief_language: string;
}

const PRESETS = [
  { label: "OpenAI", base_url: "https://api.openai.com/v1", models: ["gpt-4o-mini", "gpt-4o", "gpt-4-turbo", "gpt-3.5-turbo"] },
  { label: "DeepSeek", base_url: "https://api.deepseek.com/v1", models: ["deepseek-chat", "deepseek-reasoner"] },
  { label: "Ollama", base_url: "http://localhost:11434/v1", models: ["llama3.1:8b", "qwen2.5:7b", "mistral:7b"] },
  { label: "Groq", base_url: "https://api.groq.com/openai/v1", models: ["llama-3.3-70b-versatile", "mixtral-8x7b-32768"] },
  { label: "OpenRouter", base_url: "https://openrouter.ai/api/v1", models: ["google/gemini-2.0-flash-001", "anthropic/claude-3.5-sonnet"] },
  { label: "Custom", base_url: "", models: [] },
];

function LLMModal({ onClose, onSaved }: { onClose: () => void; onSaved: () => void }) {
  const [status, setStatus] = useState<LLMStatus | null>(null);
  const [apiKey, setApiKey] = useState("");
  const [baseUrl, setBaseUrl] = useState("");
  const [model, setModel] = useState("");
  const [briefLang, setBriefLang] = useState("zh");
  const [showKey, setShowKey] = useState(false);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [selectedPreset, setSelectedPreset] = useState("Custom");
  const [loaded, setLoaded] = useState(false);
  const { t } = useLocale();

  useEffect(() => {
    fetch("/api/config/llm").then((r) => r.json()).then((d: LLMStatus) => {
      setStatus(d);
      setBaseUrl(d.base_url || "");
      setModel(d.model || "");
      setBriefLang(d.brief_language || "zh");
      const match = PRESETS.find((p) => p.base_url === d.base_url);
      setSelectedPreset(match ? match.label : "Custom");
      setLoaded(true);
    }).catch(() => setLoaded(true));
  }, []);

  const handlePresetChange = (label: string) => {
    setSelectedPreset(label);
    const preset = PRESETS.find((p) => p.label === label);
    if (preset && preset.base_url) {
      setBaseUrl(preset.base_url);
      if (preset.models.length > 0) setModel(preset.models[0]);
    }
    // Don't clear values when switching to Custom
  };

  const handleSave = async () => {
    setSaving(true); setMessage("");
    try {
      const params = new URLSearchParams();
      if (apiKey) params.set("api_key", apiKey);
      if (baseUrl) params.set("base_url", baseUrl);
      if (model) params.set("model", model);
      if (briefLang) params.set("brief_language", briefLang);
      const res = await fetch(`/api/config/llm?${params.toString()}`, { method: "POST" });
      const data = await res.json();
      if (data.status === "ok") {
        setMessage(t("llm.saved"));
        setApiKey("");
        onSaved();
        setTimeout(onClose, 800);
      }
    } catch { setMessage(t("llm.save_failed")); }
    finally { setSaving(false); }
  };

  const currentPreset = PRESETS.find((p) => p.label === selectedPreset);
  const hasChanges = apiKey || (loaded && baseUrl !== (status?.base_url || "")) || (loaded && model !== (status?.model || "")) || (loaded && briefLang !== (status?.brief_language || "zh"));

  return (
    <div className="modal-overlay" onClick={(e) => e.target === e.currentTarget && onClose()}>
      <div className="modal-content">
        <div className="modal-header">
          <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
            <Brain size={18} />
            <span style={{ fontSize: 15, fontWeight: 600 }}>{t("llm.title")}</span>
            {status?.api_key && (
              <span style={{ fontSize: 11, padding: "2px 6px", borderRadius: 4, background: "rgba(16,185,129,0.15)", color: "var(--accent-green)" }}>
                <CheckCircle size={10} style={{ marginRight: 3 }} />{t("llm.configured")}
              </span>
            )}
          </div>
          <button className="btn-icon" onClick={onClose}><X size={18} /></button>
        </div>
        <div className="modal-body">
          {!loaded ? <div className="loading-spinner"><div className="spinner" /></div> : <>
          {/* Provider */}
          <div style={{ marginBottom: 14 }}>
            <label className="modal-label">{t("llm.provider")}</label>
            <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
              {PRESETS.map((p) => (
                <button key={p.label} className={`category-tab ${selectedPreset === p.label ? "active" : ""}`}
                  onClick={() => handlePresetChange(p.label)} style={{ padding: "5px 12px" }}>{p.label}</button>
              ))}
            </div>
          </div>
          {/* API Key */}
          <div style={{ marginBottom: 14 }}>
            <label className="modal-label">API Key</label>
            {status?.api_key && !apiKey ? (
              <>
                <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
                  <div style={{
                    flex: 1, background: "var(--bg-secondary)", border: "1px solid var(--border)", borderRadius: 6,
                    padding: "8px 12px", fontSize: 13, color: "var(--accent-green)", display: "flex", alignItems: "center", gap: 6,
                  }}>
                    <CheckCircle size={13} />
                    {status.api_key_preview}{"•".repeat(20)}
                  </div>
                  <button className="btn btn-sm" onClick={() => setApiKey(" ")} title="Change API Key"
                    style={{ whiteSpace: "nowrap" }}>
                    {t("llm.change_key")}
                  </button>
                </div>
              </>
            ) : (
              <div style={{ display: "flex", gap: 6 }}>
                <input type={showKey ? "text" : "password"} placeholder={t("llm.key_placeholder")}
                  value={apiKey === " " ? "" : apiKey}
                  onChange={(e) => setApiKey(e.target.value)}
                  autoFocus={apiKey === " "}
                  style={{ flex: 1, background: "var(--bg-secondary)", border: "1px solid var(--border)", borderRadius: 6, padding: "8px 12px", color: "var(--text-primary)", fontSize: 13, outline: "none" }} />
                <button className="btn btn-sm" onClick={() => setShowKey(!showKey)}>{showKey ? <EyeOff size={14} /> : <Eye size={14} />}</button>
                {status?.api_key && (
                  <button className="btn btn-sm" onClick={() => setApiKey("")}>{t("tg_auth.cancel")}</button>
                )}
              </div>
            )}
          </div>
          {/* Base URL */}
          <div style={{ marginBottom: 14 }}>
            <label className="modal-label">Base URL</label>
            <input type="text" value={baseUrl} onChange={(e) => setBaseUrl(e.target.value)} placeholder="https://api.openai.com/v1"
              style={{ width: "100%", background: "var(--bg-secondary)", border: "1px solid var(--border)", borderRadius: 6, padding: "8px 12px", color: "var(--text-primary)", fontSize: 13, outline: "none" }} />
          </div>
          {/* Model */}
          <div style={{ marginBottom: 14 }}>
            <label className="modal-label">{t("llm.model")}</label>
            {currentPreset && currentPreset.models.length > 0 ? (
              <div style={{ display: "flex", gap: 6 }}>
                <select value={model} onChange={(e) => setModel(e.target.value)}
                  style={{ flex: 1, background: "var(--bg-secondary)", border: "1px solid var(--border)", borderRadius: 6, padding: "8px 12px", color: "var(--text-primary)", fontSize: 13, outline: "none" }}>
                  {currentPreset.models.map((m) => <option key={m} value={m}>{m}</option>)}
                </select>
                <input type="text" value={model} onChange={(e) => setModel(e.target.value)} placeholder={t("llm.custom_model")}
                  style={{ width: 150, background: "var(--bg-secondary)", border: "1px solid var(--border)", borderRadius: 6, padding: "8px 12px", color: "var(--text-primary)", fontSize: 13, outline: "none" }} />
              </div>
            ) : (
              <input type="text" value={model} onChange={(e) => setModel(e.target.value)} placeholder={t("llm.custom_model")}
                style={{ width: "100%", background: "var(--bg-secondary)", border: "1px solid var(--border)", borderRadius: 6, padding: "8px 12px", color: "var(--text-primary)", fontSize: 13, outline: "none" }} />
            )}
          </div>
          {/* Brief Language */}
          <div style={{ marginBottom: 14 }}>
            <label className="modal-label">{t("llm.brief_language")}</label>
            <div style={{ display: "flex", gap: 6 }}>
              <button className={`category-tab ${briefLang === "zh" ? "active" : ""}`}
                onClick={() => setBriefLang("zh")} style={{ padding: "5px 12px" }}>中文</button>
              <button className={`category-tab ${briefLang === "en" ? "active" : ""}`}
                onClick={() => setBriefLang("en")} style={{ padding: "5px 12px" }}>English</button>
            </div>
          </div>
          {/* Hint */}
          <div style={{ fontSize: 11, color: "var(--text-muted)", lineHeight: 1.6, marginBottom: 14 }}>{t("llm.hint")}</div>
          {/* Actions */}
          <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
            <button className="btn btn-primary" onClick={handleSave} disabled={saving || !hasChanges}>
              <Save size={14} />{saving ? t("llm.saving") : t("llm.save")}
            </button>
            <button className="btn" onClick={onClose}>{t("tg_auth.cancel")}</button>
            {message && <span style={{ fontSize: 12, color: "var(--accent-green)" }}>{message}</span>}
          </div>
          </>}
        </div>
      </div>
    </div>
  );
}

export default function WorldBriefPanel() {
  const [brief, setBrief] = useState<WorldBrief | null>(null);
  const [loading, setLoading] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [pushing, setPushing] = useState(false);
  const [pushResult, setPushResult] = useState<"success" | "fail" | null>(null);
  const [llmConfigured, setLlmConfigured] = useState(false);
  const [showLLMModal, setShowLLMModal] = useState(false);
  const { t } = useLocale();

  const checkLLM = async () => {
    try {
      const res = await fetch("/api/config/llm");
      const d = await res.json();
      setLlmConfigured(d.api_key === true);
    } catch {}
  };

  useEffect(() => {
    checkLLM();
    (async () => {
      setLoading(true);
      try { const d = await api.getBrief(); if (d.brief) setBrief(d.brief as unknown as WorldBrief); } catch {}
      finally { setLoading(false); }
    })();
  }, []);

  const handlePush = useCallback(async () => {
    setPushing(true);
    setPushResult(null);
    try {
      const d = await api.sendBriefPush();
      setPushResult(d.sent ? "success" : "fail");
    } catch {
      setPushResult("fail");
    } finally {
      setPushing(false);
      setTimeout(() => setPushResult(null), 3000);
    }
  }, []);

  const handleGenerate = async () => {
    if (!llmConfigured) { setShowLLMModal(true); return; }
    setGenerating(true);
    try { const d = await api.generateBrief(); if (d.brief) setBrief(d.brief as unknown as WorldBrief); } catch {}
    finally { setGenerating(false); }
  };

  return (
    <>
      <div className="panel panel-full-width">
        <div className="panel-header">
          <div className="panel-title">
            <Brain size={16} />
            {t("brief.title")}
            {brief && <span className="panel-badge" style={{ background: "rgba(139,92,246,0.15)", color: "var(--accent-purple)" }}>{brief.model}</span>}
            {!llmConfigured && (
              <span className="panel-badge" style={{ background: "rgba(245,158,11,0.15)", color: "var(--accent-yellow)", cursor: "pointer" }}
                onClick={() => setShowLLMModal(true)}>{t("llm.not_configured")}</span>
            )}
          </div>
          <div style={{ display: "flex", gap: 4, alignItems: "center" }}>
            <button className="btn btn-sm" onClick={() => setShowLLMModal(true)} title={t("llm.title")}>
              <Settings size={12} />
            </button>
            <button className="btn btn-sm" onClick={handleGenerate} disabled={generating}
              style={{ opacity: llmConfigured ? 1 : 0.5 }}>
              <RefreshCw size={12} className={generating ? "spinning" : ""} />
              {generating ? t("brief.generating") : t("brief.generate")}
            </button>
            {brief && (
              <button
                className={`btn btn-sm ${pushResult === "success" ? "btn-push-ok" : pushResult === "fail" ? "btn-push-fail" : ""}`}
                onClick={handlePush}
                disabled={pushing}
                style={{ transition: "all 0.3s ease" }}
              >
                {pushing ? (
                  <><RefreshCw size={12} className="spinning" /> {t("brief.pushing")}</>
                ) : pushResult === "success" ? (
                  <><Check size={12} /> {t("brief.pushed")}</>
                ) : pushResult === "fail" ? (
                  <><AlertTriangle size={12} /> {t("brief.push_fail")}</>
                ) : (
                  <><Send size={12} /> {t("brief.push_tg")}</>
                )}
              </button>
            )}
          </div>
        </div>
        <div className="panel-body">
          {loading ? <div className="loading-spinner"><div className="spinner" /></div>
          : brief ? (
            <>
              <div className="brief-content">{brief.content}</div>
              <div className="brief-meta">{t("brief.generated_at")} {new Date(brief.generated_at).toLocaleString()} | {brief.headlines_used} {t("brief.headlines_analyzed")}</div>
            </>
          ) : (
            <div className="empty-state">
              <Brain /><p>{t("brief.no_brief")}</p>
              <p style={{ fontSize: 11 }}>{llmConfigured ? t("brief.no_brief_hint") : t("llm.hint")}</p>
              {llmConfigured ? (
                <button className="btn btn-primary" onClick={handleGenerate} disabled={generating} style={{ marginTop: 8 }}>
                  <RefreshCw size={12} />{t("brief.generate_now")}
                </button>
              ) : (
                <button className="btn btn-primary" onClick={() => setShowLLMModal(true)} style={{ marginTop: 8 }}>
                  <Settings size={12} />{t("llm.title")}
                </button>
              )}
            </div>
          )}
        </div>
      </div>

      {showLLMModal && (
        <LLMModal onClose={() => setShowLLMModal(false)} onSaved={checkLLM} />
      )}
    </>
  );
}
