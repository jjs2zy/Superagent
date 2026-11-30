import { useState, useEffect, useRef } from "react";
import { Database, CheckCircle, XCircle, KeyRound, Globe, Eye, EyeOff, Loader2, Check, X, Pencil } from "lucide-react";
import { useLocale } from "../i18n";

interface SourceInfo { configured: boolean; needs_key: boolean; key_preview: string }

type SaveState = "idle" | "saving" | "ok" | "fail";

const SOURCE_META: Record<string, { name: string; desc_en: string; desc_zh: string; url: string; free: string; param: string }> = {
  coingecko: { name: "CoinGecko", desc_en: "Crypto prices, market cap, 24h volume", desc_zh: "加密货币价格、市值、24h 成交量", url: "https://www.coingecko.com/", free: "No key", param: "" },
  binance: { name: "Binance", desc_en: "Crypto real-time prices, 24h stats", desc_zh: "加密货币实时价格、24h 统计", url: "https://www.binance.com/", free: "No key", param: "" },
  yfinance: { name: "Yahoo Finance", desc_en: "Indices, forex, commodities (fallback)", desc_zh: "指数、外汇、大宗商品（备用源）", url: "https://finance.yahoo.com/", free: "No key", param: "" },
  finnhub: { name: "Finnhub", desc_en: "US stocks real-time, ETFs", desc_zh: "美股实时行情、ETF", url: "https://finnhub.io/register", free: "60/min", param: "finnhub" },
  alphavantage: { name: "Alpha Vantage", desc_en: "Forex rates, global stocks", desc_zh: "外汇汇率、全球股票", url: "https://www.alphavantage.co/support/#api-key", free: "25/day", param: "alphavantage" },
  twelvedata: { name: "Twelve Data", desc_en: "Global indices, forex, crypto", desc_zh: "全球指数、外汇、加密货币", url: "https://twelvedata.com/register", free: "800/day", param: "twelvedata" },
  tushare: { name: "Tushare Pro", desc_en: "A-shares, HK stocks, CN indices", desc_zh: "A 股、港股、中国指数", url: "https://tushare.pro/register", free: "Free tier", param: "tushare" },
  tiingo: { name: "Tiingo", desc_en: "US stocks IEX real-time, crypto", desc_zh: "美股 IEX 实时、加密货币", url: "https://api.tiingo.com/", free: "1000/day", param: "tiingo" },
};

