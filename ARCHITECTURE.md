# Архитектура реализованного MVP

Сверено с кодом 2026-09-16 (M14). Исторический design сохранён в [архиве M0–M12](docs/history/ARCHITECTURE_M0-M12.md); это не текущий контракт. M14 добавляет безопасную observability и строгие worker race proofs без изменения business transitions/schema.

## System context / components / responsibilities

Участник использует MAX-бот и связанную mini-app; координатор управляет занятиями своей организации. PostgreSQL — источник истины для квоты, состояний, ролей и очередей доставки. Внешняя интеграция — MAX; Timepad/Добро.рф/payment/Пушкинская карта отсутствуют. Только собственная/выделенная квота.

```mermaid
flowchart TB
  U[User A / B] --> B[MAX bot]
  U --> UI[MAX mini-app]
  C[Coordinator] --> UI
  B --> WH[Webhook: secret + durable inbox]
  UI --> API[REST: verified initData]
  API --> S[Domain / coordinator services]
  WH --> DB[(PostgreSQL)]
  S --> DB
  W[Worker] --> DB
  W --> S
  W --> MC[MaxBotClient]
  MC --> B
```

Modular monolith, отдельный worker из того же image, PostgreSQL; без Redis/Celery. FastAPI отдаёт static frontend, Node только build-time.

```text
backend/src/mesto_est/
  main.py api.py settings.py errors.py logging.py openapi.py
  db.py migrations.py models.py audit.py
  organizations/     model + membership bootstrap
  participation/     states, commands, service, allocation, locking, routes
  checkin/           issuance, admission service, routes
  auth/              Actor, signed MAX initData, coordinator permissions
  integrations/max/  HTTP client, webhook, bot, gateway, callbacks, presentation
  messaging/         inbox/outbox, lease claims, retry, rate limiter, processing
  worker.py demo.py  separate worker / isolated offline demo CLI
backend/migrations/ backend/tests/
frontend/src/        bookings/pass, coordinator workflow, Bridge adapter
scripts/             verification and contract export
compose.yaml         postgres -> migrate -> demo -> backend + worker
```

REST/webhook проверяют transport/auth и делегируют; ParticipationService владеет queue/booking/offer; CheckInService — admission/pass repair; coordinator routes — scoped create/publish/read; Database — session/UoW; MaxBotClient — HTTP/TLS, не booking rules.

**Bot / mini-app split:** bot start `s_<uuidhex>`, status/book/join/leave/cancel/accept/decline. Mini-app: bookings/detail/pass; coordinator sessions/create/publish/cancel/participants/stats/check-in. `b_<uuidhex>` открывает booking, `c_<uuidhex>` check-in с backend permission. Нет каталога или внешнего password login. MAX-specific sources: [MAX_CURRENT.md](docs/submission/MAX_CURRENT.md).

## Domain model

```mermaid
erDiagram
  Organization ||--o{ OrganizerMembership : grants
  MaxUser ||--o{ OrganizerMembership : holds
  Organization ||--o{ Venue : owns
  Organization ||--o{ EventSession : owns
  Venue ||--o{ EventSession : hosts
  MaxUser ||--o{ Booking : owns
  EventSession ||--o{ Booking : contains
  EventSession ||--o{ WaitlistEntry : queues
  MaxUser ||--o{ WaitlistEntry : owns
  WaitlistEntry ||--o{ Offer : receives
  Offer o|--o| Booking : converts
  Booking ||--o| Pass : issues
  Pass ||--o| CheckIn : records
  MaxUser ||--o{ NotificationOutbox : receives
```

Технические таблицы: CommandReceipt (actor+command, immutable action/hash, resource), WebhookInbox (dedupe, normalized event, lease), MaxDeliveryBudget, AuditLog. Основные PK — UUID; MaxDeliveryBudget использует singleton integer id=1. MaxUser хранит минимальную platform identity. `queue_seq` — FIFO tie-breaker. FK/composite FK сохраняют tenant/session/user relations; partial unique защищают active duplicates. Подробные колонки/checks/delete behavior — [SCHEMA.md](SCHEMA.md) и Alembic. Demo reset не удаляет историю каскадом.

## Exact invariants

K=capacity>0; C=count(CONFIRMED); A=count(ALL ACTIVE offers, включая overdue до committed expiration); F=K−C−A.

