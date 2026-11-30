import { Activity, Globe, Settings } from "lucide-react";
import { useLocale } from "../i18n";

interface HeaderProps {
  view: "dashboard" | "settings";
  onViewChange: (v: "dashboard" | "settings") => void;
}

export default function Header({ view, onViewChange }: HeaderProps) {
  const { locale, setLocale, t } = useLocale();

  return (
    <header className="header">
      <div className="header-left">
        <div
          className="header-logo"
          onClick={() => onViewChange("dashboard")}
          style={{ cursor: "pointer" }}
        >
          <Activity size={22} />
          {t("header.title")}
        </div>
        {view === "settings" && (
          <span style={{ fontSize: 12, color: "var(--text-muted)", marginLeft: 8 }}>/ {t("view.settings")}</span>
        )}
      </div>
      <div className="header-right">
        <button
          className="btn btn-sm"
          onClick={() => setLocale(locale === "zh" ? "en" : "zh")}
          title="Switch language"
          style={{ padding: "4px 8px", fontSize: 12 }}
        >
          <Globe size={13} />
          {locale === "zh" ? "EN" : "中文"}
        </button>
        <button
          className={`btn btn-sm ${view === "settings" ? "btn-primary" : ""}`}
          onClick={() => onViewChange(view === "settings" ? "dashboard" : "settings")}
          title={t("view.settings")}
          style={{ padding: "4px 8px", fontSize: 12 }}
        >
          <Settings size={13} />
        </button>
      </div>
    </header>
  );
}
