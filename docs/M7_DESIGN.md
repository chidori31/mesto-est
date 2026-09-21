# M7 — MAX mini-app plan and source decisions

2026-09-16. Scope authorized by M7: React/TypeScript/Vite, own bookings/detail/pass shell,
MAX initData auth and explicitly gated local DEV auth. No catalog, check-in/QR issuance,
independent login/product, deployment or M8.

Official sources checked fresh:
- https://dev.max.ru/docs/webapps/validation — split pairs at first '=', decode values once,
  exclude hash, sorted LF canonical string; HMAC(WebAppData,bot_token) then HMAC(key,canonical).
- https://dev.max.ru/docs/webapps/bridge — CDN max-web-app.js, window.WebApp.initData;
  initDataUnsafe is not authentication. user.id; auth_date seconds, recommended1hour;
  platform ios/android/desktop/web, openMaxLink. No undocumented ready()/expand() assumed.
- https://dev.max.ru/docs/webapps/introduction — HTTPS app registered to bot, native launch
  button in bot chat; ?startapp=<payload> routing. No independent external web login.
- https://dev.max.ru/docs-api — open_app is available; no guessed button schema used.
- https://dev.max.ru/ui — current React18+ component library supports mobile themes.
  For three small screens choose semantic HTML/CSS, no large design-system dependency.

Decisions:
1. Raw initData in X-Max-Init-Data header, memory only, same-origin API. Reject duplicate keys,
   malformed encoding, tamper, missing/wrong user, stale/future; preserve literal '+' per
   documented decodeURIComponent algorithm. Freshness<=3600s, future skew<=30s (project policy).
2. Read-only mini-app: owner-scoped bookings/history, details including venue/time/instructions,
   pass shell with existing status only, never pass token/QR. Management remains in bot.
3. Backend default APP_ENV=production. DEV requires explicit development flag, loopback bind,
   disposable _dev/_test DB, separate secret>=32 chars, server-fixed MAX user, no MAX bot token,
   loopback request, no forwarded headers. Frontend DEV form only Vite dev mode+explicit flag;
   production build rejects flag. No client-supplied trusted user_id.
4. Frontend lives at /miniapp/, uses MAX Bridge; ordinary browser without initData fails closed.
   Registered bot launch button is documented setup boundary until real bot access is available.
5. Loading/empty/error/expired/cancelled states, mobile-first responsive layout and accessible
   keyboard controls; no native storage/scanner dependency. Web/mobile simulation separated
   from NOT RUN live MAX environment.

Verification: backend TDD auth vectors + real PG ownership, TypeScript/ESLint/Vitest/build,
responsive browser smoke where available, full backend regression and independent security review.
