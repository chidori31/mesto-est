# «Место есть» — архитектура MVP

> Public edition M17: machine home paths and live object/request IDs were redacted where present; original verification outcomes and timestamps are preserved. `PRIVATE-LIVE-REF-*` values are publication labels, not API inputs.

**Дата:** 2026-09-16. **Текущий статус:** M4 завершён. Исходный design создан на M0;
история реализации M1–M3 приведена ниже. Матрица transactions, locks, capacity и
границы concurrency proofs — §18 и [M4_REPORT.md](../../M4_REPORT.md).

**Обновление M2 (история):** реализованы foundation M1
и schema/state representations M2. Детали фактической схемы и причины уточнений — §16
и [SCHEMA.md](../../SCHEMA.md).

**Обновление M3 (история):** реализован последовательный domain flow и минимальные REST routes,
описанные в [DOMAIN_API.md](../../DOMAIN_API.md). Schema M2 не менялась. Базовый session lock
сохранён по M0; на момент завершения M3 concurrency ещё не проверялась. Проверки M4
теперь выполнены: 39 race cases и 11 retry/idempotency cases на PostgreSQL, full suite 144 PASS.
Внешняя authentication/интеграции остаются будущими milestones.

Связанные документы: [план M1–M14](../../IMPLEMENTATION_PLAN.md), [матрица MAX и источники](../../MAX_INTEGRATION_MATRIX.md), [соответствие заданию](../../REQUIREMENTS_TRACEABILITY.md), [отчёт проверки](../../M0_REPORT.md).

## 1. Исходное состояние и границы

В текущем workspace до M0 находились только пустые `work/` и `outputs/`. Git repository, код, конфигурации, миграции, тесты и AGENTS.md отсутствуют; `git rev-parse --show-toplevel` вернул `not a git repository`. Другой репозиторий проекта не предоставлен. Поэтому это проект нового modular monolith, без предположений о существующей реализации. M0-документы находятся в `outputs/`; дерево будущего repository ниже — предложение, не созданный scaffold.

Изучены PROJECT CONTRACT и все 22 страницы предоставленного PDF «Досуг и развлечения.pdf». Источник PDF: `<USER_HOME>/Downloads/Досуг и развлечения.pdf`; SHA-256 `638e5de074ea38645f367d2c9d00385064a6db4c8e29036d1efc450a04c0914a`. PDF используется как требования конкурса, а не как разрешение отправлять секреты, публиковать или развёртывать систему.

**Результат продукта:** отмена участника A превращается в подтверждённое место B без ручного обзвона; B получает пропуск, координатор отмечает посещение. Приоритет: житель Казани 18–30 лет, небольшое бесплатное занятие. Собственная DEMO-квота либо явно выделенная партнёром квота. Интеграций Timepad/Добро.рф, платежей, Пушкинской карты, LLM и подтверждённого пилота нет.

### Ключевые решения

| Решение | Почему | Альтернативы и цена |
|---|---|---|
| Modular monolith, один domain service для bot и REST | Одни транзакции и инварианты | Микросервисы создают распределённую согласованность без пользы MVP |
| READ COMMITTED + lock EventSession + constraints | Все конкуренты за одну capacity сериализуются | SERIALIZABLE возможен, но требует больше abort/retry; отдельные Seat-строки нужны при нумерованных местах, которых здесь нет |
| ACTIVE offer резервирует единицу capacity | Подтверждение не конкурирует с продажей обещанного места | Несколько предложений на одно место нарушают контракт |
| Durable inbox и transactional outbox в PostgreSQL | Приём webhook и отправка не теряются при рестарте | In-process BackgroundTasks без хранения недостаточно; Redis/Celery не нужны |
| React static bundle отдаётся FastAPI в собранном образе | Один публичный origin и простой Docker/Railway | Отдельный frontend runtime только в dev через Vite; production Node runtime не нужен |
| Backend проверяет raw initData на каждом mini-app запросе | Нет второй системы логинов, cookie/iframe зависимости | Отдельную session/token систему добавлять только при доказанной необходимости |

## 2. System context и компоненты

```mermaid
flowchart LR
  U["Участник A / B"] --> M["MAX mobile или web"]
  C["Координатор"] --> M
  M --> BOT["Чат с ботом"]
  M --> UI["Mini-app React"]
  BOT --> MAX["MAX Bot API"]
  MAX -->|"HTTPS webhook"| API["FastAPI / bot adapter"]
  UI -->|"HTTPS + initData"| API
  API --> DOM["Domain services"]
  DOM --> DB[("PostgreSQL")]
  W["Worker: inbox / expiration / outbox"] --> DOM
  W --> DB
  W -->|"httpx"| MAX
```

| Компонент | Ответственность | Не делает |
|---|---|---|
| FastAPI transport | health/ready, webhook ingress, REST, input validation, выдача static UI | Не содержит копии booking logic |
| Bot adapter | update → actor/command, callback payload, русские ответы, кнопки | Не доверяет identity из payload |
| Auth adapter | MAX initData validation, actor resolution | Не принимает frontend user_id как identity |
| Domain services | booking/waitlist/offer/check-in, tenant authorization, UoW | Не вызывает MAX внутри transaction |
| SQLAlchemy persistence | ORM, constraints, locks, транзакции | Не подменяет PostgreSQL SQLite в concurrency tests |
| Worker | Inbox processing, expiration, reminders, outbox delivery, lease recovery | Не запускается внутри каждого HTTP worker |
| MAX HTTP client | REST protocol, TLS, timeout, error classification | Не обещает exactly-once delivery |
| Mini-app | Мои записи, пропуск, coordinator screens/check-in | Не распределяет capacity и не решает права |
| PostgreSQL | Единственный источник business truth и очередей доставки | Не хранит bot token или ненужную PII |

Процессы `api` и `worker` используют один versioned image, одну schema и общий domain module. PostgreSQL отдельно. Один worker replica для MVP; correctness leases сохраняется при случайном запуске второго, но rate limit согласуется отдельно перед масштабированием.

### Bot / mini-app split

**Бот:** start → карточка занятия → вступить/выйти из очереди → offer notification → accept/decline → cancel booking → status/reminder. «Место освободилось» содержит срок и две callback-кнопки. Нажатие «Пропуск» открывает mini-app через подтверждённые возможности MAX-07/13.

**Mini-app:** мои записи; один пропуск с QR и кодом; coordinator sessions/detail/counts/create/cancel/check-in. При заходе без маршрутного payload открываются «Мои записи». Координаторский доступ определяется backend membership. Figma возможна в M7/M9 при необходимости, не является зависимостью архитектуры.

## 3. Domain model

Время — PostgreSQL `timestamptz`, хранение UTC, отображение `Europe/Moscow`. Идентификаторы сущностей — UUID; MAX identity в БД — bigint, в собственном JSON API передавать строкой, чтобы не зависеть от безопасного диапазона JS number. FIFO tie-breaker — отдельный возрастающий bigint `queue_seq`; последовательность может иметь пропуски.

| Entity | Существенные поля / связи | Ограничения |
|---|---|---|
| Organization | id, name, is_demo, demo_run_id | Tenant boundary |
| OrganizerMembership | organization_id, user_id, role=COORDINATOR, active | UNIQUE(org,user); права scoped на org |
| MaxUser | id/internal, max_user_id, bot_started_at, delivery_state | UNIQUE(max_user_id); не хранить телефон, ip, аватар |
| Venue | id, organization_id, name, address, timezone | FK organization |
| EventSession | id, organization_id, venue_id, title, description, starts_at, ends_at, capacity, waitlist_enabled, status, instructions, is_demo, demo_run_id, created_at | capacity > 0; ends_at > starts_at; venue того же tenant |
| Booking | id, session_id, user_id, status, source_offer_id nullable, created_at, cancelled_at, cancellation_reason | partial UNIQUE(session,user) WHERE CONFIRMED; UNIQUE(source_offer_id) WHERE NOT NULL |
| WaitlistEntry | id, session_id, user_id, status, joined_at, queue_seq, created_at, left_reason | partial UNIQUE(session,user) WHERE WAITING/OFFERED |
| Offer | id, session_id, waitlist_entry_id, user_id, status, expires_at, created_at, accepted_at | UNIQUE(waitlist_entry_id): одна попытка на entry; согласованные session/user через composite FK |
| Pass | id, booking_id, token, short_code, revoked_at, created_at | UNIQUE(booking_id), UNIQUE(token); UNIQUE short_code; оба случайные, без PII |
| CheckIn | id, pass_id, checked_at, checked_by | UNIQUE(pass_id), FK checked_by |
| NotificationOutbox | id, kind, aggregate_id, recipient_user_id, dedupe_key, status, attempts, next_attempt_at, lease_until, claim_token, external_message_id, last_error_code | UNIQUE(dedupe_key); durable state |
| AuditLog | id, event_type, aggregate_id, actor_id nullable, occurred_at, correlation_id, minimal metadata | Append-only; событие только фактического перехода |
| WebhookInbox | id, delivery_hash, normalized_event, status, attempts, next_attempt_at, lease_until, claim_token | UNIQUE(delivery_hash); минимальные поля для повторной обработки |
| CommandReceipt | actor_id, command_id, action, request_hash, resource_type, resource_id, created_at | UNIQUE(actor_id,command_id); защита повторных commands |

Последние две таблицы — технические, не расширение продукта: inbox нужен для ACK после durable save, receipt — для retry старой команды после изменения состояния. Raw webhook без необходимости не хранить; нормализованный event содержит только actor, тип, immutable resource ID, command ID и необходимые callback/message поля. Inbox hash считается до отбрасывания лишних полей, без хранения исходного body.

```mermaid
erDiagram
  Organization ||--o{ Venue : owns
  Organization ||--o{ EventSession : runs
  Organization ||--o{ OrganizerMembership : authorizes
  MaxUser ||--o{ OrganizerMembership : has
  Venue ||--o{ EventSession : hosts
  EventSession ||--o{ Booking : contains
  EventSession ||--o{ WaitlistEntry : queues
  MaxUser ||--o{ Booking : books
  MaxUser ||--o{ WaitlistEntry : waits
  WaitlistEntry ||--o| Offer : receives
  Offer o|--o| Booking : converts
  Booking ||--o| Pass : grants
  Pass ||--o| CheckIn : records
```