1. **I01:** 0≤C≤K в committed state.
2. **I02:** максимум одна CONFIRMED booking на user/session, partial unique.
3. **I03:** максимум одна WAITING/OFFERED entry на user/session, partial unique.
4. **I04:** 0≤A≤K−C; offer резервирует место, при F=0 новая allocation запрещена.
5. **I05:** FIFO minimum `(joined_at, queue_seq)` среди WAITING; время DB под session lock, без SKIP LOCKED при выборе человека.
6. **I06:** accept только owner, включая replay; чужой owner→404.
7. **I07:** ACTIVE принимается при DB decision time < expires_at и открытом участии. Равенство — expired; DECLINED/EXPIRED/CANCELLED не принимаются.
8. **I08:** один offer→максимум одна booking. Повтор ACCEPTED возвращает ту же booking с текущим статусом, даже позднее CANCELLED.
9. **I09:** cancel booking освобождает место/создаёт domain events максимум один раз.
10. **I10:** один CheckIn на Pass; replay сохраняет id/checked_at.
11. **I11:** ACTIVE offer↔entry OFFERED; ACCEPTED→FULFILLED и одна историческая booking от offer.
12. **I12:** CONFIRMED и active waitlist одного user/session не сосуществуют.
13. **I13:** CANCELLED session без CONFIRMED/ACTIVE/active queue. COMPLETED сохраняет historical confirmed bookings, закрывает очередь/offers.
14. **I14:** максимум один pass/booking. Новый check-in: confirmed, admissible session, unrevoked pass, correct session/organization/permission. Исторический CheckIn возвращается и после последующей отмены.
15. **I15:** mutation + обязательные AuditLog/Outbox коммитятся вместе; network delivery позже и может повторяться.
16. **I16:** seat mutations сериализованы EventSession; capacity через текущий API после create не меняется. Начальный seed создаёт неразделяемую новую session внутри transaction; reset блокирует scoped sessions.
17. **I17:** наличие UUID/QR/code не даёт membership; relations не пересекают tenant/owner.

Cross-row I01/I04/I11/I12 защищены transaction layer, не обычным SQL CHECK против произвольного admin SQL. DB backup — partial unique, composite FK, positive capacity/time checks. Не реализованы fragile triggers/distributed locks.

## State machines / pass lifecycle

```mermaid
stateDiagram-v2
  state Booking {
    [*] --> CONFIRMED
    CONFIRMED --> CANCELLED
  }
  state Waitlist {
    [*] --> WAITING
    WAITING --> OFFERED
    WAITING --> LEFT
    OFFERED --> FULFILLED
    OFFERED --> LEFT
  }
  state Offer {
    [*] --> ACTIVE
    ACTIVE --> ACCEPTED
    ACTIVE --> DECLINED
    ACTIVE --> EXPIRED
    ACTIVE --> CANCELLED
  }
```

Decline/expiration→entry LEFT; автоматического возврата со старым приоритетом нет, новый join даёт новую позицию. Replay — no-op/current state, не переход графа.

```mermaid
stateDiagram-v2
  [*] --> DRAFT
  DRAFT --> OPEN: publish
  DRAFT --> CANCELLED
  OPEN --> FULL: F = 0
  FULL --> OPEN: F > 0
  OPEN --> CANCELLED
  FULL --> CANCELLED
  OPEN --> COMPLETED
  FULL --> COMPLETED
```

OPEN/FULL — projection reservation accounting; DRAFT не bookable. `complete_session` есть как domain operation, но worker НЕ планирует завершение всех sessions; публичного completion endpoint нет.

Pass DB не имеет status enum: token/short_code, booking, issued/revoked timestamps, optional CheckIn. API выводит NOT_ISSUED/VALID/CLOSED/REVOKED/USED. Новый CONFIRMED выдаёт pass в одной transaction. Token `secrets.token_hex(16)`:128bits/32hex; short code10 независимых символов32-символьного алфавита (50bits), uniqueness/collision retry. QR без PII. Новый check-in допустим до ends_at при CONFIRMED и OPEN/FULL; нижней границы времени прихода в MVP нет. Cancellation отзывает pass; USED скрывает credentials. Repair не оживляет revoked и не меняет существующий token.

