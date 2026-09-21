# MAX integration: текущая сверка

Повторно проверено по официальным страницам 2026-09-16 в M14: [подробный review](../M14_MAX_SECURITY_REVIEW.md). Это document/code review, **REAL MAX SMOKE TEST: NOT VERIFIED — LIVE ENVIRONMENT REQUIRED**. Перед фактической подачей повторить сверку при изменении документации (PDF стр.15).

| Capability | Official source | Confirmed / implemented | Limitation |
|---|---|---|---|
| Bot API host/TLS | [API changelog](https://dev.max.ru/docs-api/changelog-api) | platform-api2.max.ru; проверяемый TLS, optional MAX_CA_BUNDLE | Официальный trust/CA нужен в live environment; не отключать verification |
| Send message | [POST messages](https://dev.max.ru/docs-api/methods/POST/messages) | Authorization header, user_id target, text + inline_keyboard | Реальная доставка не проверена; offline transport выключен |
| Webhook | [POST subscriptions](https://dev.max.ru/docs-api/methods/POST/subscriptions) | HTTPS, 200 acknowledgment, secret header; durable inbox до200 | MAX timeout/retry не заменяет app outbox; подписка внешняя |
| Incoming events | [Update](https://dev.max.ru/docs-api/objects/Update) | bot_started/stopped, message_created/callback normalized parser | Поддерживается личный диалог; неизвестные update types acknowledged/ignored |
| Mini-app launch | [Introduction](https://dev.max.ru/docs/webapps/introduction) | HTTPS app привязана к боту; startapp context | Не автономный внешний сервис; live URL ещё нужен |
| Bridge/platform | [Bridge](https://dev.max.ru/docs/webapps/bridge) | WebApp.initData; platform ios/android/desktop/web | Platform string не доказывает поддержку всех функций |
| Authentication | [Validation](https://dev.max.ru/docs/webapps/validation) | Backend HMAC WebAppData, не initDataUnsafe | Signed launch data нельзя публиковать; freshness1час соответствует рекомендации Bridge, future30s — app policy |
| QR reader | [Bridge code reader](https://dev.max.ru/docs/webapps/bridge) | Документирован fileSelect; код использует openCodeReader(false), только camera; feature detection | Нет обещания одинаковой camera capability на каждом клиенте; manual code всегда доступен |

Bot uses start payload `s_<uuidhex>`; mini-app recognizes own booking/check-in prefixes, never treats start context as authorization. Callback actions re-read domain state. MAX UI не добавлен: небольшой собственный mobile-first UI, без большого design system. Browser fixtures проверяют responsive/error states, но не реальную MAX web environment.

Transport policy в коде: timeout/network/429/retryable5xx→bounded backoff; arbitrary4xx terminal. Retry-After не используется без подтверждённого протокола. Network duplicates возможны после crash; business transitions защищены отдельно.