ER показывает конечную schema; таблицы Pass/CheckIn создаются в M2 согласно плану M2,
а выдача пропуска и check-in use case появляются в M8. Уточнение исправляет прежнюю
двусмысленную фразу «Pass появляется в M8»; пользователь явно включил модели в M2.
Composite FK закрепляет Offer(session_id,user_id,waitlist_entry_id) → WaitlistEntry;
Booking source_offer связывается с теми же session/user. Pass validity не дублирует статус Booking.

## 4. Exact domain invariants

Для session s: **K = capacity**, **C = count(Booking.status=CONFIRMED)**, **A = count(Offer.status=ACTIVE)**, **F = K − C − A**. A включает просроченные, но ещё не переведённые из ACTIVE строки: это безопасная временная резервация. Прежде чем распределять capacity, transaction нормализует просроченные предложения.

1. **I01:** K > 0; 0 ≤ C ≤ K на каждом committed состоянии.
2. **I02:** Для (session,user) максимум одна CONFIRMED booking. DB partial unique.
3. **I03:** Для (session,user) максимум одна WAITING/OFFERED entry. DB partial unique.
4. **I04:** 0 ≤ A ≤ K − C; эквивалентно C + A ≤ K. Booking и offer резервируют одну и ту же capacity; новое место не выдаётся при F=0.
5. **I05:** Следующий кандидат — минимальный `(joined_at, queue_seq)` среди WAITING этой session. `joined_at` назначается сервером под session lock. SKIP LOCKED для выбора человека запрещён: он нарушил бы FIFO.
6. **I06:** Accept разрешён только аутентифицированному owner offer; owner проверяется даже при повторе принятого offer.
7. **I07:** ACTIVE принимается только если DB decision time < expires_at и session допускает запись. При равенстве срок истёк. DECLINED/EXPIRED/CANCELLED не принимаются.
8. **I08:** Accept любого одного offer создаёт максимум одну booking; повтор ACCEPTED возвращает ту же booking и её **текущий** статус, даже если она позже CANCELLED. Не создаёт новую.
9. **I09:** Cancel конкретной booking меняет её максимум один раз; повтор не освобождает второе место и не создаёт повторный outbox/audit event.
10. **I10:** CheckIn одного pass создаётся максимум один раз; повтор → «Пропуск уже использован», с прежним checked_at.
11. **I11:** ACTIVE offer ↔ его entry OFFERED; ACCEPTED offer → entry FULFILLED + ровно одна историческая booking от offer. Booking может быть позже отменена.
12. **I12:** CONFIRMED booking и active waitlist entry одного пользователя в одной session одновременно отсутствуют. Cross-table правило обеспечивается общей session transaction, не обычным CHECK.
13. **I13:** В CANCELLED session нет CONFIRMED bookings/ACTIVE offers/active waitlist. В COMPLETED нет ACTIVE offers/active waitlist, но исторические CONFIRMED bookings сохраняются.
14. **I14:** Pass существует максимум один на booking. Для нового check-in нужны CONFIRMED booking, незавершённая/неотменённая session, valid pass, correct organization и session, отсутствие CheckIn.
15. **I15:** Переход, его AuditLog и обязательное уведомление Outbox коммитятся вместе; доставка может быть позже или повториться.
16. **I16:** Ни API, ни worker, ни seed/admin не меняют seat-related state в обход session lock. Capacity после публикации неизменна в MVP; изменение — отдельная будущая операция с I01/I04.
17. **I17:** Все отношения принадлежат одному tenant. Наличие чужого UUID/QR/short code не предоставляет membership.

I01/I04 — межстрочные инварианты, их нельзя честно объявить обычным SQL CHECK. Защита: единственный write path, session row lock, права DB без доступа внешних клиентов, concurrency tests. Миграции/ручные админские SQL не должны обходить правила; отдельные triggers для MVP не вводятся.

## 5. State machines

### Booking

```mermaid
stateDiagram-v2
  [*] --> CONFIRMED: direct booking / accept / seed
  CONFIRMED --> CANCELLED: owner cancel / session cancellation
  CANCELLED --> [*]
```

Повтор cancel — no-op. Обратного перехода нет; повторная запись создаёт другой id. Owner cancel после check-in запрещён (`409 ALREADY_CHECKED_IN`), чтобы посещённое место не перераспределялось. Coordinator cancel session после факта посещения сохраняет CheckIn в истории, отзывая дальнейший допуск. После COMPLETED обычная отмена записи недоступна.

### WaitlistEntry

```mermaid
stateDiagram-v2
  [*] --> WAITING: join
  WAITING --> OFFERED: FIFO offer
  WAITING --> LEFT: leave / cancel session / close
  OFFERED --> FULFILLED: accept
  OFFERED --> LEFT: decline / expire / leave / cancel / close
  FULFILLED --> [*]
  LEFT --> [*]
```

Decline/expiration **не возвращают** человека в начало очереди. Новый join по явному действию создаёт новую entry с новым joined_at в хвосте; UI это объясняет. Leave у OFFERED отменяет ACTIVE offer в той же transaction и запускает распределение следующему. Старый leave payload адресует конкретную entry, а не «текущую entry пользователя».

### Offer

```mermaid
stateDiagram-v2
  [*] --> ACTIVE: reserve free capacity
  ACTIVE --> ACCEPTED: owner accepts before deadline
  ACTIVE --> DECLINED: owner declines
  ACTIVE --> EXPIRED: DB time reaches expires_at
  ACTIVE --> CANCELLED: leave / cancel session / close
  ACCEPTED --> [*]
  DECLINED --> [*]
  EXPIRED --> [*]
  CANCELLED --> [*]
```

Offer TTL configurable, demo 20 минут, `expires_at = min(created_at + TTL, starts_at)`. После начала занятия новые booking/offer/join/accept не разрешены; оставшиеся ACTIVE становятся EXPIRED по deadline. Нельзя продлевать offer повторной отправкой уведомления. Ошибка доставки сама по себе не меняет offer: B может получить состояние через «Статус» до срока.

### Session

```mermaid
stateDiagram-v2
  [*] --> DRAFT
  DRAFT --> OPEN: publish, free capacity
  OPEN --> FULL: C plus A equals K
  FULL --> OPEN: C plus A less than K
  DRAFT --> CANCELLED: cancel
  OPEN --> CANCELLED: cancel
  FULL --> CANCELLED: cancel
  OPEN --> COMPLETED: ends_at reached
  FULL --> COMPLETED: ends_at reached
  CANCELLED --> [*]
  COMPLETED --> [*]
```

OPEN/FULL — сохранённая проекция C+A для опубликованной session; пересчитывается в той же transaction. FULL означает отсутствие свободного для распределения места, включая offers; UI отдельно показывает confirmed/active offers. Не полагаться на status для подсчёта capacity. После starts_at запись закрыта по времени, даже если status ещё OPEN. Check-in до ends_at разрешён. Worker на ends_at переводит в COMPLETED, terminalizes entries/offers; delayed worker не продлевает право accept/check-in. DRAFT не доступна участнику. Отменённую session не переоткрывать; новое занятие — новый id.

### Pass / CheckIn lifecycle

```mermaid
stateDiagram-v2
  [*] --> VALID: booking confirmed, pass issued
  VALID --> USED: check-in transaction
  VALID --> REVOKED: booking or session cancelled
  VALID --> CLOSED: session ended
  USED --> [*]
  REVOKED --> [*]
  CLOSED --> [*]
```

VALID/USED/CLOSED — вычисляемое представление, не независимые статусы для записи. Pass хранит `revoked_at`; USED определяется CheckIn. При отмене после посещения audit/check-in не удаляются, UI показывает «посещение отмечено; занятие отменено». CheckIn не освобождает capacity. QR содержит случайный 128-bit+ token без PII, не URL с authority. Short code — 10 символов Crockford Base32 от CSPRNG; уникальность проверяется БД с ограниченным повтором генерации. Поиск/допуск только authenticated coordinator API. Не хранить QR/code в access logs; выдача pass только owner с `Cache-Control: no-store`.

## 6. Transaction strategy

### Общий протокол

Isolation — READ COMMITTED. Один AsyncSession на request/job (ORM-01). Предварительное чтение допускается только для immutable session_id; под lock перечитать все mutable состояния свежим SELECT, не из устаревшей ORM identity map.

Порядок: **EventSession FOR UPDATE → membership FOR SHARE при coordinator mutation → чтение CommandReceipt → связанные domain writes / audit / outbox → запись receipt → commit**. Receipt читается без row lock; уникальность ключа защищает DB constraint. Связанные строки изменяются только после общего session lock: отдельные FOR UPDATE на booking/entry/offer не нужны. Все domain commands идут через session lock, поэтому разные занятия независимы, кроме конфликта одного actor/command key. Операции с несколькими session в MVP не нужны; будущий reset должен обрабатывать session в порядке id. Никогда не ждать session lock, удерживая outbox/inbox row lock от claim.

DB decision time = `clock_timestamp()` после получения session lock. `now()` в PostgreSQL фиксирует начало transaction и не подходит для решения accept после долгого ожидания блокировки. В transaction один decision timestamp для проверок и переходов. Семантика срока — момент успешной проверки под lock, не время клика и не wall-clock commit; короткая transaction, никаких сетевых вызовов.

M4: максимум **3 попытки всего (2 повтора)** всей transaction при PostgreSQL 40P01/40001, с jitter 10–50 ms × номер повтора. Единственный повторяемый unique conflict — SQLSTATE 23505 с constraint_name=uq_receipt_actor_command; после rollback новая transaction читает receipt победителя и возвращает current resource либо IDEMPOTENCY_CONFLICT. Другие unique/validation/permission errors не повторяются. Lock timeout фиксирован 2 секунды; statement_timeout по умолчанию 5 секунд на statement, настраивается (это не общий deadline transaction). Timeout не трактуется как успех и не ретраится внутри сервиса. При неизвестном commit outcome нет автоматического retry: caller повторяет тот же immutable command key/target, а сервис под lock сначала читает receipt. Подробности и границы проверки — §18.

### T1 Cancel booking

1. Resolve session, acquire lock, authenticate owner и перечитать booking.
2. CANCELLED → вернуть текущее состояние без изменений. CONFIRMED после check-in/COMPLETED → отказ по политике выше.
3. CONFIRMED → CANCELLED; cancelled_at/reason; существующий pass revoke.
4. Audit booking_cancelled + cancellation outbox.
5. Если session ещё открыта по времени: expire due offers; выполнить T2 для F свободных мест. Пересчитать OPEN/FULL.
6. Записать receipt, commit. Ни одной отправки MAX внутри transaction.

