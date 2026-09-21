# MAX integration matrix — M0 + проверка M5

Историческая расширенная матрица исследования M0/M5/M6. Текущее состояние реализации M13
и повторно проверенные источники: [MAX_CURRENT.md](docs/submission/MAX_CURRENT.md).
Фразы о будущих M7/M8 ниже относятся к моменту исходного design, не к текущей готовности кода.

Дата проверки: **2026-09-16**. Источники: актуальные страницы `dev.max.ru`, включая интерактивные раскрываемые схемы. Это подтверждение документации, а не результат испытаний с токеном или на устройствах. Перед M5, M7, M8 и M14 проверить источники повторно.

**M5:** повторно проверены Bot API, changelog, POST subscriptions/messages/answers,
Update (раскрываемые схемы callback/user/message) и bot start/deeplinks.
Фактические решения, request shapes, limits, ошибки, настройка и границы тестов:
[M5_MAX_DECISIONS.md](docs/M5_MAX_DECISIONS.md). MAX-08–15, относящиеся к mini-app,
не реализованы в M5 и требуют повторной проверки в соответствующих milestones.
**REAL MAX SMOKE TEST: NOT RUN**, токен отсутствует.

**M6:** повторно проверены HTTP codes/rate guidance и POST messages. Реализованы
durable retries для429/5xx/transport errors; обычные4xx permanent. Документальное
подтверждение Retry-After не найдено, header не используется. Общий PostgreSQL rate gate,
таймауты и честные at-least-once ограничения: [M6_WORKER.md](docs/M6_WORKER.md).
Повтор сообщения при unknown send outcome допустим; live API по-прежнему NOT RUN.

Firecrawl search недоступен: два запроса вернули HTTP 402. Использованы веб-поиск, чтение официальных страниц и браузер. Context7 использован для SQLAlchemy. Figma не требуется: M0 содержит технические схемы Mermaid, визуальные экраны относятся к M7–M9. Railway рассматривается только как будущий provider.

## Матрица

