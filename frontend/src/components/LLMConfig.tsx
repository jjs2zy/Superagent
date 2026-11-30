import { useState, useEffect } from "react";
import { Brain, Save, CheckCircle, Eye, EyeOff } from "lucide-react";
import { useLocale } from "../i18n";

interface LLMStatus {
  api_key: boolean;
  api_key_preview: string;
  base_url: string;
  model: string;
}

const PRESETS = [
  { label: "OpenAI", base_url: "https://api.openai.com/v1", models: ["gpt-4o-mini", "gpt-4o", "gpt-4-turbo", "gpt-3.5-turbo"] },
  { label: "DeepSeek", base_url: "https://api.deepseek.com/v1", models: ["deepseek-chat", "deepseek-reasoner"] },
  { label: "Ollama (local)", base_url: "http://localhost:11434/v1", models: ["llama3.1:8b", "qwen2.5:7b", "mistral:7b"] },
  { label: "Groq", base_url: "https://api.groq.com/openai/v1", models: ["llama-3.3-70b-versatile", "mixtral-8x7b-32768"] },
  { label: "OpenRouter", base_url: "https://openrouter.ai/api/v1", models: ["google/gemini-2.0-flash-001", "anthropic/claude-3.5-sonnet"] },
  { label: "Custom", base_url: "", models: [] },
];

