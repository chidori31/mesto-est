# M2 domain/data model + M6 delivery storage

Текущий head `0003_worker`, local/CI PostgreSQL17.9. Domain migration `0001_baseline → 0002_domain`; Python модели в
`backend/src/mesto_est`; реестр `models.py` импортирует 15 таблиц в общую metadata.
Миграция содержит замороженный DDL и не импортирует текущие модели.

## Изменение M6

Migration `0003_worker` добавляет к 14 таблицам M2 одну техническую таблицу и одно поле:

- `notification_outbox.payload JSONB NOT NULL DEFAULT '{}'`, CHECK object. Для bot replies:
  safe Card, callback ID и owner-scoped refresh reference; без токена или исходного профиля.
  Старые domain events сохраняют `{}`. Kind `bot_reply`, dedupe `bot_reply:<inbox UUID>`.
- `max_delivery_budget`: singleton PK `id INTEGER CHECK(id=1)`, без autoincrement;
  `next_send_at TIMESTAMPTZ NOT NULL`. Общая admission gate для одного бота/DB, не domain entity.
  Нет FK, дополнительных индексов или фоновой sequence; row создаётся через upsert.

Итого15 application tables, существующие FK/partial indexes/domain state constraints не менялись.
Lease/claim/attempts/next_attempt_at и status constraints M2 используются без изменения.
Downgrade0003 удаляет reply payload/rate gate и допустим только на disposable test DB;
на живой очереди сначала остановить workers и разработать отдельный план отката.

## Общие правила

14 domain/delivery таблиц M2: UUID `id` PK, `created_at timestamptz NOT NULL DEFAULT now()`.
Исключение — MaxDeliveryBudget M6: singleton integer id=1 и next_send_at, без created_at.
UUID генерируется ORM через uuid4 или PostgreSQL `gen_random_uuid()` при raw INSERT.
Mutable records имеют `updated_at` с server default и ORM onupdate; raw SQL writer
должен обновлять поле сам. AuditLog/CheckIn/CommandReceipt — факты без updated_at;
у Pass есть единственный mutable lifecycle marker revoked_at.

Все указанные FK имеют **ON DELETE RESTRICT**, ON UPDATE NO ACTION. Нет каскадов
и циклических FK. Для raw SQL, ORM и миграций действуют одинаковые DB constraints.
Relations представлены FK-колонками; не добавлены ORM lazy relationships, вызывающие
неявный IO в AsyncSession. Сервисы используют явные запросы.

Статусы — `StrEnum` в Python и `VARCHAR + named CHECK` в PostgreSQL. NULL запрещён.
Случайных состояний БД не принимает; разрешённые переходы между двумя версиями строки
проверяются отдельно. `transition()` возвращает target либо бросает InvalidTransition;
не меняет ORM, не проверяет время/права/capacity и не делает commit. Self-edge запрещён:
идемпотентный повтор команды — no-op/current state на уровне service.

## Каталог моделей

`C` = created_at; `U` = updated_at. Обязательные поля ниже не nullable, если не сказано иначе.