### T2 Create offer / allocate (внутри уже взятого session lock)

1. Проверить OPEN/FULL, waitlist_enabled, decision time < starts_at.
2. Terminalize все due ACTIVE; их entries → LEFT(reason=expired), audit/outbox. Это одна общая процедура, без рекурсивных вызовов allocator.
3. Посчитать C и A свежими запросами. Если F≤0, закончить.
4. Выбрать WAITING FIFO `(joined_at, queue_seq)`, проверить отсутствие CONFIRMED booking. Несогласованность данных — rollback + alert, не тихий обход очереди.
5. Entry → OFFERED, создать ACTIVE offer, deadline и unique outbox `offer_created:{offer_id}`; audit. Повторять до F=0 или конца WAITING.
6. Пересчитать status, commit вместе с вызывающей operation. Отдельный maintenance вызов сам создаёт transaction с тем же lock.

**Прямая запись:** `book_session` использует этот же протокол. Сначала обслужить существующих WAITING. Только при F>0 и отсутствии активной entry этого пользователя создать CONFIRMED booking; на FULL предложить очередь. А не давать новичку capacity, ожидаемую очередью. Дополнительный endpoint `POST /api/sessions/{id}/bookings` нужен для нормального использования, но seed A в demo создаётся административно тем же domain путём.

### T3 Accept offer

1. Lock session; перечитать offer; проверить owner до выдачи любых данных.
2. ACCEPTED → найти booking по source_offer_id, вернуть её актуальный status; никаких новых ресурсов. Это допустимо и после последующей отмены session.
3. Если session CANCELLED/COMPLETED, отказ. Иначе проверить ACTIVE и decision time < expires_at/starts_at.
4. Due ACTIVE → EXPIRED и entry LEFT; allocator и audit/outbox; **commit этого перехода**, затем транспорт возвращает `409 OFFER_EXPIRED`. Не бросать исключение, которое откатит expiration.
5. Проверить C<K и C+A≤K, собственная резервация всё ещё ACTIVE, entry OFFERED. В одной transaction: offer ACCEPTED, entry FULFILLED, booking CONFIRMED с source_offer_id; с M8 — pass; audit offer_accepted/booking_confirmed и booking notification outbox.
6. A уменьшается на 1, C увеличивается на 1, сумма не меняется. Пересчитать projection, commit.

### T4 Expire offer

1. Worker выбирает кандидатов по индексу `(status,expires_at)` без удержания их locks.
2. Для каждой session acquire session lock, перечитать; due predicate `status=ACTIVE AND expires_at≤decision_time`.
3. EXPIRED + LEFT + audit/outbox; завершённые offers — no-op.
4. T2 назначает реально свободные места следующим, если время/статус позволяют. При starts_at очередь уже не распределяется.
5. Commit. Worker retry не создаёт второго offer благодаря statuses/constraints/outbox keys.

### T5 Check-in

1. Вход: session_id и **ровно один** QR token/short code. Найти кандидата без разглашения чужого tenant.
2. Lock session, проверить active coordinator membership под shared lock, совпадение session/organization, перечитать pass/booking.
3. Если CheckIn существует и caller уполномочен: вернуть `200 already_checked_in`, прежнее время и текст «Пропуск уже использован». Исторический факт не зависит от последующего завершения.
4. Для нового check-in: booking CONFIRMED, pass не отозван, session OPEN/FULL, decision time < ends_at. Для MVP ранний check-in допустим с публикации занятия — это позволяет честно показать demo «завтра 19:00» сейчас. UI координатора явно указывает дату; отдельного временного окна в MVP нет.
5. INSERT CheckIn + audit checked_in; commit. UNIQUE(pass_id) — дополнительная защита. Отсутствующий/чужой код — нейтральный 404; неверная session — 409 без PII.

### Остальные переходы

- `decline_offer`: lock, owner, ACTIVE→DECLINED (либо EXPIRED, если срок вышел), entry LEFT, allocator, audit/outbox.
- `leave_waitlist`: target entry id + owner; WAITING→LEFT; OFFERED→LEFT и offer CANCELLED; allocator. Повтор terminal entry ничего не меняет.
- `cancel_session`: lock, coordinator membership, terminal CANCELLED no-op; COMPLETED запрещена. CONFIRMED→CANCELLED, ACTIVE→CANCELLED, WAITING/OFFERED→LEFT; revoke passes; audit/outbox на затронутых получателей; **allocator не запускать**. CheckIn остаётся историей.
- `complete_session`: только если ends_at≤DB time; закрыть активные entry/offer, сохранить bookings/check-ins; никаких новых мест.
- `join_waitlist`: только published future session и waitlist_enabled. CONFIRMED → current booking; WAITING/OFFERED → existing entry; иначе новая WAITING и allocator. При свободном месте показать также возможность direct booking; join не означает подтверждение.

### Concurrency cases и ожидаемый linearization

| Гонка | Допустимый итог |
|---|---|
| Два accept одного offer | Один создаёт booking, второй возвращает тот же id |
| Два разных accept при K=1 | Два ACTIVE не должны возникнуть; проверка состояния отказывает несовместимому; C≤1 |
| Accept vs expire | Победитель lock оценивает DB time; expired не принимается; accepted worker не отменяет |
| Две отмены одной booking | Освобождение ровно один раз |
| Две отмены разных bookings | Последовательно создают до двух резервов FIFO, без дублирования |
| Cancel session vs accept | Accept первым → последующая отмена отменяет новую booking; cancel первым → accept отказ |
| Cancel booking vs accept | Операции сериализуются: если отменяют booking от уже принятого offer, retry accept не воскрешает её; отмена другой booking не дублирует резерв |
| Direct booking vs allocate | Первый lock выполняет FIFO allocation; зарезервированное offer место не крадётся |
| Check-in vs cancel booking | Check-in первым → owner cancel отказ; cancel первым → новый check-in отказ |
| Check-in vs cancel session | Check-in первым остаётся audit-фактом; cancel первым запрещает новый check-in |

## 7. Idempotency и обработка входящих событий

Webhook: проверка secret/размера/JSON → нормализация → INSERT inbox с hash canonical JSON исходного события → commit → 200. DB outage → 503, ACK не отправляется заранее. Подлинное неизвестное событие: безопасный no-op 200, счётчик schema drift, без raw payload в логах. Неподлинное событие → 403. MAX-03/04 подтверждают протокол доставки, выбранный durable inbox — наше архитектурное решение.

Inbox hash — оптимизация повторной доставки, **не единственный гарант business effect**. Случайные одинаковые события не должны менять correctness. callback_id недостаточен для dedupe. Подписка ограничивается bot_started/message_created/message_callback и нужными stop-событиями (MAX-05).

На мутации собственного API требуется UUID `Idempotency-Key`; scope `(actor, key)`, stored action + canonical request hash. В bot callback command ID генерируется при формировании кнопки. Receipt атомарен с domain effect. Совпадающий key+payload возвращает текущий ресурс; key с другим action/payload → 409. Старая кнопка join после LEFT возвращает terminal entry и предлагает **новую** карточку с новым command ID, не вступает автоматически. Исторические receipts сохраняются до удаления demo-run/срока хранения; после cleanup terminal domain IDs всё равно не переиспользуются.

Inbox claim — короткая transaction с lease. Обработка domain + inbox DONE в одной следующей transaction, с проверкой claim token. При crash после business commit DONE уже сохранён; если commit неизвестен, повтор проверяет receipt. Долгие external calls вынесены в outbox. Poison events после 8 попыток → FAILED с alert и ручным повтором после исправления причины.

## 8. Outbox, worker и failure handling

Состояния outbox: PENDING → PROCESSING → SENT; временная ошибка → PENDING с next_attempt_at; исчерпание лимита/permanent error → FAILED; устаревшее domain notification → SUPPRESSED. Dedupe key определяет **факт**, например `booking_confirmed:{booking_id}`, `reminder:{booking_id}:24h`.

Worker stages: inbox batch → expiration/close batch → reminders → delivery batch; небольшие batches исключают starvation. Tick 1 секунда, batch 20 — настраиваемые defaults. Нет зависимости от локального timezone процесса. Reminder назначается за 24 часа до занятия; если booking появилась позже, пропущенное напоминание не догоняется. Перед отправкой reminder проверить CONFIRMED и будущую session.

Claim outbox через FOR UPDATE SKIP LOCKED, записать 60s lease и уникальный claim_token, commit. Сетевая отправка **вне DB transaction**: connect timeout 3s, total attempt budget 10s. Завершение только условным UPDATE по claim_token. Истёкший lease позволяет recovery; старый worker не перезаписывает более новый результат. При втором worker business correctness сохраняется, но перед рабочим multi-replica deployment необходим общий rate limiter.

Перед отправкой offer проверить ACTIVE/deadline/session; если устарел — SUPPRESSED. Между проверкой и network send возможна гонка: пользователь может увидеть уже недействительное предложение. Это допустимое ограничение; callback всегда перечитывает DB и объясняет актуальный статус. Не держать lock во время сети ради устранения этой гонки.

Минимальные AuditLog event types: `waitlist_joined`, `booking_cancelled`, `offer_created`, `offer_accepted`, `offer_declined`, `offer_expired`, `booking_confirmed`, `checked_in`, `event_cancelled`, `notification_failed`. Идемпотентный no-op не создаёт новый domain event. `notification_failed` пишется при terminal FAILED атомарно с этим статусом outbox; временная попытка — operational log без повторного domain event. Причина LEFT и переход COMPLETED также сохраняются как технический audit, чтобы история была объяснима.

| Failure | Поведение |
|---|---|
| Network timeout / 5xx / 429 | До 8 attempts; backoff с jitter, base 2s, cap 300s; учитывается срок актуальности |
| 400/401/403/404 и прочие обычные 4xx | Не повторять автоматически; FAILED, классификация и alert; 401 останавливает новые MAX sends до исправления token |
| 200 с success=false / malformed response | Не отмечать SENT; classify protocol failure, ограниченная диагностика без secrets; не ретраить неизвестную permanent ошибку бесконечно |
| Retry-After | Не считать гарантией MAX (MAX-16); до отдельного подтверждения используем свой backoff |
| Crash после принятия сообщения MAX, до SENT | Возможна повторная отправка. Business effect не повторяется |
| MAX недоступен | Booking/offer сохраняются; retry; пользователь видит status/mini-app; срок предложения не замораживается |
| PostgreSQL недоступен | /ready 503; мутация не подтверждается; /health отражает только процесс |
| Worker остановлен | API может читать/принимать действующий offer; outbox задерживается; overdue offer accept сам выполняет expiry; alert на lag |
| Недоступна камера/Bridge | Ручной code; при отсутствии authenticated initData — экран «Откройте в MAX», без фальшивого входа |