## Transactions / concurrency / idempotency

READ COMMITTED; resolve immutable session id→`SELECT EventSession FOR UPDATE`→refresh dependent state→DB clock after waiting. Общий порядок: **EventSession → OrganizerMembership FOR SHARE (если нужен) → receipt/domain/audit/outbox**. Demo reset: advisory lock затем sessions по UUID. Queue claim transaction заканчивается до domain/network, queue row lock не держится при ожидании session. Create-session сначала membership, затем insert новой ещё неразделяемой session; обратной блокировки существующей session нет. Membership writer не блокирует session.

| Mutation | Atomic boundary / DB backup | Replay |
|---|---|---|
| Join/leave | Session lock; entry/allocation/receipt/events; active entry unique | Existing entry/current receipt resource |
| Cancel booking | Cancel + revoke + expired cleanup + FIFO allocation + events/receipt | Нет второго release |
| Create offer | Caller allocation transaction; F>0; bind entry/user/session; OFFERED/ACTIVE + outbox | UNIQUE waitlist_entry_id на всю историю; serialized allocator |
| Accept | Owner/deadline; заменить reservation на CONFIRMED + pass; ACCEPTED/FULFILLED/events/receipt | Та же booking/current state |
| Decline/expire | Terminal offer + LEFT entry; next FIFO allocation + outbox | Нет повторного release |
| Cancel session | Session+membership; cancel bookings/offers/entries, revoke passes, audit/outbox | CANCELLED; история сохраняется |
| Check-in | Session+membership; validate; unique CheckIn(pass_id) + audit | ALREADY_CHECKED_IN с прежним id/time |
| Create/publish | UUID insert ON CONFLICT + fields comparison; publish session+membership+audit | Same body/id или OPEN/FULL; mismatch409 |

Default lock timeout2s, statement timeout5s. Retry whole transaction только для known aborted40P01/40001/receipt unique collision, максимум3attempts+jitter после rollback. Unknown commit не retry blindly: caller повторяет immutable command. No external HTTP in transaction; SERIALIZABLE не нужен.

Participation REST: UUID Idempotency-Key scoped actor, hash action+target. Другой payload с тем же ключом→409. Новый ключ того же accepted offer всё равно не создаёт вторую booking. Response отражает текущую resource state, не старый HTTP snapshot. Bot callback содержит stable command id; inbox dedupe. Create-session UUID — key; check-in/pass uniqueness — resource identity.

## Data flow / outbox / failure handling

```mermaid
sequenceDiagram
  participant MAX
  participant API
  participant DB as PostgreSQL
  participant W as Worker
  MAX->>API: webhook + secret
  API->>DB: normalized inbox insert / dedupe
  DB-->>API: commit
  API-->>MAX: 200
  W->>DB: short lease claim
  W->>DB: session lock + domain + receipt + outbox + inbox finish
  DB-->>W: commit
  W->>DB: outbox claim
  W->>MAX: send/answer outside transaction
  W->>DB: conditional SENT by claim token
```

Claim due PENDING/expired PROCESSING uses FOR UPDATE SKIP LOCKED; claim_token fences old worker. Lease60s > delivery20s+margin; claim consumes attempt. Network/timeouts/429/retryable5xx retry; arbitrary4xx terminal. Equal jitter exponential1–2s initially, cap300s, max8attempts. Retry-After semantics не подтверждены MAX docs, код не использует header. PostgreSQL rate limiter координирует отправку; stale offer notification подавляется.

Crash before domain commit→rollback; after→receipt prevents duplicate effect. Crash after MAX send/before SENT допускает повтор: **at-least-once**, не exactly-once. Failed/suppressed rows с safe codes сохраняются; monitoring UI нет. Expiration worker атомарно закрывает offer и выбирает следующего. Задержка worker не даёт overbooking: overdue ACTIVE всё ещё резервирует capacity.

DB failure→safe503, invalid body→custom422, owner404/role403, unknown500 без traceback/SQL, X-Request-ID. UI loading/empty/error/cancelled/expired, без fake confirmation. `/ready` проверяет DB+migration head, не доступность MAX.

## Authentication / authorization / security