| Модель | Поля и relations сверх UUID PK | Состояние / время |
|---|---|---|
| Organization | name varchar(200), is_demo boolean, demo_run_id UUID nullable | C/U; отдельного status нет |
| MaxUser | max_user_id bigint UNIQUE, bot_started_at nullable | delivery_state UNKNOWN/REACHABLE/UNREACHABLE; C/U; эти значения внутренние, не MAX API enum |
| OrganizerMembership | organization_id → Organization, user_id → MaxUser; UNIQUE(org,user) | role=COORDINATOR CHECK, active boolean; C/U |
| Venue | organization_id → Organization, name, address text, timezone varchar(64) | C/U; нет отдельного lifecycle |
| EventSession | organization_id → Organization; (venue_id,organization_id) → Venue; title, description, instructions, capacity, waitlist_enabled, is_demo, demo_run_id nullable | DRAFT/OPEN/FULL/CANCELLED/COMPLETED; starts_at, ends_at, C/U |
| Booking | session_id → EventSession, user_id → MaxUser; (source_offer_id,session_id,user_id) → Offer; source_offer_id nullable; cancellation_reason nullable | CONFIRMED/CANCELLED; cancelled_at nullable, C/U |
| WaitlistEntry | session_id → EventSession, user_id → MaxUser; queue_seq bigint GENERATED ALWAYS AS IDENTITY UNIQUE; left_reason nullable | WAITING/OFFERED/FULFILLED/LEFT; joined_at, C/U |
| Offer | (waitlist_entry_id,session_id,user_id) → WaitlistEntry; UNIQUE(waitlist_entry_id) | ACTIVE/ACCEPTED/DECLINED/EXPIRED/CANCELLED; expires_at, accepted_at nullable, C/U |
| Pass | booking_id → Booking UNIQUE; token varchar(32) UNIQUE, short_code varchar(10) UNIQUE | revoked_at nullable, C; нет status column; PassState VALID/USED/REVOKED/CLOSED — представление для M8 |
| CheckIn | pass_id → Pass UNIQUE; checked_by → MaxUser | checked_at, C; факт, не state machine |
| NotificationOutbox | kind varchar(64), aggregate_id UUID, recipient_user_id → MaxUser, dedupe_key varchar(200) UNIQUE; external_message_id/last_error_code nullable | PENDING/PROCESSING/SENT/FAILED/SUPPRESSED; attempts, next_attempt_at, lease_until/claim_token nullable; C/U |
| WebhookInbox | delivery_hash varchar(64) UNIQUE; normalized_event JSONB object (минимальный нормализованный payload); last_error_code nullable | PENDING/PROCESSING/DONE/FAILED; attempts, next_attempt_at, lease_until/claim_token nullable; C/U |
| AuditLog | event_type, aggregate_id UUID, actor_id → MaxUser nullable (system), correlation_id UUID, metadata JSONB object (ORM attribute details) | occurred_at, C; append-only application policy |
| CommandReceipt | actor_id → MaxUser, command_id UUID, action, request_hash varchar(64), resource_type, resource_id UUID; UNIQUE(actor_id,command_id) | C; resource_type SESSION/BOOKING/WAITLIST_ENTRY/OFFER/PASS, без отдельного status |

Audit/Outbox kinds/actions — ограниченные по длине строки: taxonomy событий определяется
use cases M3/M5. Не вводится заранее неверный закрытый набор событий. Метаданные не должны
содержать PII/tokens/raw webhook; JSONB type check не заменяет sanitization в M3/M5.
Venue.timezone — IANA identifier по договорённости. Текущий coordinator API выбирает
существующую venue и не принимает произвольную timezone или несуществующий venue-create endpoint.

## Физические гарантии и NULL

| Invariant | PostgreSQL механизм |
|---|---|
| I02: одна CONFIRMED booking на user/session | `uq_booking_confirmed(session_id,user_id) WHERE status='CONFIRMED'` |
| I03: одна WAITING/OFFERED entry | `uq_waitlist_active(session_id,user_id) WHERE status IN ('WAITING','OFFERED')` |
| История cancellation/LEFT не блокирует новую запись | Исторические строки исключены из partial indexes |
| Offer соответствует entry, session и user | `fk_offer_entry_owner(waitlist_entry_id,session_id,user_id)`; все поля NOT NULL |
| Booking от Offer соответствует его session/user | `fk_booking_offer_owner(source_offer_id,session_id,user_id)` |
| Один offer создаёт максимум одну историческую booking | UNIQUE partial source_offer_id IS NOT NULL, независимо от booking status |
| Одна попытка offer на entry | UNIQUE waitlist_entry_id независимо от offer status |
| Venue того же tenant, что session | Composite FK `(venue_id,organization_id)` |
| I10/I14: один check-in на pass и booking | UNIQUE Pass.booking_id + UNIQUE CheckIn.pass_id; booking_id в CheckIn не дублируется |
| K>0, корректный интервал | CHECK capacity>0, ends_at>starts_at |
| Согласованные локальные поля | CANCELLED iff cancelled_at NOT NULL; ACCEPTED iff accepted_at NOT NULL; expires_at>created_at |
| Delivery record | attempts>=0; PROCESSING iff оба lease_until/claim_token заполнены; в остальных состояниях оба NULL |
| Форматы | 64 lowercase hex SHA-256 hash; 32 lowercase hex pass token; 10 Crockford Base32 code; JSONB object |

Booking.source_offer_id nullable — прямая запись. Composite FK использует MATCH SIMPLE:
при NULL source_offer_id он не проверяется; отдельные session_id/user_id FK остаются
обязательными. При NOT NULL все три поля обязательны и проверяются одним FK.
UNIQUE `(id, session_id, user_id)` у entry/offer и `(id,organization_id)` у venue
нужны как targets для составных FK; они не заменяют PK.