export default function DataSources() {
  const [sources, setSources] = useState<Record<string, SourceInfo>>({});
  const [expanded, setExpanded] = useState(true);
  const [editingKey, setEditingKey] = useState<string | null>(null);
  const [keyInput, setKeyInput] = useState("");
  const [showKey, setShowKey] = useState(false);
  const [saveState, setSaveState] = useState<SaveState>("idle");
  const resetTimer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const inputRef = useRef<HTMLInputElement>(null);
  const { locale, t } = useLocale();

  useEffect(() => {
    fetch("/api/sources").then((r) => r.json()).then((d) => setSources(d.sources || {})).catch(() => {});
  }, []);

  useEffect(() => {
    if (editingKey && inputRef.current) {
      inputRef.current.focus();
    }
  }, [editingKey]);

  const configured = Object.values(sources).filter((s) => s.configured).length;
  const total = Object.keys(sources).length;

  const startEdit = (key: string) => {
    setEditingKey(key);
    setKeyInput("");
    setShowKey(false);
    setSaveState("idle");
  };

  const cancelEdit = () => {
    setEditingKey(null);
    setKeyInput("");
    setShowKey(false);
    setSaveState("idle");
  };

  const saveKey = async (sourceKey: string) => {
    const param = SOURCE_META[sourceKey]?.param;
    if (!param || !keyInput.trim()) return;
    clearTimeout(resetTimer.current);
    setSaveState("saving");
    try {
      const res = await fetch(`/api/sources/keys?${param}=${encodeURIComponent(keyInput.trim())}`, { method: "POST" });
      const data = await res.json();
      if (data.sources) setSources(data.sources);
      setSaveState("ok");
      resetTimer.current = setTimeout(() => {
        setEditingKey(null);
        setKeyInput("");
        setSaveState("idle");
      }, 1200);
    } catch {
      setSaveState("fail");
      resetTimer.current = setTimeout(() => setSaveState("idle"), 2000);
    }
  };

  return (
    <div className="panel">
      <div className="panel-header" style={{ cursor: "pointer" }} onClick={() => setExpanded(!expanded)}>
        <div className="panel-title">
          <Database size={16} />{t("sources.title")}
          <span className="panel-badge" style={{ background: "rgba(6,182,212,0.15)", color: "var(--accent-cyan)" }}>{configured}/{total} {t("sources.active")}</span>
        </div>
        <span style={{ fontSize: 12, color: "var(--text-muted)" }}>{expanded ? t("sources.collapse") : t("sources.expand")}</span>
      </div>
      {expanded && (
        <div className="panel-body" style={{ padding: 8 }}>
          {Object.entries(SOURCE_META).map(([key, meta]) => {
            const info = sources[key];
            const active = info?.configured ?? false;
            const needsKey = info?.needs_key ?? false;
            const keyPreview = info?.key_preview || "";
            const desc = locale === "zh" ? meta.desc_zh : meta.desc_en;
            const isEditing = editingKey === key;
            return (
              <div key={key} style={{ borderBottom: "1px solid var(--border)" }}>
                <div style={{ display: "flex", alignItems: "center", gap: 10, padding: "8px 10px" }}>
                  {active ? <CheckCircle size={16} color="var(--accent-green)" /> : <XCircle size={16} color="var(--text-muted)" />}
                  <div style={{ flex: 1 }}>
                    <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                      <span style={{ fontSize: 13, fontWeight: 600 }}>{meta.name}</span>
                      {!needsKey && <span style={{ fontSize: 10, padding: "1px 5px", borderRadius: 4, background: "rgba(16,185,129,0.15)", color: "var(--accent-green)" }}>{t("sources.free")}</span>}
                      {needsKey && !active && <span style={{ fontSize: 10, padding: "1px 5px", borderRadius: 4, background: "rgba(245,158,11,0.15)", color: "var(--accent-yellow)", display: "flex", alignItems: "center", gap: 2 }}><KeyRound size={9} />{t("sources.need_key")}</span>}
                      {needsKey && active && (
                        <span style={{ fontSize: 10, padding: "1px 5px", borderRadius: 4, background: "rgba(16,185,129,0.15)", color: "var(--accent-green)", display: "flex", alignItems: "center", gap: 2 }}>
                          <Check size={9} />{t("sources.configured")}
                        </span>
                      )}
                      {needsKey && active && (
                        <span style={{ fontSize: 10, color: "var(--text-muted)", fontFamily: "monospace" }}>{keyPreview}</span>
                      )}
                    </div>
                    <div style={{ fontSize: 11, color: "var(--text-muted)", marginTop: 1 }}>{desc}</div>
                  </div>
                  <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
                    {needsKey && active && !isEditing && (
                      <button className="btn btn-sm" style={{ fontSize: 10 }} onClick={() => startEdit(key)}>
                        <Pencil size={10} />{t("sources.edit_key")}
                      </button>
                    )}
                    {needsKey && !active && !isEditing && (
                      <>
                        <button className="btn btn-sm btn-primary" style={{ fontSize: 10 }} onClick={() => startEdit(key)}>
                          <KeyRound size={10} />{t("sources.enter_key")}
                        </button>
                        <a href={meta.url} target="_blank" rel="noopener noreferrer" className="btn btn-sm" style={{ fontSize: 10, textDecoration: "none" }}>
                          <Globe size={10} />{t("sources.register")}
                        </a>
                      </>
                    )}
                  </div>
                </div>
                {isEditing && (
                  <div className="source-key-editor">
                    <div style={{ position: "relative", flex: 1 }}>
                      <input
                        ref={inputRef}
                        type={showKey ? "text" : "password"}
                        value={keyInput}
                        onChange={(e) => setKeyInput(e.target.value)}
                        placeholder={keyPreview || "sk-xxx..."}
                        onKeyDown={(e) => { if (e.key === "Enter") saveKey(key); if (e.key === "Escape") cancelEdit(); }}
                        className="source-key-input"
                      />
                      <button
                        className="source-key-eye"
                        onClick={() => setShowKey(!showKey)}
                        tabIndex={-1}
                      >
                        {showKey ? <EyeOff size={12} /> : <Eye size={12} />}
                      </button>
                    </div>
                    <button
                      className={`btn btn-sm source-key-save ${saveState === "ok" ? "tg-send-ok" : saveState === "fail" ? "tg-send-fail" : "btn-primary"}`}
                      onClick={() => saveKey(key)}
                      disabled={saveState === "saving" || !keyInput.trim()}
                    >
                      {saveState === "saving" ? <Loader2 size={12} className="spin" /> :
                       saveState === "ok" ? <><Check size={12} />{t("sources.saved")}</> :
                       saveState === "fail" ? <><X size={12} />{t("sources.save_fail")}</> :
                       t("sources.save")}
                    </button>
                    <button className="btn btn-sm" onClick={cancelEdit} style={{ fontSize: 10 }}>
                      <X size={12} />
                    </button>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