export default function LLMConfig() {
  const [status, setStatus] = useState<LLMStatus | null>(null);
  const [apiKey, setApiKey] = useState("");
  const [baseUrl, setBaseUrl] = useState("");
  const [model, setModel] = useState("");
  const [showKey, setShowKey] = useState(false);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [selectedPreset, setSelectedPreset] = useState("");
  const { t } = useLocale();

  useEffect(() => {
    fetch("/api/config/llm").then((r) => r.json()).then((d) => {
      setStatus(d);
      setBaseUrl(d.base_url || "");
      setModel(d.model || "");
      const match = PRESETS.find((p) => p.base_url === d.base_url);
      setSelectedPreset(match ? match.label : "Custom");
    }).catch(() => {});
  }, []);

  const handlePresetChange = (label: string) => {
    setSelectedPreset(label);
    const preset = PRESETS.find((p) => p.label === label);
    if (preset && preset.base_url) {
      setBaseUrl(preset.base_url);
      if (preset.models.length > 0) setModel(preset.models[0]);
    }
  };

  const handleSave = async () => {
    setSaving(true);
    setMessage("");
    try {
      const params = new URLSearchParams();
      if (apiKey) params.set("api_key", apiKey);
      if (baseUrl) params.set("base_url", baseUrl);
      if (model) params.set("model", model);

      const res = await fetch(`/api/config/llm?${params.toString()}`, { method: "POST" });
      const data = await res.json();
      if (data.status === "ok") {
        setMessage(t("llm.saved"));
        setApiKey("");
        const refreshed = await fetch("/api/config/llm").then((r) => r.json());
        setStatus(refreshed);
      }
    } catch {
      setMessage(t("llm.save_failed"));
    } finally {
      setSaving(false);
    }
  };

  const currentPreset = PRESETS.find((p) => p.label === selectedPreset);
  const hasChanges = apiKey || baseUrl !== (status?.base_url || "") || model !== (status?.model || "");

  return (
    <div className="panel">
      <div className="panel-header">
        <div className="panel-title">
          <Brain size={16} />
          {t("llm.title")}
          <span className="panel-badge" style={{
            background: status?.api_key ? "rgba(16,185,129,0.15)" : "rgba(245,158,11,0.15)",
            color: status?.api_key ? "var(--accent-green)" : "var(--accent-yellow)",
          }}>
            {status?.api_key ? t("llm.configured") : t("llm.not_configured")}
          </span>
        </div>
      </div>
      <div className="panel-body" style={{ padding: 16, display: "flex", flexDirection: "column", gap: 14 }}>
        {/* Provider preset */}
        <div>
          <label style={{ fontSize: 12, color: "var(--text-muted)", marginBottom: 4, display: "block" }}>{t("llm.provider")}</label>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
            {PRESETS.map((p) => (
              <button
                key={p.label}
                className={`category-tab ${selectedPreset === p.label ? "active" : ""}`}
                onClick={() => handlePresetChange(p.label)}
                style={{ padding: "5px 12px" }}
              >
                {p.label}
              </button>
            ))}
          </div>
        </div>

        {/* API Key */}
        <div>
          <label style={{ fontSize: 12, color: "var(--text-muted)", marginBottom: 4, display: "block" }}>API Key</label>
          <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
            <input
              type={showKey ? "text" : "password"}
              placeholder={status?.api_key_preview || t("llm.key_placeholder")}
              value={apiKey}
              onChange={(e) => setApiKey(e.target.value)}
              style={{
                flex: 1, background: "var(--bg-secondary)", border: "1px solid var(--border)",
                borderRadius: 6, padding: "8px 12px", color: "var(--text-primary)", fontSize: 13, outline: "none",
              }}
            />
            <button className="btn btn-sm" onClick={() => setShowKey(!showKey)} title={showKey ? "Hide" : "Show"}>
              {showKey ? <EyeOff size={14} /> : <Eye size={14} />}
            </button>
          </div>
          {status?.api_key && !apiKey && (
            <div style={{ fontSize: 11, color: "var(--accent-green)", marginTop: 4 }}>
              <CheckCircle size={11} style={{ marginRight: 4 }} />
              {t("llm.key_set")} ({status.api_key_preview})
            </div>
          )}
        </div>

        {/* Base URL */}
        <div>
          <label style={{ fontSize: 12, color: "var(--text-muted)", marginBottom: 4, display: "block" }}>Base URL</label>
          <input
            type="text"
            value={baseUrl}
            onChange={(e) => setBaseUrl(e.target.value)}
            placeholder="https://api.openai.com/v1"
            style={{
              width: "100%", background: "var(--bg-secondary)", border: "1px solid var(--border)",
              borderRadius: 6, padding: "8px 12px", color: "var(--text-primary)", fontSize: 13, outline: "none",
            }}
          />
        </div>

        {/* Model */}
        <div>
          <label style={{ fontSize: 12, color: "var(--text-muted)", marginBottom: 4, display: "block" }}>{t("llm.model")}</label>
          {currentPreset && currentPreset.models.length > 0 ? (
            <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
              <select
                value={model}
                onChange={(e) => setModel(e.target.value)}
                style={{
                  flex: 1, background: "var(--bg-secondary)", border: "1px solid var(--border)",
                  borderRadius: 6, padding: "8px 12px", color: "var(--text-primary)", fontSize: 13, outline: "none",
                }}
              >
                {currentPreset.models.map((m) => <option key={m} value={m}>{m}</option>)}
              </select>
              <input
                type="text"
                value={model}
                onChange={(e) => setModel(e.target.value)}
                placeholder={t("llm.custom_model")}
                style={{
                  width: 160, background: "var(--bg-secondary)", border: "1px solid var(--border)",
                  borderRadius: 6, padding: "8px 12px", color: "var(--text-primary)", fontSize: 13, outline: "none",
                }}
              />
            </div>
          ) : (
            <input
              type="text"
              value={model}
              onChange={(e) => setModel(e.target.value)}
              placeholder={t("llm.custom_model")}
              style={{
                width: "100%", background: "var(--bg-secondary)", border: "1px solid var(--border)",
                borderRadius: 6, padding: "8px 12px", color: "var(--text-primary)", fontSize: 13, outline: "none",
              }}
            />
          )}
        </div>

        {/* Save button */}
        <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
          <button className="btn btn-primary" onClick={handleSave} disabled={saving || !hasChanges} style={{ padding: "8px 20px" }}>
            <Save size={14} />
            {saving ? t("llm.saving") : t("llm.save")}
          </button>
          {message && <span style={{ fontSize: 12, color: "var(--accent-green)" }}>{message}</span>}
        </div>

        {/* Hint */}
        <div style={{ fontSize: 11, color: "var(--text-muted)", lineHeight: 1.6, borderTop: "1px solid var(--border)", paddingTop: 12 }}>
          {t("llm.hint")}
        </div>
      </div>
    </div>
  );
}
