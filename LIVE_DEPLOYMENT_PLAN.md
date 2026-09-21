# M16 — план live deployment и проверки MAX

**20.09.2026 — mini-app подключили:** пользователь подтвердил подключение организаторами. Ожидание привязки снято; дальнейшая реальная проверка запуска B, signed initData/Bridge, pass/check-in и mobile/web — [текущий live report](M16_MAX_E2E_REPORT.md). Указания ниже об ожидании подключения отражают прежний этап; M16 целиком ещё не завершён.

## Текущий план по официальному ответу организаторов — 19.09.2026

**Hosting организаторы не предоставляют. Отдельного hackathon API нет.** Действующий target — собственный VPS `147.45.216.95` (2 vCPU / 4 GB): nginx HTTPS → FastAPI + production React `/miniapp/`, PostgreSQL и full worker. Railway не требуется и не является remaining blocker.

**MINI_APP_SUBMISSION_URL: https://147.45.216.95/miniapp/** — проверен извне по trusted HTTPS; production HTML/JS/CSS, health/readiness и стандартный MAX Bot API работают. [Свежий отчёт и команды](M16_ORGANIZER_UPDATE.md).

1. **BEFORE ORGANIZER CONNECTION — PASS:** собственный HTTPS hosting, backend/DB/worker, webhook, standard Bot API, real inbound/outbound bot flow. DATA-API SCHEMA STATUS: **CONFIRMED FROM ORGANIZER REFERENCE**, [source](https://gitverse.ru/stasnorman/example-data-api), версия 1.0.
2. Пользователь передаёт один указанный URL **через официальную форму**; URL формы не предоставлен и не выдумывается. Затем организаторы прикрепляют mini-app к выданному `t728_hakaton_max_bot`.
3. **AFTER ORGANIZER CONNECTION — NOT VERIFIED:** launch из MAX, настоящий signed initData/Bridge, mobile/web, pass/check-in и manual fallback. После этого репетиции, актуализация итоговых материалов и final freeze.

Ожидания Railway access / organizer VPS / separate hackathon API исключены. Секреты закрыты, текущая booking B сохранена. [Чеклист действий](docs/LIVE_MAX_VERIFICATION.md).

## Действующий runtime и эксплуатация

| Компонент | Развёртывание |
|---|---|
| Reverse proxy | Host nginx, public trusted HTTPS 443, HTTP-01 renewal на 80 |
| Backend + React | FastAPI container, production Vite bundle `/miniapp/`, bind только loopback 8088 |
| PostgreSQL | Persistent volume, internal Docker network, без публичного DB порта |
| Migrations | One-shot `alembic upgrade head` до старта API; head `0003_worker` |
| Worker | Отдельный full worker: inbox/outbox/expiration, после готовности API/DB |
| Auth | Стандартный MAX signed initData + server-side membership; DEV auth выключен |
| MAX | Выданный bot, одна действующая webhook subscription; никакого отдельного hackathon API |

Runtime уже развёрнут. Для текущего handoff ничего пересобирать или перезапускать не требуется. Команды старта/диагностики/renewal/rollback и имена секретов — [VPS runbook](deploy/vps/README.md). Значения секретов остаются в `/etc/mesto-est/`, вне публичного repository и frontend. Amnezia 300/UDP и x-ui 20530/TCP сохраняются.

## Данные и реальные роли

Тестовая DEMO организация и venue уже существуют. A/B — разные реальные MAX identities; A также имеет scoped coordinator membership. Основной bot flow A booking → B waiting → A cancel → B accept уже проверен. Текущая booking B CONFIRMED и pass сохраняются для следующего mini-app этапа.

Не использовать offline seed/reset или synthetic MAX IDs в production. Новые DATA-API/репетиционные session создаются отдельно через существующий процесс, с будущим starts_at и capacity=1; текущая запись B не сбрасывается. [DATA-API prerequisites](docs/submission/DATA_API_RUNBOOK.md).

## Final submission freeze

После организаторской привязки выполнить AFTER checklist на реальных mobile/web клиентах, зафиксировать реальные результаты и версии, проверить pass/check-in и повторы. Затем обновить технический слайд/документы, проверить отсутствие секретов, создать окончательный source archive+checksum. Исторические M14/M15 evidence и архивы не подменяют итоговый live результат. Новый product scope и M17 не начинаются.

Предыдущие подготовительные этапы отражены как история в [LIVE_DEPLOYMENT_REPORT.md](LIVE_DEPLOYMENT_REPORT.md) и [FINAL_TECHNICAL_REPORT.md](FINAL_TECHNICAL_REPORT.md). Их старые списки доступа не являются текущими prerequisite.
