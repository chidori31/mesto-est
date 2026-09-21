# M16 — проверки до и после подключения mini-app организаторами

**20.09.2026 — mini-app подключили:** пользователь подтвердил подключение организаторами. Ожидание привязки снято; дальнейшая реальная проверка запуска B, signed initData/Bridge, pass/check-in и mobile/web — [текущий live report](../M16_MAX_E2E_REPORT.md). Указания ниже об ожидании подключения отражают прежний этап; M16 целиком ещё не завершён.

Актуальный порядок, 20.09.2026. Приложение развёрнуто на собственном VPS пользователя, mini-app подключена организаторами. Android и MAX Web запуск проверены пользователем. Следующие шаги — оставшиеся live проверки и репетиции. Подготовка нового hosting/API или второго бота не требуется. Используются стандартные MAX Bot API и Bridge.

## Текущий статус и границы evidence

| Область | Зафиксированный результат |
|---|---|
| Собственный runtime | **PASS 19.09.2026 18:26:45 UTC**: PostgreSQL/backend healthy, full worker с recent ticks без recent failures, migration 0003_worker; [runtime evidence](submission/evidence/m16-vps-before-connection.json) |
| Адрес для формы | **PASS 19.09.2026 18:24:59 UTC**: trusted TLS, production mini-app HTML/JS/CSS, health/ready HTTP 200, OpenAPI parity; [внешняя проверка](submission/evidence/m16-vps-submission-url.json) |
| Бот | t728_hakaton_max_bot, выдан организаторами; реальные A/B и coordinator доступны, A совмещает роль coordinator своей DEMO organization |
| Реальное перераспределение в боте | **PASS по evidence 19.09.2026 09:37:07 UTC**: A CANCELLED/pass revoked, B CONFIRMED, offer ACCEPTED, waitlist FULFILLED; [снимок](submission/evidence/m16-vps-live-b-accepted.json) |
| B /status и detail | Скриншоты пользователя сопоставлены с БД **19.09.2026 12:07:56 UTC**; [evidence](submission/evidence/m16-vps-b-status-screenshots.json) |
| Подключение mini-app | **Подтверждено 20.09.2026** пользователем; прежний blocker «Нет мини-приложения для запуска» снят |
| Android mini-app | **PASS**: запуск, защищённый pass_view, QR/short code; real initData принят backend с DEV auth=false. [Evidence](submission/evidence/m16-vps-android-pass.json) |
| Android manual check-in | **PASS**: первый 201, повтор 200, один CheckIn; A видит «Пропуск уже использован», B видит USED. [Evidence](submission/evidence/m16-vps-android-checkin.json) |
| MAX Web mini-app | **PASS — USER REPORTED**: пользователь подтвердил запуск и экран использованного пропуска. Safe logs не идентифицируют платформу. Web coordinator/manual check-in проверяется отдельно. [Evidence](submission/evidence/m16-vps-web-pass.json) |
| Полный сценарий и репетиции | Передача места в боте и Android check-in доказаны отдельными шагами; две непрерывные репетиции с замером и оставшиеся live failure paths ещё **NOT VERIFIED** |
| DATA-API | **DATA-API SCHEMA STATUS: CONFIRMED FROM ORGANIZER REFERENCE** — [example-data-api](https://gitverse.ru/stasnorman/example-data-api), schema 1.0, pin 8504a6d9b39e6f652bce689d96e88538d7541c6b. [Structural/local HTTP PASS](submission/DATA_API_VERIFICATION.md); live authenticated DATA-API **NOT VERIFIED** |

Приведённые PASS относятся к указанным времени и scope. Read-only проверка до подключения не отправляла новые сообщения или callbacks, не меняла subscription и сама по себе не доказывала запуск mini-app. После подключения результаты записываются в [текущий live report](../M16_MAX_E2E_REPORT.md).

## BEFORE — выполненная подготовка до подключения (история)

### Пользователь и организаторы

1. Организаторам передаётся бот t728_hakaton_max_bot, решение «Место есть», URL mini-app **[https://147.45.216.95/miniapp/](https://147.45.216.95/miniapp/)**. Адрес формы берётся из сообщения организаторов; он здесь не выдумывается. Инструкция — [MAX_BOT_OWNER_ACTION.md](MAX_BOT_OWNER_ACTION.md).
2. Подключение подтверждено пользователем 20.09.2026 и последующим реальным запуском. Повторно отправлять форму или получать отдельное доказательство её отправки для продолжения не требуется.
3. Привязку выданного бота выполнили организаторы. Команде пользователя не требуется искать этот чужой бот в собственном MAX Business.

### Команда пользователя: проверенная готовность собственного VPS

- **Выполнено 19.09.2026 18:24:59 UTC:** /health, /ready, /openapi.json, /miniapp/ и JS/CSS вернули 200; public assets совпадают с production container. TLSv1.3, доверенный Let's Encrypt IP SAN certificate, срок на момент проверки — до 25.09.2026 11:56:09 UTC. Anonymous API → 401, webhook без secret → 403; ссылка на evidence выше.
- **Выполнено 19.09.2026 18:26:45–49 UTC:** PostgreSQL/backend healthy, migration 0003_worker, migrate exit 0, full worker работает; GET /me и GET /subscriptions → 200, ровно одна ожидаемая subscription без изменения. В БД 35 inbox DONE, 40 outbox SENT, B CONFIRMED=1/check-in=0. Health/ready не заменяют real mini-app auth.
- Сохранить production guards: APP_ENV=production, DEMO_MODE=false, DEV_AUTH_ENABLED=false; HTTPS завершается в nginx, PostgreSQL остаётся во внутренней сети. Полный worker работает без --expiration-only.
- Amnezia **UDP 300** сохранена, restart count 0; x-ui **TCP 20530** слушает порт по свежему runtime evidence. Не менять эти сервисы и не перезапускать Docker/VPN ради документации или привязки mini-app. Эксплуатационные команды — [VPS runbook](../deploy/vps/README.md).
- Сохранить текущую live booking B, его pass и историю. Новые сценарии DATA-API/репетиции готовить отдельно; не применять production demo reset или synthetic MAX IDs.
- Обеспечить доступность собственного VPS на время проверки. Hosting, БД и API предоставляет команда пользователя; от организаторов ожидается привязка выданного бота, а не сервер или новый API.

На этом этапе можно подтвердить HTTP-доступность static shell. Это ещё не успешный запуск mini-app в MAX и не real signed initData. Сообщения и формы этой документацией автоматически не отправляются.

## AFTER — после подтверждения организаторов

1. **Запуск из MAX.** Реальный пользователь открывает существующего бота и его кнопку mini-app. Проверить экран приложения, загрузку стандартного Bridge, наличие и серверную проверку собственного signed initData. При ошибке сохранить текст, время и версию клиента; не включать DEV auth и не подменять проверку внешним браузером.
2. **B и пропуск.** Открыть существующую подтверждённую запись B в mini-app, проверить состояние и pass UI. Не отменять эту booking для повторного доказательства уже завершённого bot flow.
3. **Coordinator и check-in.** Проверить реальную роль в нужной DEMO organization. В согласованном тестовом сценарии проверить short code/QR и повторный check-in: один CheckIn, повтор возвращает прежний результат. До изменяющего данные действия сверить целевую session/booking.
4. **Mobile и web отдельно.** Для каждого реального клиента записать версию, время, ожидаемый и наблюдаемый результат. Проверить отсутствие/отказ камеры и ручной код; native scanner проверять только там, где клиент его поддерживает. Симуляция browser fixture не подтверждает работу реального клиента.
5. **Границы доступа и повторов.** На отдельной тестовой fixture проверить чужой booking/organization, истёкший offer, повтор accept/check-in, отменённую session, invalid/expired initData. После истечения initData повторно открыть mini-app; HMAC/freshness не отключать.
6. **Повторяемый полный показ.** Подготовить отдельные будущие sessions с реальными A/B, capacity 1: A CONFIRMED, B WAITING; coordinator ограничен DEMO organization. Провести не менее двух согласованных полных прогонов, измерить время, сохранить итоговые booking/offer/waitlist/pass/check-in states. 85 секунд в DEMO — ориентир, не заявленный live замер.
7. **DATA-API и финальная передача.** Отдельно согласовать приватные inputs и fixture по [DATA_API_RUNBOOK.md](submission/DATA_API_RUNBOOK.md), выполнить live authenticated checks. После live acceptance обновить PDF, адреса/доступность и сформировать новый final archive/checksum. M14 архив и evidence сохраняются как история.

## Auth, inputs и операционные ограничения

- X-Max-Init-Data содержит fresh signed данные своего реального MAX-аккаунта; backend проверяет HMAC, владельца и freshness. Значения не публикуются; новый login/JWT/token-mint endpoint не требуется.
- Coordinator подтверждается активной COORDINATOR membership целевой organization; start_param, UUID или название роли в DATA-API не дают прав.
- MAX_BOT_TOKEN, MAX_WEBHOOK_SECRET, DATABASE_URL остаются в закрытой server configuration. MAX_CA_BUNDLE указывает на доступный CA-файл внутри runtime; TLS validation не отключается.
- Существующая subscription использует стандартный MAX Bot API. Не создавать второй webhook или параллельный Long Polling consumer ради mini-app.
- Для DATA-API offer_b_id извлекается оператором приватно из payload кнопки **без нажатия**; click уже выполнит accept. Тестовое cleanup отменяет только отдельную session и сохраняет историю; текущая live booking B не используется для сброса.
- Создание новой organization/venue или выдача роли не требуются для привязки mini-app. При будущей подготовке другой fixture использовать согласованные операторские процедуры и реальные identities, не обходить guards offline seed/reset.

## Что сохранять в evidence

Дата/время, клиент и его версия, HTTP-коды, безопасные request/correlation IDs, состояния и ссылки на разрешённые артефакты. Не включать bot token, webhook/DB secrets, raw initData, приватные callback bodies, действующий QR/short code. Любые свежие результаты отделять от ранее подтверждённых.

Историческая подготовка и local baseline доступны по ссылкам: [M14 technical report](../FINAL_TECHNICAL_REPORT.md), [M14 MAX security review](M14_MAX_SECURITY_REVIEW.md), [local M16 stage](../LOCAL_DEPLOYMENT.md), [VPS deployment and bot flow](../VPS_LIVE_DEPLOYMENT_REPORT.md). Они не означают, что текущий VPS отсутствует или требуется Railway.