Проектные health indicators: pending oldest age, failed count, inbox lag, overdue ACTIVE, worker heartbeat. Heartbeat/lag проверяются operational smoke и coordinator diagnostics, а не превращают `/ready` в зависимость от доступности MAX на каждый запрос. Liveness не должен запускать рестарты из-за краткого внешнего сбоя.

## 9. Authentication, authorization, security

### Mini-app authentication (MAX-09/10/11)

Frontend получает raw `window.WebApp.initData` и передаёт в собственный `X-Max-Init-Data` header через HTTPS. Это **наш** HTTP contract, не MAX endpoint. Строка живёт только в памяти, не localStorage, не URL backend запросов. Backend для каждого запроса:

1. Разбирает пары по первому `=`, отклоняет повторы ключей, malformed encoding, отсутствующий/повторный hash.
2. URL-декодирует значения ровно на нужном уровне; raw initData уже извлечена из внешнего URL fragment. Не выполнять слепое double decode.
3. Исключает hash, сортирует все остальные ключи, соединяет `key=value` через LF.
4. `secret_key = HMAC_SHA256(key="WebAppData", message=BOT_TOKEN)`.
5. `expected = hex(HMAC_SHA256(key=secret_key, message=canonical_string))`; constant-time compare.
6. Только после подписи разбирает user, проверяет age ≤3600s и future skew≤30s. Последний предел — политика проекта.

Backend secret не попадает в JS. Некорректная подпись/время/identity → 401; пользователь повторно открывает mini-app. Изменение routing payload не должно менять права. Fixture tests включают кириллицу, `%`, `+`, encoded `=`, дубли, unknown signed fields, missing user, stale/future timestamps. Производственный bot token для unit fixtures не нужен.

### Bot authentication и authorization

Webhook secret + TLS подтверждают канал; actor из документированного event, для callback — MAX-05. `payload` содержит только команду и id, не identity/role. Private dialog — путь MVP; групповые payload не дают право на чужую booking.

Member проверяется по `(actor_id, session.organization_id, active)` на **каждом** coordinator запросе. При mutation membership читается `FOR SHARE` после session lock: конкурентная revocation ждёт окончания допустимой операции. Для actor без membership — 403, для чужих пользовательских ресурсов — 404. Нет role из query string, нет admin password во frontend. Membership bootstrap — локальная административная CLI с явными MAX id, не публичный endpoint самоназначения.

### Дополнительные меры

- .env вне Git, .env.example с пустыми values, .gitignore/.dockerignore; platform env для Railway. Separate bot token и webhook secret, секретные headers/body redact.
- HTTPS для внешнего API/UI/webhook; TLS verification всегда включена, CA bundle отдельно от bot credentials.
- Same-origin UI/API; dev CORS только точный localhost origin; без wildcard credential CORS. JSON Content-Type и custom auth header. CSP согласовать с реальным embedding MAX, не ставить без проверки `frame-ancestors 'none'`.
- Проверять input длины/enum/UUID, не HTML-render user text; parameterized SQL. Webhook body cap 256 KiB — проектный предел, проверяется на реальных fixtures.
- Authenticated check-in: rate limit на actor 30 attempts/minute, общая защита ingress; при одном api instance допустим local limiter, перед масштабированием shared enforcement. Failed-code ответы не раскрывают PII.
- Pass token является предъявляемым пропуском, не identity владельца. Пересланный QR сам по себе не позволяет стороннему пользователю вызвать check-in, но координатор может отметить предъявителя: физическая проверка личности вне scope MVP.
- Retention: demo inbox успешных событий 7 дней; failed events/audit/receipts до завершения периода проверки, затем controlled cleanup demo данных. Real pilot retention определяется отдельно, не считается решённой правовой задачей M0.
- Public pitch без credentials; приватный служебный PDF для жюри готовится отдельно в M13/M14 по согласованному каналу. Никакой отправки в M0.

## 10. Собственный REST API — проектный contract

Все mutating domain endpoints используют общий service layer, независимо от bot/HTTP. Формат ошибки `{error:{code,message},request_id}` без traceback. HTTP 422 — input; 401 — authentication; 403 — coordinator permission; 404 — missing/inaccessible; 409 — domain conflict; 503 — retryable infrastructure failure.

| Endpoint | Actor / результат |
|---|---|
| GET /health; GET /ready | Public, без внутренних данных; process / DB+schema ready |
| POST /integrations/max/webhook | MAX authenticated channel; durable ACK 200 |
| GET /api/me | MAX user; basic identity and own memberships |
| GET /api/sessions/{id} | User; published session and own participation state |
| POST /api/sessions/{id}/bookings | User; direct booking 201, replay 200, no capacity 409 |
| POST /api/sessions/{id}/waitlist | User; new entry 201 / existing 200 |
| DELETE /api/waitlist/{entry_id} | Owner; terminal no-op 200; immutable target |
| POST /api/offers/{id}/accept; POST /api/offers/{id}/decline | Owner; state result 200; expired/conflict 409 |
| POST /api/bookings/{id}/cancel | Owner; current booking 200 |
| GET /api/my/bookings; GET /api/bookings/{id}/pass | Owner; pass only for valid/current or explicit historical status |
| GET /api/admin/sessions; GET /api/admin/sessions/{id} | Coordinator scoped list/detail/counts/statistics |
| POST /api/admin/sessions; POST /api/admin/sessions/{id}/publish | Coordinator; create DRAFT / publish |
| POST /api/admin/sessions/{id}/cancel | Coordinator; terminal update |
| POST /api/admin/checkin | Coordinator; {session_id,token OR short_code}; 201 first / 200 already |

API содержит только необходимый сценарий. Отдельный REST endpoint create-offer пользователю не предоставляется. OpenAPI 3.1 и DATA-API.yaml оформляются в M13, schema последнего уточняется у организаторов (PDF стр. 10), не изобретается как официальный стандарт.

## 11. Demo architecture и data flow

Demo organization «Парки Казани — DEMO», venue «Творческий павильон — DEMO», session «Гончарный мастер-класс», бесплатно, K=1. starts_at — **завтра 19:00 Europe/Moscow относительно запуска seed**, ends_at=20:00. Real A/B/coordinator MAX IDs задаются локально/через secrets, не коммитятся. A/B заранее запускают бота; coordinator membership bootstrap подтверждён. Без этих credentials domain tests используют synthetic IDs, но не называются MAX end-to-end.

```mermaid
sequenceDiagram
  participant A as Участник A
  participant X as MAX
  participant API as Webhook API
  participant W as Worker
  participant D as PostgreSQL
  participant B as Участник B
  participant UI as Mini-app
  participant C as Координатор
  A->>X: Не смогу прийти
  X->>API: callback
  API->>D: durable inbox commit
  API-->>X: 200
  W->>D: lock session, cancel A, offer B, outbox, commit
  W->>X: offer message
  X-->>B: Подтвердите до HH:MM
  B->>X: Подтверждаю
  X->>API: callback
  API->>D: durable inbox commit
  API-->>X: 200
  W->>D: lock, validate, accept, booking, pass, outbox, commit
  W->>X: Вы записаны + открыть пропуск
  B->>UI: Открыть в MAX
  UI->>API: initData + GET pass
  API->>D: owner read
  API-->>UI: QR и short code
  C->>UI: Scan или ручной code
  UI->>API: authenticated check-in
  API->>D: lock + membership + UNIQUE CheckIn
  API-->>UI: Посещение отмечено
```

План на 60–90 секунд: 0–15s B показывает «Вы в очереди. Это пока НЕ запись»; 15–30s A отменяет; 30–50s B принимает; 50–65s открывает пропуск; 65–90s coordinator вводит код/сканирует. Это цель репетиции M14, не измеренный результат M0. Test deadline path показывать отдельным сценарием с коротким configured TTL, не задерживать главный показ 20 минут.

**Reset:** только CLI, отдельный demo environment, `DEMO_MODE=true` и явный demo organization id, проверка is_demo всех затрагиваемых связей. Остановить/дождаться worker sends, взять locks старых demo sessions, отменить старые active состояния и pending notifications, revoke passes; создать новый demo_run_id и новые session/resource IDs. История и недемо-данные не удаляются. Старые callbacks адресуют старые terminal ресурсы; старые проходы не становятся действительными. Reset не меняет MAX пользователей глобально. Возобновить worker после commit. Повтор reset одного run-command id идемпотентен; новая репетиция требует нового run id.

Прогон: seed → flow → повторный accept/check-in → reset → flow; snapshot sentinel non-demo rows до/после reset доказывает изоляцию. На экранах/сообщениях явная маркировка DEMO. Объяснение expired: «Время подтверждения закончилось. Можно снова встать в очередь»; cancelled booking: «Вы отменили запись»; cancelled session: «Организатор отменил мероприятие».

## 12. Deployment design / Railway

В M0 deployment не выполняется. Локальный итог M11 — `docker compose up --build`: postgres с volume/healthcheck, one-shot migrations, api (static frontend внутри), worker. Vite только developer tooling; compose production запуска не требует отдельного Node server. Все необходимые image builds из исходников; зависимости locked. Время сборки ≤5 min после предварительной загрузки base images измеряется на описанной машине (PDF стр. 9).

Предлагаемый один внешний provider — **Railway**, по выбору пользователя. M14: PostgreSQL service с persistent storage, api image с публичным TLS domain, worker без публичного ingress; DATABASE_URL через environment references; миграции один раз до запуска соответствующей версии. Проверить /ready, публичный HTTPS:443 webhook, TLS/CA, outgoing MAX и restart persistence. Railway healthcheck проверяет запуск deployment, не доказывает постоянную доступность (HOST-01/02). Backups/restore rehearsal отдельно. Стоимость, аккаунт, регион хранения реальных пользовательских данных и доступность из сети MAX требуют решения до внешней публикации; их соответствие закону не объявляется проверенным.

## 13. Proposed project tree

Только предложение; эти папки/файлы **не создаются на M0**.

