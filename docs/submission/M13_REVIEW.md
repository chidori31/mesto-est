# Adversarial documentation review — M13

## Что могло сорвать независимую проверку

| Найдено | Исправлено / доказательство |
|---|---|
| OpenAPI dict responses были `{}`, manual MAX authentication не отражалась | Metadata-only contract, safe error schema, auth headers,23 реальных operations; tests сначала3FAIL, затем3PASS |
| Schema обещала стандартный FastAPI422, приложение возвращает собственный envelope | ApiError с обязательными error.code/request_id и optional message; реальные HTTP tests |
| Dynamic201 create/check-in отсутствовали в metadata | 200/201 отражены, PostgreSQL flow проверяет оба |
| READMEs/architecture были накоплением M0–M12 и называли auth/worker будущими | Текущая архитектура переписана по кодовым границам; history отдельно; DOMAIN_API/SCHEMA синхронизированы |
| Scanner argument был описан true вместо фактического false | Документы исправлены: камера, без галереи; manual code |
| Короткий код ошибочно описан как30символов/49bits | Фактически32символа/50bits, исправлено |
| Blanket403 для GET /api/admin/organizations | Ordinary authenticated user получает200 items[]; metadata исправлена |
| Cancelled/expired pass описан как всегда rejected | Новый check-in отклоняется, исторический replay возвращается; уточнено |
| DATA-API мог подразумевать несуществующий GET offers | offer_id получается из bot callback; local test читает committed row как fixture observation, новый endpoint не создан |
| Seed уже содержит B WAITING | Join check ожидает200/idempotent, не201; demo не инсценирует новый join |
| Linux Playwright без CI выбирал отсутствующий msedge | README явно требует CI=true для Chromium; повторный Linux run7PASS |
| Route audit только app.routes видел0APIRoute при lazy routers FastAPI0.141 | Verifier разворачивает effective route contexts;23operations совпадают |
| README смешивал фиксированную capacity и занятые reservations | Уточнено C+A≤capacity, free=capacity−C−A |
| Ограничение webhook secret могло читаться как ограничение bot token |32–256 URL-safe относится только к MAX_WEBHOOK_SECRET; token выдаёт MAX |

## Ответы self-review

1. Запуск только по README: Docker up/build проверен, env не требуется; authenticated MAX UX явно требует внешний контур.
2. Все текущие команды/scripts существуют; рабочие cwd/env описаны. Отдельные неудачные диагностические вызовы сохранены в M13_REPORT.
3. OpenAPI ↔ actual routes:23=23; static/docs utility routes не business API.
4. DATA-API ↔ OpenAPI:14checks, paths/methods/auth/status/schema совпадают; ordered HTTP test проверяет все шаги.
5. Очевидные secrets не найдены Gitleaks + env/ignore review, отдельно проверены extracted PDF text и compiled frontend. Это предел automated scan, не математическое доказательство отсутствия любого секрета.
6. MAX adapter реализован; live MAX не объявлен проверенным. Timepad/Добро.рф/payment/Пушкинская карта отсутствуют явно.
7. Локальный A→B→pass→check-in проходит с real PostgreSQL; live timing85s — план, не измеренный live result.
8. Demo synthetic: dataset, README, PRODUCT, DEMO и каждый PDF slide.
9. DATA-API schema_version UNCONFIRMED; ORGANIZER INPUT REQUIRED; официальный validator NOT RUN.
10. Current commit отсутствует (unborn Git, no remote). Вместо выдуманного SHA подготовлен M13 source archive + checksum + per-file manifest; final freeze позже M14.

## Scope

Новых product features, endpoints, migration, production deployment и переписывания domain logic нет. M13 добавил только contract metadata, tests/verification tools и документацию. Независимый read-only reviewer проверил docs/code и OpenAPI; замечания сверены с исходниками и исправлены.
