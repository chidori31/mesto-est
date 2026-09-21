# MAX: подключение организаторами и последующая live-проверка

**20.09.2026 — mini-app подключили:** пользователь подтвердил подключение организаторами. Ожидание привязки снято; дальнейшая реальная проверка запуска B, signed initData/Bridge, pass/check-in и mobile/web — [текущий live report](../M16_MAX_E2E_REPORT.md). Указания ниже об ожидании подключения отражают прежний этап; M16 целиком ещё не завершён.

**Текущий M16, 19.09.2026 МСК:** собственный VPS развёрнут, HTTPS и webhook уже настроены. Реальный bot flow A cancel → B offer/accept подтверждён снимком **19.09.2026 09:37:07 UTC**, B `/status`/detail — снимком **12:07:56 UTC** и скриншотами пользователя. Это датированное evidence, не новая проверка доступности. Следующий шаг: пользователь передаёт URL через форму организаторов, организаторы прикрепляют mini-app к выданному боту `t728_hakaton_max_bot`. Адрес уже передан сообщением; отправка формы и подключение **не подтверждены**. A совмещает роль DEMO coordinator. Real mini-app/initData/pass UI/check-in и mobile/web отдельно **NOT VERIFIED**. [VPS report](../VPS_LIVE_DEPLOYMENT_REPORT.md), [данные для формы](MAX_BOT_OWNER_ACTION.md).

История offline-подготовки и локального запуска сохранена в [LIVE_DEPLOYMENT_REPORT.md](../LIVE_DEPLOYMENT_REPORT.md), [LOCAL_DEPLOYMENT.md](../LOCAL_DEPLOYMENT.md) и M14 evidence. Она не задаёт текущие prerequisites: новый Railway, организаторский hosting/API, бизнес-профиль или второй бот не требуются. Используются стандартные MAX Bot API и Bridge; команда пользователя обслуживает собственный HTTPS runtime.

**Before-connection PASS, 19.09.2026:** в **18:24:59 UTC** внешняя проверка подтвердила trusted HTTPS, production HTML/JS/CSS, health/ready HTTP 200 и OpenAPI parity; [URL evidence](submission/evidence/m16-vps-submission-url.json). В **18:26:45–49 UTC** подтверждены healthy PostgreSQL/backend, full worker, migration 0003_worker, GET /me и одна неизменённая subscription; B CONFIRMED/check-in=0, Amnezia UDP 300 и x-ui TCP 20530 сохранены; [runtime evidence](submission/evidence/m16-vps-before-connection.json). Real mini-app после подключения остаётся NOT VERIFIED.

Документ дополняет [LIVE_MAX_VERIFICATION.md](LIVE_MAX_VERIFICATION.md) конкретной последовательностью действий. Локальные результаты и ограничения безопасности остаются в [M14_MAX_SECURITY_REVIEW.md](M14_MAX_SECURITY_REVIEW.md); этот документ не добавляет технический или live PASS.

Позиционирование по [PRODUCT.md](../PRODUCT.md): «Место есть» возвращает освободившиеся места в городские активности с ограниченной вместимостью. Приоритетный пользователь уже выбрал активность, но мест нет; целевой сегмент — молодые жители российских городов 18–30 лет. Первый планируемый пилот — Казань / Татарстан, соглашения нет. Гончарный мастер-класс — синтетический demo case, а не граница продукта или подтверждённое партнёрство. Возраст и город не являются реализованными ограничениями авторизации.

## 1. Ответственность и текущие prerequisites

| Внешний ввод | Что должно быть известно | Сейчас |
|---|---|---|
| Бот | Выданный `t728_hakaton_max_bot`, настройками управляют организаторы | Реальные A/B уже пользовались ботом |
| Форма | Пользователь заполняет форму по ссылке организаторов и передаёт URL mini-app | Сообщение с URL уже отправлено; форма не подтверждена |
| Привязка | Организаторы прикрепляют mini-app и подтверждают подключение | Не подтверждено |
| Runtime | API, full worker, постоянный PostgreSQL, migration gates, окно доступности на VPS пользователя | Read-only PASS 19.09.2026 18:26:45 UTC; evidence выше |
| HTTPS | Доверенная цепочка, `/health`, `/ready`, `/openapi.json`, `/miniapp/` и assets | Внешняя проверка PASS 19.09.2026 18:24:59 UTC |
| Секреты / TLS к MAX | Закрытые server settings и CA bundle внутри runtime | Настроены; не передаются в форме |
| Роли | Реальные A/B; A также coordinator своей DEMO organization | Для mini-app ещё нужен настоящий signed initData |
| Данные | Существующая DEMO organization/venue и live booking B; новые прогоны в отдельных будущих sessions | Текущую booking B и историю сохранять |