```text
mesto-est/
  ARCHITECTURE.md
  IMPLEMENTATION_PLAN.md
  README.md / PRODUCT.md / DEMO.md / PITCH.md
  MAX_INTEGRATION_MATRIX.md / REQUIREMENTS_TRACEABILITY.md
  openapi.json / DATA-API.yaml
  .env.example / .gitignore / .dockerignore
  compose.yaml
  backend/
    pyproject.toml / requirements.lock / Dockerfile / alembic.ini
    migrations/
    src/mesto_est/
      main.py / settings.py / db.py
      auth/max_init_data.py / auth/permissions.py
      participation/models.py / participation/states.py
      participation/service.py / participation/allocation.py
      participation/queries.py
      checkin/models.py / checkin/service.py
      organizations/models.py
      integrations/max/client.py / webhook.py / schemas.py / bot.py
      messaging/models.py / inbox.py / outbox.py / retry.py
      worker.py / demo.py / api.py / audit.py
    tests/
      unit/ / integration/ / concurrency/ / max/ / security/ / e2e/
  frontend/
    package.json / package-lock.json / tsconfig.json / vite.config.ts
    src/api.ts / bridge.ts / App.tsx
    src/pages/MyBookings.tsx / Pass.tsx
    src/pages/CoordinatorSessions.tsx / CoordinatorDetail.tsx / CheckIn.tsx
    src/components/StatusMessage.tsx
  docs/
    verification/ / sources/ / submission/
  scripts/verify_compose.ps1 / scripts/verify_submission.py
  .github/workflows/ci.yml
```

## 14. Риски, неизвестные и критерии пересмотра

| ID | Риск / неизвестное | Влияние и действие |
|---|---|---|
| R01 | Любой write path обходит session lock | Переполнение capacity; review всех writers, DB concurrency tests M4/M10 |
| R02 | Истёкшее время проверено до ожидания lock | Поздний accept; DB clock после lock и barrier test |
| R03 | Deadlock/долгая session cancellation | Общий порядок locks, bounded statements; MVP малые занятия; массовые event операции пересмотреть до масштаба |
| R04 | MAX network/CA/domain changes | MAX-01, живой TLS smoke; never disable verification |
| R05 | Отправка успешна, outbox ACK потерян | Возможны дубли сообщений; domain idempotency; не обещать exactly-once |
| R06 | Webapp start fields отличаются по клиентам | Использовать routing как hint; «Мои записи» fallback; server auth неизменен |
| R07 | QR reader недоступен | Manual code основной обязательный fallback; проверить web/mobile |
| R08 | Нет выданного bot token/прав настройки | Блокирует live M5/M7/M14, не M1–M4 и не offline contract tests |
| R09 | Нет A/B/coordinator MAX accounts | Блокирует живое demo evidence; нужны 2 участника и координатор (роль можно совместить с A после отмены) |
| R10 | Нет точной schema DATA-API / способа evaluator auth | Блокирует machine submission M13, не domain. Получить sample/schema и способ передачи short-lived initData, не вводить production auth bypass |
| R11 | Private slide credentials vs public repository | Separate private delivery, dedicated demo credentials; согласовать канал с организаторами |
| R12 | Railway budget/account/region/reachability | Блокирует внешний M14; локальные milestones не зависят |
| R13 | Синтетическая ценность выдана за доказанный спрос | PRODUCT/PITCH маркируют гипотезы; будущий пилот требует партнёра и измерений |
| R14 | Закрытые/несовместимые лицензии зависимостей | Lockfiles + license inventory M12/M13; использовать только разрешённые зависимости |
| R15 | Браузерные ограничения raw initData/header/CSP | M7 integration fixtures и реальный web embedding; отсутствие identity — fail closed |
| R16 | Сайт хакатона/дополнительные регламенты не получены | Веб-инструмент не открыл официальный сайт из PDF. Это ограничение полноты проверки внешних правил; проверить перед M13, PDF проверен полностью |

**Текущих blockers для M0 нет.** Требующие внешнего ввода неизвестные R08–R12/R16 документированы, не заменены фиктивными интеграциями. Для роста: переносить FIFO/транзакции без изменений, добавляя organizations/venues/квоты; общую очередь всех мероприятий/новые ranking алгоритмы не вводить. Пилот — гипотеза одного партнёра с собственным coordinator, не уже заключённое соглашение.

## 15. План проверки архитектуры

M0 review: каждая I01–I17 связана с transaction/constraint/test milestone; все состояния имеют входы/выходы; проанализированы гонки; notification/booking transaction едина; PDF requirements mapped; все MAX утверждения привязаны к MAX-01–17. Проверка документов не доказывает реализацию — runtime evidence появляется только в M1–M14.

Обязательные будущие tests: PostgreSQL, независимые connections, управляемые barriers вместо случайных sleep, проверка persisted final state после commit; отсутствие token не позволяет помечать live smoke PASS. Тесты на SQLite/моки допустимы для pure logic/HTTP protocol, но не как доказательство concurrency.

## 16. Фактическая schema M2 и уточнения к M0

- Реализованы 14 таблиц, включая минимальный MaxUser, технические WebhookInbox/CommandReceipt
  из §3 и плана M2. Нет обработчиков inbox/outbox, MAX client или domain services.
- Все сущности имеют UUID PK и created_at. Mutable records дополнены updated_at
  (SQLAlchemy onupdate; raw SQL обязан задавать его явно). Membership/receipt имеют UUID PK
  плюс исходный business UNIQUE — единая идентификация без потери гарантий M0.
- Статусы: Python StrEnum и VARCHAR с именованным CHECK PostgreSQL. Это выбранное
  физическое представление enum; оно не требует глобальных PG enum types при downgrade.
  Organization/Venue и неизменяемые факты не получают выдуманных статусов. PassState
  остаётся вычисляемым представлением без status column.
- Все FK — ON DELETE RESTRICT, без каскадного удаления истории. Будущий demo reset
  выполняет явные scoped удаления в обратном порядке зависимостей. Организация определяется
  через EventSession; composite FK запрещают чужую Venue/entry/offer.
- Дополнительные row-local CHECK: статус CANCELLED ↔ cancelled_at, ACCEPTED ↔ accepted_at,
  expiry > created_at, nonnegative attempts, согласованные PROCESSING/lease/token,
  JSON-object payload и формат хешей. Причина — исключить невозможные локальные состояния
  без triggers и обращений к другим строкам. Сервисы меняют сопряжённые поля одним UPDATE.
- Уточнено представление pass token: 32 lowercase hex символа (128 бит при будущей
  CSPRNG-генерации); short code — 10 Crockford Base32. DB проверяет формат и уникальность,
  но не доказывает случайность. Генерация и выдача остаются M8.
- Outbox/Audit aggregate_id и Receipt resource_id — полиморфные ссылки без фиктивных FK.
  Их существование, принадлежность tenant и атомарность обеспечивают будущие сервисы.
  Audit append-only пока является правилом приложения; schema не запрещает владельцу DB
  UPDATE/DELETE. Роли deployment уточняются позднее; защиты от владельца БД не заявлено.
- Только существование actor checked_by защищено FK; активная membership на момент
  посещения — проверка M8. История не зависит от последующего отзыва membership.
- I01 (C≤K), I04, I05–I09, связность статусов I11, I12–I16 и authorization-часть I17
  остаются transaction/service rules. Чистая transition() проверяет лишь ребро графа;
  прямой SQL может изменить старый статус без вызова этого правила. Row locks, FIFO,
  accept/expire/cancel use cases в M2 не реализованы. Ownership/identity links должны быть
  immutable в M3; FK проверяет согласованность, а не историю перемещения записей.

Полный каталог полей/связей, индексов и ограничений: [SCHEMA.md](../../SCHEMA.md).

## 17. Реализация M3: границы подтверждённого поведения

- ParticipationService выполняет одну явную транзакцию на command. Изменение domain,
  AuditLog, NotificationOutbox и CommandReceipt коммитятся вместе; transport не отправляет сообщения.
- Join/leave/book/cancel/accept/decline/cancel-session реализованы. Create-offer — внутренний
  FIFO allocator, не публичный пользовательский endpoint. expire_offers/complete_session —
  операции domain layer по конкретной session, без scheduler/worker.
- Время решения читается из PostgreSQL clock_timestamp() после базового EventSession lock.
  Joined_at задаётся этим временем; порядок joined_at, queue_seq. TTL задаётся
  OFFER_TTL_SECONDS (default 1200), deadline ограничен starts_at.
- Expired accept/decline возвращают committed Result с кодом OFFER_EXPIRED: REST превращает
  его в 409 после выхода из транзакции. Исключения DomainError откатывают операцию.
- CommandReceipt хранит action/hash(target)/resource. Replay возвращает текущий ресурс;
  accepted replay после cancellation не воскрешает booking. Для committed NO_CAPACITY
  используется Session resource: тот же command key сохраняет отказ; новая попытка требует новый key.
- REST authentication seam закрыт по умолчанию (401). Подлинный Actor должен поступать
  из будущего MAX adapter; обычный HTTP user_id не принимается за identity. Test overrides
  существуют только в pytest. Это не implementation MAX validation и не новый login protocol.
- Проверки M3 — последовательные PostgreSQL integration/HTTP tests с commit и повторным
  чтением persisted rows. Наличие FOR UPDATE не считается доказательством race safety.
  M4 должен проверить independent connections, barriers, stale state, key collisions,
  deadlock/serialization retry и неизвестный commit outcome. Эти проверки сейчас не выполнены.
- Check-in/выдача pass не реализованы. Cancel учитывает уже существующий CheckIn и отзывает
  уже существующий Pass по политике M0, не создавая эти ресурсы.

Противоречий, требующих изменения исходных state machines/schema, в M3 не обнаружено.

## 18. M4 — transaction/concurrency contract

### Технический review и исправления

M3 уже сериализовал все поддерживаемые writers одной session. Review не обнаружил
пути к overbooking через эти writers, но выявил два пробела:

1. Один `(actor_id, command_id)` одновременно в двух занятиях: оба видят отсутствие
   receipt; unique constraint откатывает проигравшую transaction, но M3 возвращал DB
   failure вместо `409 IDEMPOTENCY_CONFLICT`.
2. Предусмотренный M0 retry после deadlock/serialization abort отсутствовал.

