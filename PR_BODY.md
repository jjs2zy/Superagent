This is by an automated agent, not a human.

## What

Installs **liang9733/finance_monitor** (upstream `main`, commit `3b59d0b`) into `jjs2zy/Superagent` as the repository root — the repository was empty — and **adds Feishu (飞书) push notifications** alongside the existing Telegram push.

The upstream project only pushed alerts to Telegram. With this change, keyword alerts, market snapshots and AI briefs can be delivered to a Feishu chat through a self-built bot app.

## Changes

**Backend**
- `backend/feishu_bot.py` (new): `tenant_access_token` auth with caching/refresh, Markdown-subset → Feishu rich-text `post` conversion (bold/italic/code/links), content chunking under the 30 KB message limit, idempotent sends (`uuid`), senders for alerts, market snapshot and daily brief, plus a chat-visibility check.
- `backend/alert_service.py`: alerts are built once as platform-neutral Markdown and fanned out to every enabled channel (`PUSH_CHANNELS=telegram,feishu`); min-level / quiet-hours / rate-limit gates apply to all channels. Feishu is silently skipped (with a warning) when unconfigured.
- `backend/telegram_bot.py`: Telegram HTML renderer now supports `[label](url)` links so the shared Markdown renders correctly on both channels.
- `backend/main.py`:
  - `PUSH_MARKET_CRON` / `PUSH_DAILY_BRIEF_CRON` are now actually scheduled (they were defined but never used); daily brief is generated on demand when enabled.
  - `GET/POST /api/config/push` report/accept `channels`, plus `telegram_configured` and a `feishu` status block (secrets never returned).
  - New: `POST /api/config/feishu`, `POST /api/feishu/test`, `POST /api/feishu/send-market`, `POST /api/push/send|send-brief|send-market`. Legacy `/api/telegram/*` endpoints keep working.
  - Optional bot commands (`status`, `push`) received over the Feishu WebSocket long connection (`lark-oapi`), isolated in its own thread with retry/auth-error back-off; pushes never depend on it.
- `config.py` / `database.py`: `FEISHU_APP_ID`, `FEISHU_APP_SECRET`, `FEISHU_CHAT_ID`, `FEISHU_API_BASE`, `PUSH_CHANNELS`, persisted through the settings table and `.env` writer.

**Frontend**
- Push settings panel: channel selector (Telegram / Feishu with readiness dots), warnings per channel, Feishu credentials form (App ID / Secret / target chat `oc_...` or `user:<open_id>`) with save and “send test message”, editable schedule inputs for the automatic market snapshot / daily brief.
- Alerts panel wording, TG push buttons on market/brief panels now push to all enabled channels, status bar shows the enabled channels.

**Installation / ops**
- `start.sh`: builds the frontend bundle and lets the backend serve it (no Node dev server needed in production); portable `PIP_CACHE_DIR`/`TMPDIR` under the project (host `/dev/shm` is 64 MB); idempotent.
- `.env.example` + README: Feishu setup steps (bot capability, `im:message:send_as_bot` scope, long-connection events for commands, chat id).
- Fixed two pre-existing TypeScript errors (React 19 `useRef` typing) that made `npm run build` fail; added missing i18n keys.

## Verification

- `frontend`: `npm run build` (tsc + vite) passes.
- Backend booted (`uvicorn main:app`) and exercised: `/api/config/push` (channels persist + round-trip), `/api/config/feishu`, `/api/feishu/test`, `/api/push/send` — all behave as designed, and Feishu failures are reported without raising.
- Unit checks of the Feishu renderer (bold/italic/code/link → post elements, `**` markers stripped), payload chunking under the size limit, Telegram link rendering, channel fan-out (Telegram + Feishu, Feishu skipped when unconfigured), rate-limit gate and cron parsing.
- End-to-end Feishu delivery was **not** verified against the real API: no Feishu app credentials are available here (`tenant_access_token` returns `10003` for dummies). To finish the setup, create the bot app, put the credentials in the settings panel and press **发送测试消息**.

## Visual evidence (UI change)

Same scenario (Settings view, zh locale, 1440×1000, dark theme, clean DB), baseline vs this branch.

| Revision | Capture |
| --- | --- |
| Baseline — upstream `3b59d0b` frontend, Telegram-only push panel | `docs/feishu/before-settings.png` |
| After — this branch | `docs/feishu/after-settings.png` |

![Before / After](https://github.com/jjs2zy/Superagent/blob/agent/finance-monitor-setup-7443e415da5e/docs/feishu/settings-before-after.png?raw=true)

The panel grows taller than the viewport; `docs/feishu/after-settings-panel.png` shows the full panel.

## Notes / limitations

- The merged tree is an initial import of a third-party project; a person merges this PR.
- Feishu sends require the bot app to be published and added to the target chat; `FEISHU_CHAT_ID=user:<open_id>` targets a DM instead.
