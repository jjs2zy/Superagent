const BASE = "";

export interface FeishuStatus {
  app_configured: boolean;
  chat_configured: boolean;
  chat_id: string;
  configured: boolean;
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) throw new Error(`API error: ${res.status}`);
  return res.json();
}

export const api = {
  getNews: (limit = 100, category = "", offset = 0) =>
    request<{ items: unknown[]; total: number }>(
      `/api/news?limit=${limit}&category=${encodeURIComponent(category)}&offset=${offset}`
    ),

  getMarkets: () => request<{ quotes: unknown[] }>("/api/markets"),

  refreshMarkets: () => request<{ status: string }>("/api/markets/refresh", { method: "POST" }),

  getTelegram: (limit = 100) =>
    request<{ messages: unknown[]; monitor_active: boolean }>(`/api/telegram?limit=${limit}`),

  getAlerts: () => request<{ rules: unknown[] }>("/api/alerts"),

  createAlert: (rule: unknown) =>
    request<{ status: string; rule: unknown }>("/api/alerts", {
      method: "POST",
      body: JSON.stringify(rule),
    }),

  deleteAlert: (id: string) =>
    request<{ status: string }>(`/api/alerts/${id}`, { method: "DELETE" }),

  getBrief: () => request<{ brief: unknown }>("/api/brief"),

  generateBrief: () =>
    request<{ brief: unknown }>("/api/brief/generate", { method: "POST" }),

  sendTelegram: (text: string, chatId = "") =>
    request<{ sent: boolean }>(`/api/telegram/send?text=${encodeURIComponent(text)}&chat_id=${chatId}`, {
      method: "POST",
    }),

  sendBriefTelegram: () =>
    request<{ sent: boolean }>("/api/telegram/send-brief", { method: "POST" }),

  sendMarketTelegram: () =>
    request<{ sent: boolean }>("/api/telegram/send-market", { method: "POST" }),

  // Generic push endpoints (all enabled channels, or one named channel)
  sendPush: (text: string, channel = "") =>
    request<{ sent: boolean; channels?: Record<string, boolean>; error?: string }>(
      `/api/push/send?text=${encodeURIComponent(text)}&channel=${encodeURIComponent(channel)}`,
      { method: "POST" },
    ),

  sendBriefPush: () =>
    request<{ sent: boolean; error?: string }>("/api/push/send-brief", { method: "POST" }),

  sendMarketPush: () =>
    request<{ sent: boolean; error?: string }>("/api/push/send-market", { method: "POST" }),

  // Feishu
  saveFeishuConfig: (body: { app_id?: string; app_secret?: string; chat_id?: string }) =>
    request<{ status: string; feishu: FeishuStatus }>("/api/config/feishu", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  testFeishu: () =>
    request<{ sent: boolean; error?: string; chat_check?: Record<string, unknown> }>("/api/feishu/test", {
      method: "POST",
    }),

  getStats: () => request<Record<string, unknown>>("/api/stats"),

  getFeeds: () => request<{ feeds: Record<string, unknown[]> }>("/api/config/feeds"),

  getKeywords: () => request<{ keywords: string[] }>("/api/config/keywords"),
};
