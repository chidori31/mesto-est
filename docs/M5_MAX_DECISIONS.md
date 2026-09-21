# M5 — MAX integration decisions

Дата проверки: 2026-09-16. M5 only; approved M0–M4 domain service remains authoritative.

## Официальные источники, проверенные заново

Firecrawl scrape выполнен с maxAge=0, но вернул Insufficient credits. Использованы
прямое чтение официальных страниц и раскрываемые схемы в браузере; старые SDK не источник API.

| Источник | Подтверждение для implementation |
|---|---|
| [Bot API](https://dev.max.ru/docs-api), [changelog](https://dev.max.ru/docs-api/changelog-api) | platform-api2.max.ru; Authorization без Bearer и без query token; TLS verification и доверенный CA; рекомендация <=30 rps |
| [POST /subscriptions](https://dev.max.ru/docs-api/methods/POST/subscriptions) | HTTPS:443, доверенная полная цепочка; X-Max-Bot-Api-Secret; HTTP200 до30s; retries до10, отписка после8h; secret schema `[a-zA-Z0-9_-]{5,256}` |
| [POST /messages](https://dev.max.ru/docs-api/methods/POST/messages) | user_id query для DM; text<=4000; inline_keyboard.payload.buttons; response.message.body.mid; <=2 messages/s/dialog |
| [POST /answers](https://dev.max.ru/docs-api/methods/POST/answers) | callback_id query, body.message для обновления; success boolean обязателен; HTTP200 может означать отказ; <=2 answers/s/dialog |
| [Update](https://dev.max.ru/docs-api/objects/Update), раскрыты message_callback/message_created/bot_stopped | Callback actor=callback.user.user_id; callback.payload optional; message nullable при удалении; message sender не callback actor. User names не нужны. Message recipient.chat_type=dialog/chat/channel; body.text nullable, mid unique |
| [Start/deeplink](https://dev.max.ru/docs/chatbots/bots-coding/prepare) | `https://max.ru/<botName>?start=<payload>`, payload<=128, bot_started.user/chat_id/payload; start не подтверждает запись |

## Границы и план реализации

1. `integrations/max/schemas.py`: строгий минимальный ingress parser, unknown events no-op,
   минимальное normalized event без профиля/вложений. Group/channel игнорируются в private-dialog MVP.
2. `messaging/inbox.py` + webhook: secret comparison, ограничение body, canonical raw-JSON
   hash, INSERT ON CONFLICT, commit before200; DB unavailable=503. В webhook нет network send.
3. `MaxBotClient` за `BotTransport` interface: точный REST, TLS, bounded timeout,
   HTTP/JSON/success=false classification. Нет автоматического повтора POST /messages.
   Один instance консервативно сериализует все запросы с интервалом0.55s, ниже обоих лимитов.
4. Thin `BotHandler` вызывает `ParticipationGateway`; implementation gateway делегирует
   mutations существующему ParticipationService. Отдельный domain reader строит coherent
   owner-scoped read snapshots под EventSession FOR SHARE. Presenter отвечает за русский UX.
5. Callback payload проекта: version/action/opaque UUID/command UUID, без identity и role.
   Свежая карточка — свежие keys; retry старой кнопки сохраняет key. callback_id не dedupe key.
6. Start, status/my, book, join/leave, accept/decline/cancel; результаты только из backend.
   Join не обещает booking. Предложение показывает deadline в timezone venue и две кнопки.
7. Одноразовые process-inbox/deliver-notification команды без polling daemon, lease,
   scheduler, recovery и автоматических retries. M6 обеспечивает постоянную обработку.
8. TDD: parser/client fake-HTTP tests; настоящий PG для durable inbox и полного bot/domain
   scenario. Repeated/stale/wrong-user callbacks, unknown outcome/backend/API failure UX.

## Уточнения к плану M0

- Пользователь явно разрешил завершить M5 code integration без token. Поэтому live smoke
  будет NOT RUN при отсутствии credentials и не блокирует этот milestone.
- M4 service владеет собственной transaction. M5 one-shot adapter подтверждает inbox DONE
  отдельно после domain commit/ответа. Окно crash покрывается immutable CommandReceipt;
  повтор ответа возможен. M0 atomic domain+inbox-DONE остаётся задачей согласования unit of
  work в M6, а не скрытым изменением проверенного service в M5.
- Нет открытия mini-app до M7: кнопка pass сейчас не выдаёт фиктивный пропуск.
- При nullable callback.message ответ идёт owner в DM. При окончательно недоступном
  /answers возможен один fallback DM. При полном отказе MAX нельзя обещать доставку UX:
  inbox/outbox остаются доступными для повторной обработки.

## Ограничения

Не предполагаются exactly-once MAX delivery, уникальность callback_id, idempotency header
для отправки, гарантированный Retry-After, срок жизни callback, работа TLS/публичного webhook
без live проверки. Многопроцессный rate limiting и delivery claim относятся к M6.
Документированные примеры User/name расходятся с новой schema first_name: ненужные поля
профиля не валидируются и не сохраняются. Identity integer проверяется строго.

## Настройка и ручная проверка после получения доступа

1. `.env` в корне или environment: `DATABASE_URL`, `MAX_BOT_TOKEN`,
   `MAX_WEBHOOK_SECRET` (32–256 символов `[A-Za-z0-9_-]`). Пустые MAX settings означают
   «не настроено»; backend может работать, но webhook без secret отвечает 503.
2. При необходимости `MAX_CA_BUNDLE` — путь к проверенному PEM CA certificate из
   доверенного источника. Он дополняет системный trust store. Не использовать `verify=False`.
   Токен передаётся только фиксированному текущему API host; redirects и environment proxy отключены.
3. Предоставить HTTPS endpoint `https://<public-host>/integrations/max/webhook` на внешнем
   порту443 с полной цепочкой доверенных сертификатов. Публикация/регистрация в этой сессии
   не выполнялась. Локальный HTTP порт приложения остаётся за TLS termination.
4. Подписать бота через официальный POST `/subscriptions`:

   ```http
   POST https://platform-api2.max.ru/subscriptions
   Authorization: <MAX_BOT_TOKEN>
   Content-Type: application/json

   {
     "url": "https://<public-host>/integrations/max/webhook",
     "update_types": ["bot_started", "message_created", "message_callback", "bot_stopped"],
     "secret": "<same MAX_WEBHOOK_SECRET>"
   }
   ```

   Это шаблон запроса, а не выполненная команда. Production webhook и polling одновременно
   не используются. Проверить ответ API и фактическую доставку; не считать настройки TLS
   проверенными по mock transport. Не сохранять заполненный запрос в репозитории/логах.
5. Ссылка занятия: `https://max.ru/<botName>?start=s_<session UUID без дефисов>`.
   Payload проекта 34 символа. Неверная ссылка получает безопасную подсказку.
   Свободное место → «Записаться», заполненное занятие → «Мест нет» / «Встать в очередь».
   `/status`, `/my`, «Статус» показывают только текущего пользователя, до10 последних
   занятий, в которых у него была запись/очередь; это не каталог публичных занятий.
6. Для M5 обработать **одну** PENDING запись из `webhook_inbox` вручную; затем нужные
   PENDING записи `notification_outbox`. UUID можно получить через read-only SQL:

   ```sql
   SELECT id, created_at FROM webhook_inbox WHERE status='PENDING' ORDER BY created_at, id;
   SELECT id, kind, created_at FROM notification_outbox WHERE status='PENDING' ORDER BY created_at, id;
   ```

   PowerShell из `backend/`, credentials уже в environment / `.env`:

   ```powershell
   & .venv\Scripts\python.exe -m mesto_est.integrations.max.cli process-inbox <INBOX_UUID>
   & .venv\Scripts\python.exe -m mesto_est.integrations.max.cli deliver-notification <OUTBOX_UUID>
   ```

   Угловые скобки заменить настоящим UUID. Команда с токеном реально отправляет сообщение.
   Выполнять последовательно одним caller; это не worker, не claim mechanism и не автоматический
   dispatcher. Отсутствие token даёт exit1 до открытия DB. Ошибка обработки даёт exit1,
   безопасный лог, а запись остаётся PENDING; после устранения причины можно повторить.

## Проверенная семантика

- Webhook secret проверяется до JSON/DB. Ровно один заголовок; constant-time comparison.
  Body<=64KiB, чтение<=5s. Duplicate JSON keys, NaN, некорректная identity →400;
  authentic неизвестный/group/channel/bot-echo →200 no-op. Durable insert duplicate→200;
  невозможность commit→503. Callback без исходного message поддержан.
- Actor берётся из `callback.user.user_id` / `message.sender.user_id` / `bot_started.user.user_id`.
  В callback payload нет user_id. MaxUser создаётся через PostgreSQL upsert, роли не выдаются.
  Callback mutations доступны только шести participant actions; coordinator actions отсутствуют.
- Одинаковый canonical full update имеет один inbox hash. Это оптимизация повторной доставки,
  не гарантия exactly-once. Business identity — command UUID в кнопке и actor; receipts M4
  защищают и повтор после успешного commit, но до ответа MAX.
- Каждая mutation делегирует `ParticipationService.execute`. Reader после commit заново
  проверяет owner и состояние; старый accept после отмены показывает cancelled booking.
  Старый join после leave не вступает заново. «Статус» даёт свежие кнопки для нового участия.
- Read snapshot использует EventSession FOR SHARE, совместимый порядок parent-first;
  network send выполняется после выхода из transaction. Capacity берётся из общей M4 query
  `C + все ACTIVE`, включая due ACTIVE до их terminal transition. Истёкший offer не показывается
  действующим; повторный join нормализуется существующим service, без нового expiration use case.
- Offer notification читает актуальное состояние; недействующее предложение не отправляется,
  outbox→SUPPRESSED. Bot stopped помечает delivery UNREACHABLE, не отменяет booking.
  Delivery hint не подавляет отправку: запоздалый stop может прийти после нового start.
  SUPPRESSED используется только для устаревшего domain факта. Дата/время и площадка
  выводятся в карточке; `/my` различает повторяющиеся названия и ограничен 4000 символами.
- API 429/5xx/transport timeout: ошибка классифицирована, POST не повторяется автоматически.
  HTTP200/success=false не считается отправкой. Недоступная исходная callback-карточка может
  получить один fallback DM; неизвестный результат отправки нельзя считать недоставкой.
- `httpx` перенесён в runtime, `tzdata` добавлен в runtime после воспроизведённого
  ZoneInfoNotFoundError на Windows. Все версии и SHA256 закреплены в requirements.lock.
  Schema migrations и M4 write paths не изменялись.

## Непроверенные live свойства

**REAL MAX SMOKE TEST: NOT RUN** — token отсутствует. Не проверялись выдача токена,
TLS handshake с live API, создание subscription, доставка на публичный ingress, отображение
кнопок в клиентах MAX. Это остаётся отдельной проверкой после получения доступа.
Модульные HTTP tests используют httpx.MockTransport; integration tests — реальный PostgreSQL
и fake MAX sender. Постоянная обработка, backoff, fencing, rate limit между процессами и recovery — M6.