| ID / capability | Official source | Confirmed behavior | Limitation / решение проекта |
|---|---|---|---|
| MAX-01 Bot API / transport | [Общее описание](https://dev.max.ru/docs-api), [изменения API](https://dev.max.ru/docs-api/changelog-api) | Текущий домен `https://platform-api2.max.ru`; токен в `Authorization: <token>`. Changelog указывает переход домена с 19.07.2026 и необходимость доверия сертификату Минцифры. | Не использовать прежний домен, query token или выдуманный Bearer-префикс. TLS verification включена; доверенный CA bundle проверяется в M5/M14. |
| MAX-02 Sending | [POST /messages](https://dev.max.ru/docs-api/methods/POST/messages) | Отправка сообщения пользователю/чату; inline keyboard; ограничение 2 сообщения/с в один диалог. | API success не означает прочтение пользователем. Outbox учитывает лимит; возможность отправки конкретному тестовому пользователю проверяется живым smoke. |
| MAX-03 Webhook | [POST /subscriptions](https://dev.max.ru/docs-api/methods/POST/subscriptions) | HTTPS POST с Update; публичный порт 443; доверенная полная цепочка сертификатов. `secret` передаётся в `X-Max-Bot-Api-Secret`. Требуется HTTP 200 за 30 секунд. | Сохранять событие в durable inbox до 200; бизнес-обработка отдельно. Неверный secret отклонять. Внутренний порт приложения может отличаться за TLS proxy. |
| MAX-04 Delivery / polling | [POST /subscriptions](https://dev.max.ru/docs-api/methods/POST/subscriptions), [API](https://dev.max.ru/docs-api) | До 10 повторов с ростом интервала; отсутствие успеха 8 часов приводит к отписке. Webhook и polling одновременно не используются; production — webhook. | Ни порядок, ни exactly-once не предполагаются. Проверять наличие подписки при readiness smoke; long polling допустим только в разработке. |
| MAX-05 Callback identity | [Update](https://dev.max.ru/docs-api/objects/Update), выбор `message_callback`, раскрытие `callback → user` | Есть `callback.user.user_id`, `callback.timestamp`, `callback.payload`, `callback.callback_id`; исходное `message` nullable. | Автор действия — callback user, не sender исходного сообщения бота. Документация называет callback_id ID клавиатуры; глобальная уникальность события не гарантирована. Не строить корректность на callback_id. |
| MAX-06 Callback answer | [POST /answers](https://dev.max.ru/docs-api/methods/POST/answers) | Ответ по callback_id, обновление сообщения; результат содержит `success`, лимит 2 ответа/с в диалог. | HTTP 200 сам по себе не равен успеху. Не предполагать срок жизни callback: при недоступном ответе показать состояние через обычное сообщение/«Статус». |
| MAX-07 Buttons | [Клавиатура API](https://dev.max.ru/docs-api#Клавиатура%20для%20чат-бота) | `inline_keyboard`, `payload.buttons`; callback вызывает message_callback, open_app открывает mini-app, link открывает ссылку. | Собственные payload короткие: action + opaque resource ID + command ID. Payload не является авторизацией. Не переносить accept/cancel в mini-app. |
| MAX-08 Mini-app registration | [Подключение](https://dev.max.ru/docs/webapps/introduction) | HTTPS-hosted HTML/JS/CSS, URL настраивается у бота; приложение открывается из его чата. | Внешний самостоятельный login не является основным продуктом. Доступ к настройкам выданного бота нужен до живого M7. |
| MAX-09 Bridge | [MAX Bridge](https://dev.max.ru/docs/webapps/bridge) | CDN `https://st.max.ru/js/max-web-app.js`; глобальный `window.WebApp`, `initData`, `initDataUnsafe`, `platform`, `version`. Platform: ios/android/desktop/web. | `initDataUnsafe` не подтверждает identity. Platform/version нужны для UX, а не прав доступа. |
| MAX-10 Validation | [Валидация](https://dev.max.ru/docs/webapps/validation) | Подпись HMAC-SHA256 по нормализованным данным, ключ выводится из `WebAppData` и bot token; алгоритм подробно закреплён в ARCHITECTURE. | Только backend. Не менять алгоритм на Telegram-подобный по памяти. Дубли ключей/ошибки encoding отклонять. |
| MAX-11 Freshness | [Bridge: initData](https://dev.max.ru/docs/webapps/bridge) | auth_date — Unix seconds, рекомендован интервал инвалидации 1 час. | Проект применяет max age 1 час и собственный future skew 30 секунд; истечение требует повторного открытия. Это не защита от кражи ещё действующей строки. |
| MAX-12 Bot start | [Bot API preparation](https://dev.max.ru/docs/chatbots/bots-coding/prepare) | `https://max.ru/<botName>?start=<payload>`; до 128 символов; payload в bot_started, подписка включает этот тип. | Ссылка выбирает занятие/контекст, но не подтверждает запись. Тестовые A/B заранее запускают бота. |
| MAX-13 Mini-app deeplink | [Подключение: deep links](https://dev.max.ru/docs/webapps/introduction) | `?startapp=<payload>`; до 512 символов, A–Z/a–z/0–9/_/-. Контекст доступен через start_param/WebAppStartParam. | Неверный payload может быть отброшен. Любой контекст лишь маршрутизация, server-side owner check обязателен. Документация описывает поля неодинаково — маршрут работает и без payload через «Мои записи». |
| MAX-14 QR/code reader | [Bridge: QR](https://dev.max.ru/docs/webapps/bridge#Сканирование%20QR-кодов) | `openCodeReader(fileSelect=true)`; `false` — камера, `true` — также выбор файла; результат — распознанная строка. | Полной таблицы поддержки scanner по версиям клиентов в прочитанном разделе нет. Не обещать web-камеру. Всегда доступен ручной short code. |
| MAX-15 Mobile/web | [Bridge](https://dev.max.ru/docs/webapps/bridge), [mini-app](https://dev.max.ru/docs/webapps/introduction) | Платформа web предусмотрена; некоторые Bridge методы имеют ограничения: DeviceStorage/SecureStorage не поддержаны web. | Не зависеть от native storage. QR доступен по feature detection и обработке ошибок, ручной ввод покрывает web/отказ камеры. End-to-end на mobile и web проверяется в M14. |
| MAX-16 Errors / retries | [API HTTP responses](https://dev.max.ru/docs-api#HTTP-коды%20ответов) | Документированы 429 и 503; общая рекомендация — максимум 30 rps. | Гарантия заголовка Retry-After и idempotency key отправки в изученных источниках не найдена. Свой backoff; отсутствие заголовка не ломает worker. Повтор сообщения возможен. |
| MAX-17 Bot access | PDF задания, стр. 6, 15; [подключение mini-app](https://dev.max.ru/docs/webapps/introduction) | Задание предусматривает токен от организаторов; общая партнёрская регистрация имеет отдельные требования. | Не требовать от участника создавать юрлицо вместо получения конкурсного доступа. Возможность редактировать URL у выданного бота проверить до M7. |

## Разрешение неоднозначностей

1. Текст Update содержит фразу о POST `/subscriptions` при доставке. Считать её ссылкой на настройку подписки: endpoint доставки — **наш** URL из подписки, как прямо описывает MAX-03.
2. Ни callback_id, ни timestamp не считаются универсальным update_id. Inbox hash устраняет одинаковые доставки; бизнес-идемпотентность обеспечивается ресурсами и CommandReceipt.
3. Валидация использует только фактически полученные подписанные поля. Нельзя включать внешний WebAppStartParam в подписываемую строку самостоятельно или исключать неизвестное подписанное поле.
4. Поддержка метода в документации не доказывает его работу на конкретном устройстве. Матрица реальных клиентов заполняется в M7/M8/M14.
5. Старые SDK/копии схем не использованы как источник истины. REST через httpx достаточен; собственного неофициального MAX SDK в MVP нет.

## Источники технических решений вне MAX

| ID | Источник | Применение |
|---|---|---|
| DB-01 | [PostgreSQL row locks](https://www.postgresql.org/docs/current/explicit-locking.html) | FOR UPDATE, единый порядок блокировок |
| DB-02 | [PostgreSQL isolation](https://www.postgresql.org/docs/current/transaction-iso.html) | READ COMMITTED; перечитывание после получения lock |
| ORM-01 | [SQLAlchemy AsyncSession](https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html), [selectable](https://docs.sqlalchemy.org/en/20/core/selectable.html) | Context7 `/websites/sqlalchemy_en_20`: отдельный AsyncSession на задачу; select().with_for_update() |
| HOST-01 | [Railway Docker Compose](https://docs.railway.com/guides/docker-compose), [PostgreSQL](https://docs.railway.com/databases/postgresql) | Будущий перенос сервисов; БД требует эксплуатационного контроля |
| HOST-02 | [Railway healthchecks](https://docs.railway.com/deployments/healthchecks), [volumes](https://docs.railway.com/volumes/reference) | Readiness при deploy; постоянные данные; healthcheck не заменяет непрерывный мониторинг |

## Что НЕ подтверждено и не предполагается

- Exactly-once доставка MAX или транзакция, объединяющая PostgreSQL и MAX.
- Идемпотентность исходящего POST /messages по произвольному HTTP-заголовку.
- Работа QR reader во всех клиентах, гарантированный push/прочтение, доступность webhook из Railway без живого теста.
- Фактические полномочия выданного бота, наличие токена/тестовых MAX-пользователей в текущем окружении.
- Конкретная машиночитаемая схема версии DATA-API.yaml: PDF перечисляет поля, но не даёт JSON Schema или эталонный файл.

## M7 revalidation · 2026-09-16

MAX launch, Bridge, signed initData/WebAppData, platform and MAX UI rechecked against official
sources. Implementation decisions, exact URLs and live-test limitation are recorded in
[docs/M7_MAX_INTEGRATION.md](docs/M7_MAX_INTEGRATION.md). Backend validates signed user.id;
frontend never treats initDataUnsafe/platform/start_param as authority. Real MAX mobile/web
smoke NOT RUN; responsive browser fixtures do not establish live embedding compatibility.

## M8 scanner revalidation · 2026-09-16

[Official MAX Bridge / QR](https://dev.max.ru/docs/webapps/bridge) documents
`window.WebApp.openCodeReader(fileSelect = true)` and a recognized string result.
`false` requests camera only; `true` also permits gallery/file selection. M8 uses false
on an explicit user click, checks method availability and token format, catches failure,
limits waiting to15s and allows abandoning the result for manual code entry. No undocumented
close-scanner API or universal platform support is assumed. Actual MAX native camera and
web client smoke NOT RUN. Local missing/denied/hanging scanner fixtures and real-backend
manual admission have passed; those are distinct from provider/device verification.