## Индексы: назначение каждого

- PK indexes всех таблиц — идентификация и FK lookup.
- UNIQUE max_user_id, membership(org,user), outbox dedupe, inbox delivery_hash,
  receipt(actor,command), pass booking/token/code, check_in pass, offer entry —
  целостность, identity/dedupe/lookup.
- UNIQUE составные owner/tenant targets — обеспечение composite FK (см. выше).
- UNIQUE queue_seq — стабильный уникальный tie-breaker; пропуски sequence допустимы,
  rollback не откатывает sequence, бизнес-порядок задаёт `(joined_at,queue_seq)` под M3 lock.
- Partial UNIQUE booking_confirmed, booking_source_offer, waitlist_active — критические invariants.
- `ix_waitlist_fifo(session_id,joined_at,queue_seq) WHERE WAITING` — выбор кандидатов M3.
- `ix_offer_due(expires_at,session_id) WHERE ACTIVE` — deadlines worker M6;
  `ix_offer_session_active(session_id) WHERE ACTIVE` — подсчёт A/нормализация внутри session.
- `ix_outbox_due`/`ix_inbox_due(next_attempt_at,id) WHERE PENDING` — due jobs;
  `ix_outbox_lease`/`ix_inbox_lease(lease_until,id) WHERE PROCESSING` — lease recovery.
- `ix_session_org_starts(organization_id,starts_at,id)` — coordinator session list.
- `ix_booking_user_created(user_id,created_at,id)` — «Мои записи».
- `ix_audit_aggregate_time(aggregate_id,occurred_at,id)` — история объекта.

Нет автоматического индекса на каждый FK, JSONB GIN или индексов «на будущее» без
указанного запроса. Индексы для нагрузочного плана корректируются по измерениям позднее.

## Чего schema намеренно не обещает

- C+A≤capacity и OPEN/FULL projection; отсутствие booking и active entry одновременно.
- ACTIVE offer ↔ OFFERED entry; ACCEPTED ↔ FULFILLED + существование ровно одной booking.
  DB гарантирует **не более одной** booking от offer, не обязательное создание.
- FIFO, истечение срока относительно DB decision time, owner/tenant authorization,
  допустимость check-in, membership на момент операции, immutable identity relations.
- Атомарность domain effect + audit + outbox + receipt обеспечивается реализованной transaction layer.
- Проверка полиморфных aggregate_id/resource_id: обычный FK не может указывать на разные
  таблицы. Их разрешение/tenant validation в M3; FK к случайной таблице не подставляется.
- Запрет UPDATE/DELETE AuditLog владельцу БД; append-only в сервисах, роли позднее.
- Криптографическая случайность token/code: format/unique не доказывают CSPRNG.

Нет triggers с межстрочным CHECK или time-dependent partial indexes. Service methods,
locks, allocator/accept и transport integration реализованы поверх схемы и описаны в ARCHITECTURE.md.
Политика graph transitions не DB trigger и не защищает от произвольного привилегированного SQL.

## Миграции и удаление

Downgrade поддержан **для одноразовой test DB** по M0: удаляет M2 таблицы в обратном
порядке FK и owned sequence, оставляя baseline. Это уничтожение domain data, не способ
отката работающей системы с данными. Upgrade после downgrade заново создаёт schema.
M1 revision не изменена. API startup не выполняет миграции; expected_heads = 0003_worker.
Compose запускает отдельный migrate до backend/worker.

Реализованный M11 demo reset НЕ удаляет rows: scoped demo sessions блокируются, активные
состояния закрываются, passes отзываются, старые pending notifications подавляются,
создаётся новый run. История/CheckIn сохраняются. MaxUser глобален и не удаляется.
TRUNCATE fixtures допустимы только в отдельной disposable `_test` DB.

## Основания решений

- PostgreSQL [constraints](https://www.postgresql.org/docs/17/ddl-constraints.html):
  UNIQUE/FK и row-local CHECK; межстрочный CHECK не обеспечивает требуемой целостности.
- PostgreSQL [partial indexes](https://www.postgresql.org/docs/17/indexes-partial.html):
  уникальность только активного подмножества.
- SQLAlchemy [constraints](https://docs.sqlalchemy.org/en/20/core/constraints.html):
  composite FK и именование metadata constraints.

Фактические результаты и команды: [M2_REPORT.md](M2_REPORT.md).