Raw X-Max-Init-Data: duplicate-key rejection, canonical sorted values, HMAC с WebAppData-derived key, constant-time digest, auth_date≤3600s/future≤30s. User identity только verified claim; initDataUnsafe не доверенный источник. Webhook: exactly-one secret header, bounded body/readtime, strict JSON и durable acknowledgment. Источники — MAX_CURRENT.md.

Owner-scoped API; active COORDINATOR membership per organization server-side. Participant overview без лишней PII. Check-in limiter30/min/actor process-local; shared enforcement требуется до API scale-out. QR/code не даёт роль. Private mini-app responses no-store. Logs не содержат bodies/auth/pass/SQL/rawexceptions. TLS verification включён, CA bundle может расширить trust.

Structured logs: timestamp/level/request_id/event; разрешены только внутренние UUID, известные action/outcome, HTTP status и bounded attempts. Request context очищается после каждого HTTP запроса; worker context — после каждого claim. HTTP request UUID связан с AuditLog для participation/check-in/coordinator. Webhook acceptance связывает request_id с inbox_id; inbox_id становится correlation_id bot-команды/audit/reply. Domain outbox payload хранит только дополнительные correlation/session UUID; старые rows без них читаются. Delivery logs отличают recipient_id от initiating actor_id. Worker сообщает SENT/DONE только после commit/fence, PENDING/FAILED/LOST_LEASE раздельно. MAX HTTP200 сам по себе не означает успешный message/answer body. Autonomous expiration использует один correlation UUID для audit/outbox/result.

DEV auth требует native isolated loopback/fixed user/*_dev или *_test DB и explicit config; production/Railway/MAXtoken contexts отклоняются. Compose dev auth false. DEMO_MODE требует offline development, *_demo/*_test DB, запрет MAX credentials, только demo organization. Это не evaluator bypass.

## Demo / evidence / limits

Compose: persistent PostgreSQL→migrations→synthetic seed→API/static UI+expiration-only worker. CLI A→B→pass→check-in использует те же services. Synthetic MAX IDs не являются live accounts. Real MAX demo требует отдельного provisioned контура, offline reset там запрещён.

Свежие DB constraints/races/MAXfake/frontendfixtures и Docker evidence — FINAL_TECHNICAL_REPORT.md и docs/M14_*_REVIEW.md. **M16, 19.09.2026 МСК:** по отдельной команде пользователя развёрнут собственный VPS `147.45.216.95`: host nginx с trusted Let's Encrypt IP certificate → loopback API/static mini-app; internal PostgreSQL и full worker через `compose.vps.yaml`. Migrations gated before API/worker; persistent volume, production/DEV guards, same-origin browser API. Реальные webhook/messages/callback и запись A проверены. Mini-app attachment ждёт владельца бота; real initData, A/B E2E, check-in, mobile/web и две репетиции **NOT VERIFIED**. Детали, renewal, сохранение VPN и evidence — [VPS_LIVE_DEPLOYMENT_REPORT.md](VPS_LIVE_DEPLOYMENT_REPORT.md), [VPS runbook](deploy/vps/README.md). Application/domain code M14 не менялся.

Pilot не подтверждён; external quota synchronization/automated off-host backups/alerts/retention не реализованы. На VPS выполнены private pre-fixture backup и restart/persistence smoke; full restore drill не выполнен. **Дополнение 19.09.2026:** организаторы предоставили DATA-API 1.0, commit `8504a6d9b39e6f652bce689d96e88538d7541c6b` в [example-data-api](https://gitverse.ru/stasnorman/example-data-api); схема и validator больше не являются недостающим input. [DATA-API runbook](docs/submission/DATA_API_RUNBOOK.md) описывает offline validation и отдельную тестовую session для 14 HTTP-проверок с последующей отменой, сохраняющей историю. [Свежие результаты](docs/submission/DATA_API_VERIFICATION.md): upstream validator **PASS**, exit 0, 12 предупреждений о внешних inputs; strict verifier **PASS** — 23 operations, 14 checks + 1 cleanup; **7 targeted tests PASS** на отдельной локальной PostgreSQL 17.11. **Live authenticated DATA-API NOT VERIFIED**. Application/domain runtime, OpenAPI и PRODUCT сохранены; менялись submission tooling/tests/docs. M14 evidence историческое; mini-app attachment и полный live E2E остаются в [live checklist](docs/LIVE_MAX_VERIFICATION.md).