Оба воспроизведены тестами **до исправления**. `participation/transactions.py` оборачивает
execute/expire_offers/complete_session целиком. Каждый retry начинается после выхода
из transaction context (rollback + session close), создаёт новый AsyncSession и повторяет
authorization, fresh reads и DB decision time. Новые UUID предыдущей попытки не переиспользуются;
их rows и audit/outbox откатились. Command ID остаётся прежним.

M4 не меняет state machines, schema, endpoints или capacity semantics. Уточнение к M0:
лимит обозначает 3 **попытки**, а 5 секунд — timeout каждого SQL statement, не всей команды.

### Формальная модель capacity

Для каждой session в committed состоянии: `K>0`, `C=#CONFIRMED`, `A=#ACTIVE`,
`F=K-C-A`, `0 <= C+A <= K`. Все ACTIVE, включая due до их нормализации, резервируют
место. SELECT COUNT и любые изменяющие эти множества операции идут под одним parent lock.

| Операция | Изменение C/A | Условие |
|---|---|---|
| Direct booking | C+1 | F>0 после FIFO allocation |
| Create offer | A+1 | F>0; следующая WAITING по joined_at,queue_seq |
| Accept | C+1, A−1 | ACTIVE owner; decision_time<deadline/starts_at; C<K; C+A<=K |
| Cancel booking | C−1, затем allocation | Только первый CONFIRMED→CANCELLED |
| Decline / expire / leave OFFERED | A−1, затем allocation | Только ACTIVE→terminal |
| Cancel session | C=0, A=0 | Очередь закрыта; allocation запрещён |
| Complete session | A=0, C сохранено | ends_at достигнут; очередь закрыта |

Accept конвертирует собственную резервацию, поэтому сумма C+A не растёт. Отсутствует
отдельная трактовка «непросроченных ACTIVE» в другом query. Expiration сначала меняет
статус, затем allocator использует освободившуюся capacity. OPEN/FULL — проекция этой суммы.
Два разных ACTIVE при K=1 — уже повреждённое начальное состояние: accept отказывает
INVARIANT_VIOLATION, не создаёт booking и не пытается скрытно исправить данные.

### Матрица mutations

Обозначения: **S** = EventSession FOR UPDATE; **M** = scoped active membership FOR SHARE.
**T** = одна transaction: domain + audit + outbox + receipt (для пользовательской команды).
Maintenance использует T без receipt. Все fresh reads после S; до S разрешены actor
existence и immutable session_id lookup. FK ownership/deletion и status CHECK действуют всегда.

| Mutation | Boundary / lock order | DB constraint backup | Idempotency | Проверенные race paths |
|---|---|---|---|---|
| book | T; S → reads → writes → receipt | uq_booking_confirmed, receipt unique | Тот же key/resource; другой key возвращает existing confirmed; NO_CAPACITY key сохраняет отказ | book/book, book/allocator, book/join |
| join | T; S → reads → writes → receipt | uq_waitlist_active, queue_seq unique | Existing active entry/booking; старый key не создаёт новую entry | join/join, join/book, FIFO |
| leave | T; S → entry/offer → allocation → receipt | waitlist/offer FK, unique entry-offer, receipt | Terminal target no-op; старый target не адресует новую entry | leave/accept, leave/cancel |
| cancel booking | T; S → booking/check-in/pass → allocation → receipt | booking CHECK, source_offer unique, receipt | CANCELLED no-op, нет повторного освобождения | cancel/cancel, cancel/accept, cancel/accepted replay |
| create offer | Внутри T; S уже удерживается → FIFO read → writes | UNIQUE(waitlist_entry_id), composite FK; outbox dedupe | Из WAITING лишь один переход; F повторно считается под S | два allocator, cancellation, book/allocator |
| accept | T; S → owner/offer/entry/capacity → writes → receipt | uq_booking_source_offer, uq_booking_confirmed, composite FK | ACCEPTED и receipt возвращают историческую booking с текущим status | accept/accept, wrong owner, expire, decline, leave, session cancel |
| decline | T; S → offer/entry → allocation → receipt | offer status CHECK/FK, receipt | DECLINED no-op; другие terminal — conflict | decline/accept |
| expire_offers | T без receipt; S → due offers → allocation | unique entry-offer, outbox dedupe | Уже terminal не меняется | expire/accept, allocator/allocator, late lock |
| cancel session | T; S → M → receipt read → children → receipt write | membership unique/FK, status CHECK, receipt | CANCELLED no-op | cancel-session/accept |
| complete_session | T без receipt; S → children | status CHECK, outbox dedupe | COMPLETED/CANCELLED no-op | abort retry; исходный M3 lifecycle regression |

Cross-table capacity, booking-vs-active-entry и сопряжённость статусов остаются service
invariants. Unique constraints — дополнительная защита от дублей, не замена S.
FIFO не использует SKIP LOCKED; joined_at назначается после S, tie-breaker queue_seq.
FIFO означает порядок серверной сериализации, не порядок кликов/сетевого прибытия.

### Deadlocks и isolation

