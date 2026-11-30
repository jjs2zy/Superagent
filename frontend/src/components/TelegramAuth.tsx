import { useState, useEffect, useCallback } from "react";
import { Shield, CheckCircle, XCircle, Loader, Lock, Phone, Radio } from "lucide-react";
import { useLocale } from "../i18n";

interface AuthStatus {
  state: string;
  running: boolean;
  error: string;
  has_session: boolean;
  configured: boolean;
  phone: string;
  channels: string[];
  channels_count: number;
}

export default function TelegramAuth() {
  const [status, setStatus] = useState<AuthStatus | null>(null);
  const [codeSent, setCodeSent] = useState(false);
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState("");
  const [needPassword, setNeedPassword] = useState(false);
  const { t } = useLocale();

  const fetchStatus = useCallback(async () => {
    try { const res = await fetch("/api/telegram/auth"); const d = await res.json(); setStatus(d); if (d.state === "authenticated") { setCodeSent(false); setNeedPassword(false); } } catch {}
  }, []);

  useEffect(() => { fetchStatus(); const i = setInterval(fetchStatus, 10000); return () => clearInterval(i); }, [fetchStatus]);

  const requestCode = async () => {
    setLoading(true); setMessage("");
    try {
      const res = await fetch("/api/telegram/auth/request-code", { method: "POST" });
      const d = await res.json();
      if (d.success) { setMessage(d.already_authorized ? t("tg_auth.already_auth") : t("tg_auth.code_sent")); setCodeSent(!d.already_authorized); await fetchStatus(); }
      else setMessage(d.error || "Failed");
    } catch { setMessage("Failed"); } finally { setLoading(false); }
  };

  const submitCode = async (codeOverride?: string) => {
    const val = (codeOverride || code).trim(); if (!val) return;
    setLoading(true); setMessage("");
    try {
      const res = await fetch(`/api/telegram/auth/verify-code?code=${encodeURIComponent(val)}`, { method: "POST" });
      const d = await res.json();
      if (d.success) { setMessage(t("tg_auth.auth_success")); setCode(""); setCodeSent(false); }
      else if (d.need_password) { setMessage(t("tg_auth.2fa_hint")); setNeedPassword(true); }
      else setMessage(d.error || "Failed");
      await fetchStatus();
    } catch { setMessage("Failed"); } finally { setLoading(false); }
  };

  const submitPassword = async () => {
    if (!password.trim()) return; setLoading(true); setMessage("");
    try {
      const res = await fetch(`/api/telegram/auth/verify-password?password=${encodeURIComponent(password)}`, { method: "POST" });
      const d = await res.json();
      if (d.success) { setMessage(t("tg_auth.auth_success")); setPassword(""); setNeedPassword(false); setCodeSent(false); }
      else setMessage(d.error || "Failed");
      await fetchStatus();
    } catch { setMessage("Failed"); } finally { setLoading(false); }
  };

  if (!status) return null;

  const isAuth = status.state === "authenticated";
  const isRunning = status.running;
  const notConfigured = !status.configured;
  const showSendBtn = !notConfigured && !isAuth && !codeSent && !needPassword;
  const showCodeInput = !notConfigured && !isAuth && codeSent && !needPassword;
  const showPwdInput = !notConfigured && !isAuth && needPassword;

  return (
    <div style={{
      padding: "8px 24px",
      background: isAuth ? "rgba(16,185,129,0.05)" : notConfigured ? "rgba(100,116,139,0.05)" : "rgba(245,158,11,0.07)",
      borderBottom: "1px solid var(--border)",
      display: "flex", alignItems: "center", gap: 12, flexWrap: "wrap", minHeight: 44,
    }}>
      {/* Status */}
      <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
        {isAuth ? <CheckCircle size={15} color="var(--accent-green)" />
          : notConfigured ? <XCircle size={15} color="var(--text-muted)" />
          : <Shield size={15} color="var(--accent-yellow)" />}
        <span style={{ fontSize: 13, fontWeight: 600 }}>
          Telegram {isAuth ? (isRunning ? t("tg_auth.live_monitoring") : t("tg_auth.connected")) : notConfigured ? t("tg_auth.not_configured") : t("tg_auth.not_logged_in")}
        </span>
        {isAuth && (
          <span style={{ fontSize: 11, color: "var(--text-muted)" }}>
            {status.channels_count} {t("tg_auth.channels")} · {status.phone}
          </span>
        )}
        {isAuth && isRunning && (
          <span style={{ fontSize: 11, color: "var(--accent-green)", display: "flex", alignItems: "center", gap: 3 }}>
            <Radio size={11} /> Live
          </span>
        )}
      </div>

      {/* Actions — right aligned */}
      <div style={{ marginLeft: "auto", display: "flex", alignItems: "center", gap: 8 }}>
        {notConfigured && (
          <span style={{ fontSize: 11, color: "var(--text-muted)" }}>{t("tg_auth.configure_hint")}</span>
        )}

        {showSendBtn && (
          <button className="btn btn-primary btn-sm" onClick={requestCode} disabled={loading}>
            {loading ? <Loader size={12} className="spinning" /> : <Phone size={12} />}
            {t("tg_auth.send_code")}
          </button>
        )}

        {showCodeInput && (
          <>
            <span style={{ fontSize: 12, color: "var(--text-secondary)" }}>{t("tg_auth.enter_code")}</span>
            <input type="text" placeholder="•••••" value={code}
              onChange={(e) => { const v = e.target.value.replace(/\D/g, ""); setCode(v); if (v.length >= 5) setTimeout(() => submitCode(v), 100); }}
              maxLength={6} disabled={loading} autoFocus
              style={{ width: 90, background: "var(--bg-secondary)", border: `1px solid ${loading ? "var(--accent-yellow)" : "var(--accent-blue)"}`, borderRadius: 6, padding: "4px 8px", color: "var(--text-primary)", fontSize: 16, textAlign: "center", letterSpacing: 4, fontWeight: 700, outline: "none" }}
            />
            {loading ? <Loader size={14} className="spinning" color="var(--accent-yellow)" />
              : <button className="btn btn-sm" onClick={() => { setCodeSent(false); setMessage(""); setCode(""); }}>{t("tg_auth.cancel")}</button>}
          </>
        )}

        {showPwdInput && (
          <>
            <span style={{ fontSize: 12, color: "var(--text-secondary)" }}>{t("tg_auth.2fa_password")}</span>
            <input type="password" placeholder="Password" value={password}
              onChange={(e) => setPassword(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && submitPassword()} autoFocus
              style={{ width: 150, background: "var(--bg-secondary)", border: "1px solid var(--accent-blue)", borderRadius: 6, padding: "4px 8px", color: "var(--text-primary)", fontSize: 13, outline: "none" }}
            />
            <button className="btn btn-primary btn-sm" onClick={submitPassword} disabled={loading || !password}>
              {loading ? <Loader size={12} className="spinning" /> : <Lock size={12} />} {t("tg_auth.submit")}
            </button>
          </>
        )}

        {message && <span style={{ fontSize: 11, color: "var(--accent-yellow)" }}>{message}</span>}
      </div>
    </div>
  );
}
