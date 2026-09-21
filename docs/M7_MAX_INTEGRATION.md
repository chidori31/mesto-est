# M7 · MAX mini-app integration

Official documentation rechecked **2026-09-16**. Local code integration is complete;
real MAX mobile/web launch is **NOT RUN**, no configured live mini-app environment available.

| Capability | Official source | Implemented / limitation |
|---|---|---|
| Launch from bot | [Introduction](https://dev.max.ru/docs/webapps/introduction) | Register HTTPS `/miniapp/` URL in bot settings and enable native launch button. No guessed `open_app` JSON fields. |
| Bridge | [MAX Bridge](https://dev.max.ru/docs/webapps/bridge) | Official `https://st.max.ru/js/max-web-app.js`, `window.WebApp.initData`. Missing data closes access. No undocumented ready/expand. |
| Authentication | [Validation](https://dev.max.ru/docs/webapps/validation) | Two HMAC-SHA256 operations on backend, constant-time compare, decode once, signed `user.id`. Bot token never sent to frontend. |
| Freshness | [Bridge: initData](https://dev.max.ru/docs/webapps/bridge) | MAX recommends 1 hour; enforced3600s. Future tolerance30s is our policy, not a MAX guarantee. |
| Start parameter | [Introduction](https://dev.max.ru/docs/webapps/introduction) | `https://max.ru/<botName>?startapp=b_<32hex-booking-id>`; signed backend start_param is a route hint only. Owner still checked. Standard native button opens list. |
| Platform | [Bridge](https://dev.max.ru/docs/webapps/bridge) | ios/android/desktop/web allowlist; untrusted presentation metadata. Responsive CSS, no native-only storage/scanner. |
| Return to chat | [Bridge: openMaxLink](https://dev.max.ru/docs/webapps/bridge) | Configured `MAX_BOT_USERNAME`; documented openMaxLink, ordinary MAX link fallback. No URL derived from arbitrary user input. |
| MAX UI | [MAX UI](https://dev.max.ru/ui) | Reviewed. Semantic HTML/CSS chosen for three small screens; no large design system. |

## Registration when live access is available

1. Build frontend; serve it from backend origin under `/miniapp/` over HTTPS.
2. Configure backend MAX_BOT_TOKEN and MAX_BOT_USERNAME through private environment.
3. In official bot settings register that URL and enable the native mini-app launch button.
4. Open from bot in mobile and web MAX; verify signed own bookings, detail, pass shell,
   expiry/reopen, return to chat and optional booking deeplink. Record client versions.
5. Do not add embedding restrictions such as `X-Frame-Options: DENY` at the reverse proxy.
   HTTPS deployment and real-client verification remain future environment work.

The local browser test replaces the Bridge script and API with explicit fixtures. Its
screenshots show synthetic DEMO data. It proves layout/navigation only. Backend authentication
and ownership are independently exercised against real PostgreSQL with synthetic signatures.
No external login, event catalog, QR issuance, camera or check-in implemented in M7.
