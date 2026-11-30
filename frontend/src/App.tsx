import { useState, useMemo, useCallback } from "react";
import { LocaleContext, detectLocale, getTranslation } from "./i18n";
import type { Locale } from "./i18n";
import Header from "./components/Header";
import StatusBar from "./components/StatusBar";
import TelegramAuth from "./components/TelegramAuth";
import TelegramFeed from "./components/TelegramFeed";
import NewsFeed from "./components/NewsFeed";
import EventsFeed from "./components/EventsFeed";
import WorldBriefPanel from "./components/WorldBrief";
import KeywordMonitor from "./components/KeywordMonitor";
import AlertConfig from "./components/AlertConfig";
import PushConfig from "./components/PushConfig";
import MarketOverview from "./components/MarketOverview";
import SecFilings from "./components/SecFilings";
import EconomicCalendar from "./components/EconomicCalendar";
import DataSources from "./components/DataSources";
import { useWebSocket } from "./hooks/useWebSocket";

function AppContent() {
  const { connected, news, markets, telegramMessages, secData, calendarData } = useWebSocket();
  const [view, setView] = useState<"dashboard" | "settings">("dashboard");

  const alertCount = news.filter((n) => n.alert_level === "warning" || n.alert_level === "critical").length
    + telegramMessages.filter((m) => m.alert_level === "warning" || m.alert_level === "critical").length;

  return (
    <div className="app">
      <Header view={view} onViewChange={setView} />

      {view === "dashboard" && <TelegramAuth />}

      {view === "dashboard" ? (
        <main className="main-content">
          <TelegramFeed messages={telegramMessages} />
          <NewsFeed items={news} />
          <MarketOverview quotes={markets} />
          <div className="three-col-grid panel-full-width">
            <EventsFeed />
            <SecFilings data={secData} />
            <EconomicCalendar data={calendarData} />
          </div>
          <WorldBriefPanel />
        </main>
      ) : (
        <main className="main-content settings-grid">
          <PushConfig />
          <AlertConfig />
          <KeywordMonitor news={news} />
          <DataSources />
        </main>
      )}

      <StatusBar
        connected={connected}
        newsCount={news.length}
        marketCount={markets.length}
        telegramCount={telegramMessages.length}
        alertCount={alertCount}
      />
    </div>
  );
}

export default function App() {
  const [locale, setLocaleState] = useState<Locale>(detectLocale);
  const t = useMemo(() => getTranslation(locale), [locale]);
  const setLocale = useCallback((l: Locale) => {
    setLocaleState(l);
    localStorage.setItem("finance_monitor_locale", l);
  }, []);

  const ctx = useMemo(() => ({ locale, setLocale, t }), [locale, setLocale, t]);

  return (
    <LocaleContext.Provider value={ctx}>
      <AppContent />
    </LocaleContext.Provider>
  );
}