### Порядок для выданного организаторами бота

Пользователь заполняет форму; организаторы выполняют привязку; команда пользователя проверяет результат в MAX mobile и web. Инструкция самостоятельного создания нового бота или настройки выданного бота в собственном MAX Business к этому случаю не применяется. Адрес формы не зафиксирован в материалах задачи: использовать только ссылку организаторов. Эта редакция не отправляет форму или сообщения.

## 2. Runtime и две отдельные проверки TLS

### Процессы и конфигурация

Существующий VPS запускает эти процессы через Compose с migration/readiness gates. Команды ниже показывают состав runtime; повторный ручной запуск не нужен для привязки mini-app:

```sh
# Один раз перед запуском API и worker:
python -m alembic upgrade head

# API:
python -m mesto_est

# Отдельный полный worker:
python -m mesto_est.worker
```

Для live worker не использовать `--expiration-only`. Не запускать offline demo seed/reset с реальными MAX credentials; его защиту не обходить.

| Настройка | Назначение |
|---|---|
| `APP_ENV=production` | Production guards |
| `DEMO_MODE=false`, `DEV_AUTH_ENABLED=false` | Live-контур использует настоящую авторизацию MAX |
| `DATABASE_URL` | Закрытое значение для миграции, API и worker; постоянная БД |
| `MAX_BOT_TOKEN` | Закрытое значение для серверной проверки initData и транспорта worker |
| `MAX_WEBHOOK_SECRET` | Одинаковое закрытое значение у API и в регистрации подписки |
| `MAX_BOT_USERNAME` | Публичный username именно подключённого бота |
| `MAX_CA_BUNDLE` | При необходимости путь к читаемому PEM-файлу дополнительных доверенных CA внутри runtime |
| `HOST`, `PORT` | Bind и порт процесса по правилам выбранного хостинга; за reverse proxy публичный порт 443 может отличаться от внутреннего порта |

Текущий check-in limiter локален одному API-процессу: до отдельного исправления не считать его общим лимитом нескольких реплик. Production health/readiness сами по себе не проверяют MAX TLS, токен, подписку или доставку.

### Входящий HTTPS: MAX → наш webhook