READ COMMITTED сохранён: после ожидания S PostgreSQL возвращает актуальную версию
строки; дальнейшие SELECT видят завершённого предшественника. Это согласуется с
[официальной документацией PostgreSQL 17](https://www.postgresql.org/docs/17/transaction-iso.html#XACT-READ-COMMITTED).
Сериализация нужна внутри одной session; глобальный SERIALIZABLE здесь не требуется.

Поддерживаемая mutation захватывает только одну session и никогда не получает её
после дочернего lock. Две операции одной session не могут удерживать разные дочерние
locks одновременно. Разные session не изменяют общие domain rows; FK key-share на
пользователях совместимы, coordinator membership берётся FOR SHARE. Receipt collision
может ждать unique index победителя, но победитель не ожидает session проигравшего.
Поэтому в этих writers не образуется обратный цикл ожиданий. Порядок parent-first
обязателен и для будущих membership/admin/reset/check-in writers.

Гарантия не распространяется на произвольный внешний SQL, DDL, будущий writer с обратным
порядком. [PostgreSQL рекомендует согласованный порядок locks](https://www.postgresql.org/docs/17/explicit-locking.html#LOCKING-DEADLOCKS).
В тесте намеренно создан реальный двухстрочный deadlock с обратным порядком и получен
40P01; повтор завершил обе команды без дублирования effects. 40001 проверен PostgreSQL
RAISE fault injection: рабочая isolation остаётся READ COMMITTED.

Retry повторяет **всю** transaction, что соответствует
[PostgreSQL Failure Handling](https://www.postgresql.org/docs/17/mvcc-serialization-failure-handling.html).
23505 допускается исключительно для известной гонки receipt; код проверяет структурированные
sqlstate/constraint_name драйвера, не SQL text. 55P03, остальные integrity errors,
DBAPI connection failures и исчерпание 3 попыток идут в существующий safe HTTP 503 handler.
Исключения вне SQLAlchemy обрабатывает общий safe 500 handler; для произвольного
сетевого сбоя конкретный HTTP status не гарантируется, raw traceback не возвращается.
Validation/permission/domain conflict не повторяются. Нет network IO или jitter под lock.

### Unknown commit и границы proof

Receipt сохраняется в одной transaction с business effect. Если commit прошёл, а ответ
потерян, повтор того же key сначала читает receipt и возвращает current resource; если
commit не состоялся, команда выполняется впервые. Дополнительная защита accept — unique
source_offer и terminal ACCEPTED path даже с новым key. Старый accept не воскрешает отмену.
Тест потери ответа использует настоящий commit и контролируемое исключение после него;
физический разрыв TCP не имитируется. Ошибка 08006 отдельно проверяет отсутствие слепого retry.

Concurrency tests используют отдельные PG backend PID, Events/Barrier и наблюдателя
pg_blocking_pids: второй transaction действительно ждёт первого. Deadline проверен
при действительном ожидании за expires_at. Assertions читают persisted final state,
а также число bookings/offers/audit/outbox. Повреждённая начальная fixture отдельно
обозначена; обычные тесты проверяют все межстрочные invariants.

Полная карта воспроизведённых сценариев, команды и фактические результаты:
[M4_REPORT.md](../../M4_REPORT.md). Это свидетельства для текущих write paths на PostgreSQL 17.11,
не универсальное доказательство для произвольного SQL и не нагрузочный benchmark.

## 19. Реализация MAX adapter — M5

Повторная проверка официальных MAX API schemas выполнена 2026-09-16:
[источники, решения и инструкции](../../docs/M5_MAX_DECISIONS.md).
M5 не изменяет schema, capacity accounting, M4 write paths и их locking strategy.

```mermaid
sequenceDiagram
  participant MAX as MAX webhook
  participant API as FastAPI ingress
  participant DB as PostgreSQL
  participant Once as Manual one-shot adapter (M5)
  participant Domain as ParticipationService (M4)
  participant Client as BotTransport / MaxBotClient
  MAX->>API: Update + X-Max-Bot-Api-Secret
  API->>API: Secret, bounded JSON, minimal normalization
  API->>DB: INSERT inbox ON CONFLICT + commit
  API-->>MAX: HTTP 200
  Once->>DB: Read one PENDING inbox row
  Once->>Domain: Actor + action + target UUID + command UUID
  Domain->>DB: Transaction: session lock, domain, audit, outbox, receipt
  Domain-->>Once: Resource identity
  Once->>DB: Fresh owner-scoped read, release transaction
  Once->>Client: Current status / callback answer
  Client-->>Once: Success or safe error
  Once->>DB: DONE after success, PENDING on failure
```

**Направление зависимостей.** `BotHandler` зависит от `ParticipationGateway` и
`BotTransport` protocols. Database gateway делегирует mutations в существующий domain
service. HTTP client знает только MAX protocol и карточку; service не знает MAX.
`participation/views.py` строит read model без mutations. `presentation.py` содержит
русский текст, дату/время/площадку, кнопки и ограниченный список до10 занятий.

**Identity и security.** Только authenticated webhook задаёт MAX user ID из documented
actor field. Payload не содержит identity/role. MaxUser upsert не выдаёт organizer role.
Private-dialog MVP не обрабатывает группы/каналы/bot echo. Публичный domain REST не
получает новый auth bypass. Token/secret — SecretStr; фиксированный API host, TLS
verification, optional trusted CA extension, no redirects, no request/SQL/exception text logs.

**Read boundaries.** Reader получает одну EventSession FOR SHARE перед дочерними reads,
затем отпускает transaction до сети. Scope ownership проверяется заново. `/my` читает
занятия по одному, не удерживает несколько parent locks. Состояние — snapshot на момент
чтения, не гарантия неизменности до нажатия: каждое действие снова валидирует domain.
Текущий session status выбирает active participation; чтение конкретного исторического
resource сохраняет отмену/выход. Поэтому stale callback не возрождает старую запись,
а свежий «Статус» позволяет получить новую кнопку. Due ACTIVE по-прежнему резервирует
capacity; UI не предлагает принять истёкшее предложение, новый join проходит через service.

**Idempotency.** Canonical full-update SHA256 дедуплицирует одинаковую доставку inbox;
callback_id не является business key. В каждой кнопке неизменный command UUID, который
попадает в M4 CommandReceipt. Новая карточка генерирует новые keys; повтор старой кнопки
читает текущий status исходного resource. Успешный domain commit при ошибке MAX не
откатывается; ручной retry не создаёт второй booking. Автоматического повтора POST нет.

**M5/M6 transaction distinction.** У M4 service собственная transaction. В M5 минимальный
one-shot adapter отмечает inbox DONE после domain commit и ответа отдельной transaction.
Окно crash допускает повтор ответа, но receipt сохраняет business effect. Требование
раздела о webhook/inbox атомарного domain+inbox completion требует согласования unit of work в M6; M5
не объявляет его уже выполненным и не переписывает M4 service ради thin integration.
Outbox facts по-прежнему создаются внутри domain transaction. Одноразовая отправка
проверяет актуальность offer; устаревший факт →SUPPRESSED, успешный MAX response →SENT,
API failure →PENDING с безопасным error code. Lease/claim/fencing/backoff/recovery не реализованы.

**Lifecycle hints.** bot_started / callback / message обновляют REACHABLE, bot_stopped —
UNREACHABLE, не отменяя participation. Это last-observed delivery hint, не упорядоченный
source timeline: MAX порядок не гарантирует. Hint никогда не является основанием
SUPPRESSED. Иначе задержанный stop после нового start теряет действующее предложение.
Только stale domain fact подавляется до отправки; live API errors остаются доступны для retry.

**Пределы.** `process-inbox`/`deliver-notification` — ручные команды на одну запись,
один caller, без scheduler. Webhook сам ничего не обрабатывает/не отправляет после ACK.
Ответ и outbox notification могут повторить один status; unknown send outcome допускает
дубликат сообщения. Exactly-once delivery и multiworker rate limiting не заявляются.
Mini-app/pass link отсутствует до соответствующего milestone. Token отсутствует:
REAL MAX SMOKE TEST NOT RUN; публичный webhook/TLS/клиенты MAX не проверены живым тестом.

## 20. Durable worker — M6

Этот раздел заменяет временные M5 ограничения separate inbox DONE / manual-only delivery.
[Полный протокол, настройки и recovery](../../docs/M6_WORKER.md), [proofs](../../M6_REPORT.md).

```mermaid
flowchart LR
  API["Webhook: durable inbox + ACK"] --> I[(WebhookInbox)]
  I --> C["Short claim: SKIP LOCKED / token / lease"]
  C --> U["UoW: existing domain + receipts + domain/reply outbox + fenced DONE"]
  U --> O[(NotificationOutbox)]
  O --> D["Claim / read current state / release DB transaction"]
  D --> G["Shared PostgreSQL rate gate"]
  G --> MAX["MAX HTTP request, outside transaction"]
  MAX --> F["Fenced finish: SENT / PENDING+delay / FAILED"]
  E["Independent expiration loop"] --> S["Existing session lock + expire + FIFO allocation"]
  S --> O
```

**Storage.** Migration0003 добавляет outbox.payload JSONB object для bot reply и
max_delivery_budget singleton для общей admission gate; 15 application tables.
Business model/partial uniqueness/capacity semantics не изменены. Существующие
DeliveryMixin attempts/next_attempt_at/lease_until/claim_token используются по назначению.

**UoW.** ParticipationService.execute остаётся самостоятельной transaction+retry API.
Его прежнее тело вынесено в execute_in(tx) для worker-owned transaction без копирования
правил. InboxProcessor: unlocked inbox token read → actor resolution → domain session lock →
domain command/receipt/events → reply outbox → conditional inbox DONE → commit.
DomainError внутри savepoint не сохраняет частичные изменения. Известный transaction abort
повторяет весь outer UoW по M4 policy. Потерянный lease на final fence откатывает всё.
Сеть отсутствует в этой transaction; send failures не откатывают уже завершённое участие.

**Claims.** Одна due PENDING или expired PROCESSING row через FOR UPDATE SKIP LOCKED;
короткий commit до business/network. Attempts увеличивается при claim, UUID token меняется,
lease берётся от DB clock. Finish принимает только status PROCESSING + matching token +
неистёкший lease. Старый sender может физически дослать HTTP, но не изменить completion
нового владельца. Исчерпанный item становится FAILED и считается progress bounded batch.

**Lock order.** Claim transaction не ждёт domain parent. Inbox UoW не держит inbox row lock
при ожидании EventSession; final inbox UPDATE идёт после domain. Domain session locks,
coordinator authorization и READ COMMITTED остаются M4. Outbox delivery читает resource
через existing reader, завершает transaction, затем ждёт rate gate/сеть. Rate gate имеет
собственную короткую transaction и не удерживается при HTTP.

**Retry.** Default8 attempts, exponential equal jitter1–2s сначала, cap300s. Timeouts,
connection failures,429/5xx retryable; прочие4xx permanent, HTTP200 success=false не SENT.
Отдельный fallback недоступного callback answer в DM сохраняется из M5. Нет автоматического
повтора HTTP внутри MaxBotClient. Documented Retry-After guarantee не обнаружена, header
не используется. No exactly-once: unknown send outcome допускает duplicate message, budget
может закончиться FAILED. Business receipt и payload button keys устойчивы к replay.

**Concurrency / fairness.** Несколько instances имеют независимые AsyncSessions и claims;
общая singleton admission gate<=1 request/0.55s для одного бота/DB. Разрешения выдаются по DB
clock, но scheduler/network могут менять фактический момент отправки, поэтому429 обрабатывается.
Batch20/tick1s; inbox, delivery, expiration — отдельные loops. Expiration вращает bounded
cursor по session IDs, использует существующий expire_offers, не реализует allocator повторно.
Проверены worker/worker claims, stale token, expiration/accept с настоящим lock wait,
параллельные дубликаты inbox commands и kill/restart отдельного OS process.

**Boundaries.** Только запрошенные M6 worker/retry/offer expiration; дополнительные reminders
и completion scheduler из раннего M0 checklist отложены. M7 не начат. API процесс сам worker
не запускает. Поддерживаемые CLI используют fencing; старый OneShotAdapter — legacy M5 test
harness, запрещён для рабочей очереди. Операционное наблюдение — safe logs и DB queue metadata,
без нового dashboard. Live MAX smoke по-прежнему NOT RUN: token отсутствует.

## M7 — authenticated MAX mini-app (2026-09-16)

React/TypeScript/Vite at `/miniapp/`; FastAPI serves built `frontend/dist` if present.
Same-origin `/api/me/*`, no external login/CORS wildcard. Native bot launch button and
registered HTTPS URL are the entrypoint: [source matrix](../../docs/M7_MAX_INTEGRATION.md).
Three compact screens: own bookings/history, detail, pass status shell. Session data is
embedded in detail; no catalog. Participation management stays in bot/domain services.

**Identity:** raw `window.WebApp.initData` in X-Max-Init-Data header, memory only.
Backend verifies each request; HMAC key = HMAC-SHA256(WebAppData, bot token), then HMAC
of sorted LF-joined decoded key=value pairs excluding hash. Values decoded once; plus
is literal. Reject duplicates, malformed encoding, invalid integer user.id, >16KiB,
canonical line separators, stale>3600s/future>30s. Constant-time compare. MAX recommends
one hour; 30s future tolerance is project policy. Signed data is replayable during its
validity window; existing command idempotency still applies. Never log auth headers.
Resolve signed user.id to MaxUser without granting membership or bot reachability.
initDataUnsafe, platform, query user_id and start_param never confer authority.

**Reads:** owner-filtered SQL; absent/foreign UUID both404. Pagination20, stable date/id
ordering. Pass status uses one SQL snapshot; no token/short code/QR returned. Cancellation
overrides expiry; ended/COMPLETED session is EXPIRED. Existing pass/check-in rows supply
status only. No schema migrations or domain mutation changes.

**DEV isolation:** APP_ENV defaults production. Explicit development + DEV_AUTH_ENABLED,
loopback bind/DB, _dev/_test name, no URL query overrides, no live bot token, fixed server
DEV_MAX_USER_ID, secret>=32 chars. Railway environment rejects DEV. Request peer and Host
loopback; forwarded headers rejected; Origin absent or local Vite5173. Frontend form only
Vite dev mode + VITE_DEV_AUTH=1; any build with flag1 fails. Secret entered manually, memory
only, no VITE secret. Orange DEV banner. Production with accidental DEV flag fails startup.
Dedicated local DB credentials remain an operator responsibility.

**UX/security:** platform allowlist ios/android/desktop/web is presentation metadata.
No native storage/scanner or undocumented ready/expand. Reopen on expired auth; safe errors,
15s network deadline, abort old navigation reads, no cache. Semantic controls, reduced
motion, mobile-first360px and desktop1280px layout verified in local Edge fixtures.
Real MAX mobile/web smoke NOT RUN. This is not evidence of live provider embedding.

M0 refinement authorized by M7: compact App.tsx screens rather than a large component tree;
pass status shell only. M8 issuance/check-in and production deployment remain deferred.

## M8 — pass issuance and admission (2026-09-16)

**Issuance:** new direct booking and accepted offer create Pass in the same business
transaction. `secrets.token_hex(16)` gives a random128-bit opaque token (32 lowercase hex);
10 independent CSPRNG Crockford Base32 characters give a50-bit short code. Neither contains
identity/session/booking data. QR is the raw token, not a URL. Existing UNIQUE constraints
cover booking/token/code. On token/code collision a savepoint retries at most3 times;
exhaustion rolls back booking/outbox/audit. No schema change; Alembic head0003_worker.

**Legacy data refinement:** M0 proposed a test-only bulk backfill. Instead an authenticated
owner can POST their specific missing pass under the same session lock. Only current,
confirmed bookings qualify. Repeats return the existing identity; revoked/used passes are
never rotated or revived. GET remains read-only. This supports earlier M7 bookings without
an administrative bulk write or an exception to ownership checks.

**Lifecycle:** VALID requires CONFIRMED booking, OPEN/FULL session, DB decision time<ends_at,
not revoked and no CheckIn. Admission before starts_at is allowed since publication, as
specified in M0. Owner cancellation revokes; session cancellation revokes all passes.
Owner cancellation after check-in is refused. Coordinator session cancellation preserves
CheckIn as history. USED takes display precedence; booking/session cancellation is also
shown. Invalid/used owner responses contain no token/code. Check-in never frees capacity.

```mermaid
stateDiagram-v2
  [*] --> VALID: confirmed booking + pass in one transaction
  VALID --> REVOKED: booking/session cancellation
  VALID --> CLOSED: ends_at or terminal session
  VALID --> USED: authorized atomic CheckIn + audit
  USED --> USED: duplicate / later session cancellation, preserve history
```

**Transactions and locks:** shared `participation/locking.py` preserves M4 lock behavior.
Check-in: EventSession FOR UPDATE → active membership FOR SHARE → credential/booking →
existing CheckIn → refresh DB clock → validity → INSERT CheckIn + audit → commit.
READ COMMITTED; known-abort retry policy retained, no Redis/distributed locks/SERIALIZABLE.
Token and short code identify the same immutable pass; UNIQUE(pass_id) is the final DB backup.
Repeat returns200 with identical check-in id/time even after session cancellation, but only
with current organization permission and the correct session. Foreign tenant credential is
neutral404; same-org wrong session409. No network in transaction.

**Presentation:** owner QR is generated locally with qrcode1.5.4, four-module quiet zone,
black/white SVG. No credential goes to an external QR service. Pass includes DEMO when
applicable, event/time/timezone/venue, confirmed state, instructions and grouped short code.
15s/focus refresh removes stale display; the server always decides admission. Coordinator
page is limited to one explicit session (or signed c_<uuidhex> route hint), not an M9 catalog.
MAX Bridge openCodeReader(false) is documented; feature detect, safe error,15s timeout,
manual abandonment with a generation fence, explicit confirmation before check-in.
Manual code entry works without Bridge scanner/camera. Real native MAX scanner NOT RUN.

**Security/operational boundary:** auth remains M7 signed initData. Credentials only in
owner no-store responses and check-in POST body; never URL/access logs/coordinator replies.
In-process actor limiter30 attempts/60s, bounded10000 actors, matches M0 single-API policy.
It is not a distributed rate limit; shared enforcement is needed before API scale-out.
A forwarded QR is a bearer admission credential; physical identity verification is outside MVP.

Proofs: M8_REPORT.md, including actual PostgreSQL lock waits, cancellation in both orders,
expiry during session/membership waits, membership revocation, collision exhaustion and audit
rollback. Local production-bundle→real API→PostgreSQL smoke passed using synthetic signed
MAX data. It does not establish native MAX embedding/camera compatibility. M9 not started.

## M9 — coordinator workflow (2026-09-16)

M9 now adds organization-scoped session management inside the existing authenticated MAX
mini-app. No separate web login or global administrator. OrganizerMembership(active=true,
role=COORDINATOR,user_id,organization_id) is checked by backend on every operation, including
replays; client organization/role flags cannot grant access. The selector lists only active
memberships. Role grant/revoke is a trusted local operator CLI, never a public API.
Organization and venue provisioning remain operational prerequisites, not new product UI.

Create → DRAFT → explicit publish → OPEN; existing cancellation closes bookings/offers/queue,
revokes passes and records existing audit/outbox atomically. Minimal create fields: immutable
UUID, venue, title, future aware start/end, positive capacity, instructions, queue enabled.
Organization derives from the authorized path; venue tenant is checked and composite FK backed.
Demo attributes inherit Organization. The body forbids organization/status/demo/identity fields.

### Transactions and idempotency

| Mutation | Transaction / locking / retry |
|---|---|
| Create draft | membership FOR SHARE → venue validation → INSERT ON CONFLICT(session PK) DO NOTHING → audit; commit together. No existing-session update. Identical immutable payload returns current state200, first201, changed payload409. |
| Publish | EventSession FOR UPDATE → membership FOR SHARE → fresh DB clock → future DRAFT→OPEN + audit. OPEN/FULL repeat is no-op; terminal sessions cannot be revived. |
| Cancel | Existing M3/M4 ParticipationService; session→membership locking, command receipt, dependent states/outbox/audit. Explicit confirmation in UI, stable Idempotency-Key for retries. |
| Admission | Existing M8 CheckInService, same session→membership order, unique pass check-in. |
| Membership grant/revoke | Insert MaxUser if absent (DO NOTHING, no unique-key UPDATE), select identity, atomic membership upsert/update and audit. No EventSession lock and no reverse user-row lock. |

READ COMMITTED remains. The create exception to existing-session locking is safe because it
only inserts a previously absent UUID and never changes an existing session. PK serializes
concurrent creates. No capacity edits, venue moves or new booking mutation are exposed.
In-flight authorized mutations may finish before a concurrent membership revocation commits;
once revoked, subsequent reads/mutations/replays are denied. A real test observes PostgreSQL
blocking and audit FK insertion during revoke, preventing the lock inversion found in review.

### Counts and privacy

One SQL statement per summary reads correlated counts from the same MVCC snapshot:
confirmed=CONFIRMED Booking; waitlisted=WAITING+OFFERED; active_offers=all ACTIVE reservations
(including overdue until M6 processes them); accepted/expired=terminal Offer states;
checked_in=CheckIn joined through Pass/Booking, including historical admissions after cancel.
Capacity accounting is unchanged. List/detail pagination is20 with deterministic tie-breaker.
Participant overview contains booking history plus active queue entries, not unique persons;
only record ID/kind/status/check-in time. It omits names, MAX IDs, internal user IDs, QR/code.
No claimed pilot estimates. DEMO remains visible for demo sessions.

### UI and approved-plan refinements

App → CoordinatorApp list/create/detail → existing CheckInPage. Signed c_ routing remains a
direct check-in shortcut. Manual fallback is always present; M8 Bridge scanner is reused.
Create retries retain UUID/payload while the result is unknown and lock in-app navigation;
full browser closure/reload is outside that in-memory retry guarantee. After reopening,
inspect the list before creating again. Cancellation names the session and states irreversible
consequences, with a distinct «Оставить занятие» action. Server responses determine results.

M0 plan mentioned publication as already in M3, but no publish implementation existed; M9
adds this small guarded transition as required by its draft/publish workflow. No domain model
or schema changed (head0003_worker). Compact coordinator.py/Coordinator.tsx replace proposed
placeholder file names. Statistics use authoritative rows rather than reconstructing current
state from audit; audit remains the mutation trail. No M10 seed/reset/test-hardening scope added.

## M10 — test and error-path hardening (2026-09-16)

No new product features or domain rules. Existing I01–I17, READ COMMITTED/session locks,
capacity accounting, idempotency receipts and outbox at-least-once semantics remain intact.
Gap analysis and the evidence map are in docs/M10_TEST_GAP_ANALYSIS.md.

Corrections proven by failing tests before fixes:

- InboxGateway.session now stores refresh.type=ResourceType.SESSION.value (`SESSION`).
  Previously it stored `session`, so the delivery worker rejected start/deeplink/status
  replies as INVALID_NOTIFICATION before any MAX HTTP request. Worker also reads that exact
  legacy spelling for existing pending rows. It does not broadly accept unknown resource types.
  Existing FAILED records are not silently requeued; they need explicit operator review.
- Raw asyncpg connection/refusal or deadline failures may be OSError/TimeoutError, outside
  SQLAlchemyError. HTTP now returns sanitized503 BACKEND_UNAVAILABLE with request correlation;
  unrelated application exceptions remain500. An error response is not evidence that a
  mutation failed to commit: callers must retain their idempotency key on retries.
- Owner pass issuance tracks its request and aborts/ignores completion after route/auth changes.
  A late failure cannot replace the newly opened page. Abort cannot undo a committed pass;
  server-side issuance remains idempotent and the next read shows persisted state.
- Coordinator venue data is cleared before a scoped reload; creation requires a successful
  current-scope response. A failed org-B load cannot reuse org-A venue options.

Integrated automated test: real webhook ingress → PostgreSQL inbox → worker/domain →
PostgreSQL outbox → actual MaxBotClient with HTTP-only stub → signed owner mini-app APIs →
authorized coordinator check-in. No get_actor override. Both /messages and /answers exercised.
MAX timeout/503/429/400 failures verify retained booking state and persisted retry/permanent
failure. This is not real MAX E2E, provider/camera availability or production network evidence.

Scope correction: original M10 plan proposed a new demo reset CLI; no such CLI exists.
Current explicit user instruction prohibits new product features, so it is not introduced.
Tests use guarded disposable *_test fixtures. Production demo reset/isolation remains an
unimplemented operational item needing future explicit authorization; no M11 work started.
## M11 local runtime clarification

Добавлен `compose.yaml`: один multi-stage image содержит backend и собранную mini-app;
worker использует тот же image. PostgreSQL healthcheck → one-shot migrations →
idempotent demo seed → API/worker исключают старт на ещё не созданной schema.
Обновление выполняется через остановку текущих runtime и новый `up --build`, без rolling deploy.

Default Compose — строго offline DEMO. `DEMO_MODE` разрешён только development +
локальная `_demo`/`_test` PostgreSQL, запрещён с MAX token/webhook secret и Railway markers.
DEV auth guard M7 не ослаблен. Offline worker запускается `--expiration-only`;
notification delivery не симулируется. CLI scenario вызывает те же domain services.

Seed/reset сериализуются отдельным PostgreSQL advisory transaction lock (772718,11),
после него EventSession locks берутся по UUID, затем существующие domain locks.
Сетевых вызовов в transaction нет. Seed не сбрасывает прогресс; reset требует
explicit demo organization UUID, проверяет все связанные sessions как demo, отменяет
старые активные сеансы, отзывает все старые passes, подавляет unsent domain outbox.
COMPLETED/CheckIn/audit сохраняются; real organizations/global users не изменяются.
Новый run UUID создаёт новые ресурсы. Повтор run UUID не создаёт повторный эффект.
Эта операция рассчитана на offline worker, не на параллельную реальную MAX-доставку.
См. [reproduction](../../docs/M11_REPRODUCTION.md), [фактическая проверка](../../M11_REPORT.md).
