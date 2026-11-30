import { useEffect, useRef, useState, useCallback } from "react";
import type { WSMessage, NewsItem, MarketQuote, TelegramMessage } from "../types";

/* eslint-disable @typescript-eslint/no-explicit-any */
interface WSState {
  connected: boolean;
  news: NewsItem[];
  markets: MarketQuote[];
  telegramMessages: TelegramMessage[];
  secData: any | null;
  calendarData: any | null;
}

export function useWebSocket() {
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const [state, setState] = useState<WSState>({
    connected: false,
    news: [],
    markets: [],
    telegramMessages: [],
    secData: null,
    calendarData: null,
  });

  const connect = useCallback(() => {
    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const wsUrl = `${protocol}//${window.location.host}/ws`;

    const ws = new WebSocket(wsUrl);
    wsRef.current = ws;

    ws.onopen = () => {
      setState((s) => ({ ...s, connected: true }));
    };

    ws.onmessage = (event) => {
      try {
        const msg: WSMessage = JSON.parse(event.data);

        switch (msg.type) {
          case "news_update":
            setState((s) => {
              const incoming = msg.data as NewsItem[];
              const merged = incoming.concat(
                s.news.filter(
                  (n) => !incoming.find((d) => d.id === n.id)
                )
              );
              merged.sort((a, b) =>
                new Date(b.published).getTime() - new Date(a.published).getTime()
              );
              return { ...s, news: merged.slice(0, 500) };
            });
            break;

          case "market_update":
            setState((s) => ({ ...s, markets: msg.data as MarketQuote[] }));
            break;

          case "telegram_message":
            setState((s) => ({
              ...s,
              telegramMessages: [msg.data as TelegramMessage, ...s.telegramMessages].slice(0, 200),
            }));
            break;

          case "sec_update":
            setState((s) => ({ ...s, secData: msg.data }));
            break;

          case "calendar_update":
            setState((s) => ({ ...s, calendarData: msg.data }));
            break;
        }
      } catch {
        // ignore parse errors
      }
    };

    ws.onclose = () => {
      setState((s) => ({ ...s, connected: false }));
      reconnectTimer.current = setTimeout(connect, 3000);
    };

    ws.onerror = () => {
      ws.close();
    };
  }, []);

  useEffect(() => {
    connect();
    return () => {
      clearTimeout(reconnectTimer.current);
      wsRef.current?.close();
    };
  }, [connect]);

  const pingInterval = useRef<ReturnType<typeof setInterval> | undefined>(undefined);
  useEffect(() => {
    pingInterval.current = setInterval(() => {
      if (wsRef.current?.readyState === WebSocket.OPEN) {
        wsRef.current.send(JSON.stringify({ type: "ping" }));
      }
    }, 30000);
    return () => clearInterval(pingInterval.current);
  }, []);

  return state;
}