Публичный `https://<host>/integrations/max/webhook` должен работать на порту 443 без явного нестандартного порта. Проверить доверенный сертификат, соответствие имени и полную цепочку у публичного ingress; самоподписанный сертификат не подходит. Подписка требует ответа 200 за 30 секунд; неуспешная доставка повторяется и может закончиться автоматической отпиской. [POST /subscriptions](https://dev.max.ru/docs-api/methods/POST/subscriptions)

### Исходящий HTTPS: worker → MAX API

Текущий официальный адрес — `https://platform-api2.max.ru`. Документация требует доверия сертификату Минцифры. [История изменений API](https://dev.max.ru/docs-api/changelog-api)

В `integrations/max/client.py` используется `ssl.create_default_context()`; `MAX_CA_BUNDLE` добавляется через `load_verify_locations(cafile=...)`. **Это путь к файлу, а не PEM-текст или URL.** Указать переменную недостаточно: файл должен существовать в конечном контейнере и быть доступен worker/операторскому процессу отправки. Доверие из браузера или host OS не доказывает доверие внутри контейнера. Автоматическая загрузка нужного CA этой настройкой не выполняется.

До credentialed API-запросов проверить TLS handshake из конечного runtime, с тем же trust context и hostname validation. CA получать из проверенного официального источника, фиксировать источник/версию/отпечаток; не подменять его случайно найденным файлом. Поддерживать полную необходимую цепочку. Не применять `verify=False`, `curl -k` или отключение hostname verification. Отсутствующий/неверный CA исправляется в доставке файла/trust store; перезапуск worker без исправления не доказывает решение.

**Состояние:** CA bundle доставлен в runtime; в свежем read-only probe **19.09.2026 18:26:49 UTC** GET /me и GET /subscriptions через настроенный MAX client вернули 200. Это не новая отправка сообщения; [runtime evidence](submission/evidence/m16-vps-before-connection.json). Ранее полученные результаты реальной доставки — в [VPS report](../VPS_LIVE_DEPLOYMENT_REPORT.md).

## 3. Привязать mini-app к тому же боту

В форму организаторов передаётся один URL: **[https://147.45.216.95/miniapp/](https://147.45.216.95/miniapp/)**, бот **`t728_hakaton_max_bot`**. Пользователь уже сообщил адрес, но отправка формы и привязка пока не подтверждены. Организаторы подключают URL к выданному боту; после их подтверждения пользователь открывает mini-app кнопкой в боте. Данные для передачи — [MAX_BOT_OWNER_ACTION.md](MAX_BOT_OWNER_ACTION.md).

В форму не нужно передавать bot deeplink или credentials. Внутренние `start`/`startapp` параметры приложения остаются контекстом перехода, не авторизацией. Каждый реальный участник должен иметь диалог с ботом для уведомлений. Открытие URL внешним браузером не предоставляет signed initData. Стандартный механизм MAX описан в [документации mini-app](https://dev.max.ru/docs/webapps/introduction); фактический запуск выданного бота подтверждается только после действия организаторов.

## 4. Сохранить и проверить действующий webhook

**Webhook уже зарегистрирован; для привязки mini-app повторная регистрация не нужна.** При read-only проверке закрытым операторским инструментом прочитать `GET https://platform-api2.max.ru/subscriptions` с token в `Authorization`. Сверить существующие назначения; не удалять неизвестные подписки автоматически. [GET /subscriptions](https://dev.max.ru/docs-api/methods/GET/subscriptions)

Ниже сохранён технический формат стандартной регистрации для будущего согласованного обслуживания, а не команда повторного запуска сейчас:

```http
POST https://platform-api2.max.ru/subscriptions
Authorization: <MAX_BOT_TOKEN из secret input>
Content-Type: application/json

{
  "url": "https://<host>/integrations/max/webhook",
  "update_types": [
    "bot_started",
    "bot_stopped",
    "message_created",
    "message_callback"
  ],
  "secret": "<то же MAX_WEBHOOK_SECRET, что у API>"
}
```

Приложение требует 32–256 URL-safe символов секрета. Официальный regex разрешает `_`, но соседнее пояснение его не перечисляет; 64 криптографически случайных hex-символа удовлетворяют обоим описаниям. MAX передаёт secret в `X-Max-Bot-Api-Secret`; приложение проверяет его до сохранения события. Проверить статус и `success=true`, затем повторно прочитать список подписок. Не запускать Long Polling вместе с активным webhook. [POST /subscriptions](https://dev.max.ru/docs-api/methods/POST/subscriptions)

Наличие регистрации ещё не доказывает доставку. Отдельно получить реальное событие и подтвердить цепочку **webhook → сохранённый inbox → 200 → полный worker → результат**. После длительного сбоя и перед показом снова проверить активность подписки. Готового subscription-management CLI в приложении нет: закрытый операторский инструмент и его доступ — внешний ввод.

## 5. Подготовить A, B и координатора

| Роль | До демонстрации | Проверка границы доступа |
|---|---|---|
| A | Реальный MAX-аккаунт, диалог начат, собственный свежий initData, CONFIRMED на подготовленную сессию | Видит и отменяет собственную запись |
| B | Другой реальный аккаунт, диалог начат, собственный initData, WAITING на ту же заполненную сессию | До accept очередь не выдаётся за запись; чужой пропуск недоступен |
| Coordinator | Реальный аккаунт с активным COORDINATOR только demo-организации; в текущем M16 это A. Собственный initData после подключения mini-app | Чужая организация и обычный участник не получают право check-in |

DEMO organization/venue и реальные роли уже существуют. Для нового полного прогона подготовить отдельную будущую session с `is_demo=true`, квотой 1 и проверенной таймзоной; текущую live booking B и историю сохранить. **У `Venue` нет колонки `is_demo`: площадка привязывается через `organization_id` к demo-организации**. Создание другой организации/площадки требует согласованной операторской процедуры: публичного endpoint этих объектов нет. Не переносить synthetic MAX IDs из offline seed в живую доставку.

Существующая операторская команда назначения роли приведена для будущей согласованной подготовки. Текущему A роль уже выдана; повторять её ради привязки mini-app не требуется. Если понадобится новая membership, выполнять внутри backend container собственного VPS, рабочая директория `/app/backend`, после проверки реальной identity и organization scope.

```sh
python -m mesto_est.organizations.membership --organization <organization-uuid> --max-user-id <real-coordinator-id> --action grant
```

До таймера подготовить целевую session и экраны всех ролей по [DEMO.md](../DEMO.md). Для следующего live-прогона использовать новую тестовую сессию и реальные действия A/B; offline reset для этого не предназначен. Для DATA-API соблюдать отдельный [runbook](submission/DATA_API_RUNBOOK.md); offer ID оператор получает приватно из payload кнопки без нажатия.

## 6. Проверить протокол и авторизацию

Историческая сверка официальных страниц выполнена 2026-09-16 и сохранена в [M14 security review](M14_MAX_SECURITY_REVIEW.md). Она не заменяет фактические runtime или клиентские проверки; настоящая редакция уточняет порядок подключения по ответу организаторов.

| Область | Что сверено с текущим кодом | Что ещё доказать live |
|---|---|---|
| [Update](https://dev.max.ru/docs-api/objects/Update) | Selector всех четырёх событий: actor из `callback.user` / `message.sender` / верхнего `user`; nullable callback message; lower-case `dialog`; timestamp миллисекунды | Приём настоящих вариантов и маршрутизация |
| [POST /messages](https://dev.max.ru/docs-api/methods/POST/messages) | `Authorization`, личный `user_id`, до 4000 символов, результат `message`; до 2 сообщений/с одному адресату | Сообщение реально получено нужным аккаунтом |
| [POST /answers](https://dev.max.ru/docs-api/methods/POST/answers) | Query `callback_id`, тело `message`, проверка `success`, не только HTTP 200; до 2 ответов/с | Обновление карточки и обработка отказа/устаревшего callback; его lifetime не подтверждён |
| [API / клавиатура](https://dev.max.ru/docs-api) | `inline_keyboard`, массив рядов, callback-событие; до 30 рядов и 7 callback-кнопок в ряду; общий предел 30 rps | Нажатия и отсутствие превышения лимитов |
| [HMAC validation](https://dev.max.ru/docs/webapps/validation) | Уникальные параметры, URL-decode, сортировка, newline, двухэтапный HMAC-SHA256 с `WebAppData`; проверка на backend | Настоящий signed launch проходит; изменённые/устаревшие данные отклоняются |
| [Bridge](https://dev.max.ru/docs/webapps/bridge) | CDN `https://st.max.ru/js/max-web-app.js`, raw `initData`; рекомендован час; `openCodeReader(false)` для камеры | Загрузка Bridge, авторизация, scanner и fallback на реальных клиентах |

Приложение дополнительно допускает время выпуска до 30 секунд в будущем; это его политика. `initDataUnsafe`, platform и UUID не предоставляют прав. Действующий initData остаётся bearer-данными и может повторно использоваться до истечения окна: single-use login не обещается. После истечения часа нужен новый запуск; не отключать HMAC/freshness ради проверки.

Общий PostgreSQL gate worker допускает запросы с интервалом не менее 0,55 с. Внешний инструмент того же бота этот gate не разделяет; учитывайте его вызовы при проверке. Сетевой timeout может оставить неизвестный исход отправки и привести к повторному уведомлению; exactly-once внешняя доставка не заявляется. Остальные ограничения M14 сохраняются.

## 7. После подключения: отдельные доказательства mobile и web

Для каждой строки записывать фактическое время, версию клиента, ожидаемый/наблюдаемый результат и ссылку на обезличенное доказательство. Отдельно заполнить реальные MAX mobile и MAX web; desktop/iOS/Android не объявлять проверенными по одному значению `platform`. Реальный bot A/B flow уже подтверждён датированным evidence в начале документа; таблица ниже обозначает ещё не выполненную полную раздельную проверку клиентов после подключения mini-app.

| Проверка | Mobile | Web |
|---|---|---|
| Кнопка бота и startapp открывают нужный HTTPS mini-app; собственный initData принят | NOT RUN | NOT RUN |
| Bot start, обычное сообщение, callback и bot stop проходят через настоящий webhook | NOT RUN | NOT RUN |
| A отменяет; B получает offer, принимает; booking/offer/waitlist соответствуют результату | NOT RUN | NOT RUN |
| Mini-app B показывает его запись и действующий пропуск; чужой доступ отклонён | NOT RUN | NOT RUN |
| Coordinator своей организации подтверждает short code; повтор не создаёт второй check-in | NOT RUN | NOT RUN |
| QR camera: есть capability, запрос разрешения, распознавание, отдельное подтверждение | NOT RUN | NOT RUN |
| Камера отсутствует/отклонена/ошибка: ручной код остаётся доступным | NOT RUN | NOT RUN |
| Чужая организация/роль, истёкший offer, отменённая session, повтор accept/check-in | NOT RUN | NOT RUN |
| Невалидный/истёкший launch отклонён, повторный запуск даёт рабочую авторизацию | NOT RUN | NOT RUN |
| Реальный демонстрационный прогон по DEMO.md, измеренное время | NOT RUN | NOT RUN |

`openCodeReader` документирует camera/file режимы, но это не доказательство одинаковой поддержки на всех версиях. Если scanner недоступен, записать это как ограничение клиента и отдельно результат manual fallback. Симуляция browser fixture не заменяет запись результата настоящего MAX клиента. [Bridge / QR reader](https://dev.max.ru/docs/webapps/bridge)

Ранее полученные эксплуатационные доказательства и restart/persistence сохранены в [VPS report](../VPS_LIVE_DEPLOYMENT_REPORT.md); свежие read-only before-connection проверки **19.09.2026 18:24:59–18:26:49 UTC** — в evidence выше. Эти результаты не заполняют матрицу клиентского mini-app E2E. 85 секунд в DEMO.md — сценарный ориентир, не измеренный live результат; будущие замеры проводить честно, включая сетевые задержки.

**DATA-API SCHEMA STATUS: CONFIRMED FROM ORGANIZER REFERENCE** — [example-data-api](https://gitverse.ru/stasnorman/example-data-api), версия 1.0, commit `8504a6d9b39e6f652bce689d96e88538d7541c6b`. [Эталонный validator и локальные contract tests PASS](submission/DATA_API_VERIFICATION.md); live authenticated checks остаются NOT VERIFIED до реального initData и отдельной fixture.

## 8. Приватность доказательств и критерий готовности

- Token, webhook secret, DB credentials, raw initData, QR token/short code и полные приватные updates не помещать в chat, git, frontend `VITE_*`, URL, публичные логи, скриншоты и архив заявки.
- Проверять private operator output до сохранения. Публичная запись результата содержит статус, время, роль A/B/coordinator и безопасные correlation/internal IDs; реальные MAX IDs и персональные данные по возможности заменяются обозначениями ролей.
- Скриншоты и видео с живым QR/кодом либо данными профиля сначала редактировать; использовать согласованные тестовые аккаунты и demo-marked данные. Не публиковать действующий пропуск ради доказательства.
- Хранить исходные доступы и необходимые приватные evidence только в согласованном закрытом месте. Публичный checksum исходного архива обновляется после окончательных изменений, не переносится из старого snapshot.

О полной live readiness можно говорить после подтверждения подключения организаторами и выполнения реальных mini-app/initData/pass UI/check-in/mobile/web проверок. Текущая формулировка: **«Собственный VPS развёрнут, реальный bot A/B flow подтверждён датированным evidence; отправка формы и привязка mini-app не подтверждены, полный mini-app E2E NOT VERIFIED».**
