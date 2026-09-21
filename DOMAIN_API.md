# Domain flow и REST — core reference

Core business logic M3/M4 сохранена; текущий schema head `0003_worker`.
Полный актуальный HTTP contract: [openapi.json](openapi.json), включая M5–M9 auth,
mini-app/coordinator/check-in. Матрица locks/capacity: [ARCHITECTURE.md](ARCHITECTURE.md).

## Состав

- `ParticipationService.execute(Command)` — transaction boundary, авторизация, receipt,
  dispatch и commit; async session никогда не разделяется между командами.
- `allocation.py` — expiration, создание offers, state changes/audit/outbox, OPEN/FULL projection.
- `queries.py` — capacity и FIFO queries. Никакого AI ranking.
- `contracts.py` — Action, Command, Result, DomainError.
- `auth/actor.py`, `permissions.py` — доверенный Actor и scoped active coordinator membership.
- `routes.py` — семь transport endpoints, без business duplication.

### Команда

```python
Command(
    action=Action.JOIN_WAITLIST,
    actor=Actor(user_id),          # только проверенная adapter identity
    target_id=session_id,
    command_id=command_uuid,      # immutable key одной логической операции
    correlation_id=request_uuid,
)
```

`ParticipationService(database, offer_ttl_seconds=1200)`. Результат содержит
resource_type/resource_id/status/created и optional code. Исключение DomainError
откатывает transaction. Result с code означает **committed conflict**: сейчас
OFFER_EXPIRED или NO_CAPACITY. HTTP переводит его в 409 только после commit.

## Поведение

| Use case | Проверки и результат |
|---|---|
| Join | Существующая published future OPEN/FULL session, waitlist enabled; CONFIRMED booking возвращается без entry; active entry возвращается без дубля; иначе новая WAITING и allocation |
| Leave | Owner immutable entry ID; WAITING→LEFT; OFFERED→LEFT + ACTIVE offer→CANCELLED; terminal entry — no-op; доступное место предлагается следующему |
| Book | Будущее published занятие; duplicate confirmed возвращается; active queue entry запрещает direct booking; существующая очередь обслуживается перед новичком |
| Cancel booking | Owner; CONFIRMED→CANCELLED с timestamp/reason, revoke существующего pass, затем allocation; повтор no-op; после check-in или закрытия нельзя |
| Detect/allocate | F=capacity−confirmed−ACTIVE; ACTIVE включает ещё не нормализованные просроченные rows; due offers сначала EXPIRED; кандидат ORDER BY joined_at,queue_seq |
| Create offer | Только внутренний allocator; immutable entry/user/session, entry OFFERED; deadline=min(decision_time+TTL,starts_at); durable offer_created outbox |
| Accept | Owner до replay; ACTIVE, now<expires_at/starts_at, session open/full, C+A≤K и C<K, entry OFFERED; атомарно ACCEPTED/FULFILLED/CONFIRMED booking |
| Repeated accept | Возвращает единственную историческую booking от offer с её текущим статусом; cancellation не отменяется повтором |
| Decline | ACTIVE→DECLINED, entry→LEFT; срок вышел — EXPIRED/LEFT; обратно в WAITING не переводится |
| Expire | Domain operation expire_offers(session_id), вызывается worker M6; due ACTIVE→EXPIRED, entry→LEFT, при допустимом времени allocation следующему |
| Cancel session | Active scoped coordinator; bookings CANCELLED, offers CANCELLED, entries LEFT, существующие passes revoked; check-in история сохраняется; allocator не запускается |
| Complete session | Internal complete_session(session_id), ends_at достигнут; offers/entries terminal, bookings и история сохраняются; нет REST scheduler endpoint |

После decline/expiration новый join — новое явное действие, новый entry ID и хвост очереди.
Полная заполненность включает offer reservation, а check-in не освобождает capacity.

## REST и аутентификация

Domain HTTP использует реализованный M7 `get_actor`: signed `X-Max-Init-Data`, HMAC/freshness
и owner checks. Без подтверждённой identity —401. Изолированный DEV mode описан в README;
Compose и production его не включают. Health/ready открыты. Часть integration tests использует
dependency_overrides, security/end-to-end/contract tests используют synthetic signed initData.
Это не live MAX end-to-end.

Обязательный заголовок каждой participation mutation в таблице ниже: `Idempotency-Key: <UUID>`.
Тела не нужны; переданный user_id никак не меняет actor. UUID paths валидируются FastAPI.

| Endpoint | Success |
|---|---|
| POST `/api/sessions/{session_id}/bookings` | 201 new / 200 existing/replay |
| POST `/api/sessions/{session_id}/waitlist` | 201 new / 200 existing/replay |
| DELETE `/api/waitlist/{entry_id}` | 200 |
| POST `/api/bookings/{booking_id}/cancel` | 200 |
| POST `/api/offers/{offer_id}/accept` | 200 |
| POST `/api/offers/{offer_id}/decline` | 200 |
| POST `/api/admin/sessions/{session_id}/cancel` | 200 |

Ответ: `{ "resource_type": "BOOKING", "resource_id": "<UUID>", "status": "CONFIRMED" }`.
Ошибки domain: `{ "error": { "code": "OFFER_EXPIRED", "message": "..." }, "request_id": "..." }`.
401 authentication, 403 membership, 404 отсутствующий/чужой owner resource,
409 domain conflict, 422 malformed input/key, 503 DB operation failure. Внутренние
SQL/exception strings не включаются. Deadline conflict 409 может означать, что expiration
и следующий offer **уже сохранены**; транспорт не откатывает их.

Нет публичных create-offer/expire endpoints или произвольного выбора человека для offer.
Mini-app read API/auth, coordinator UI и worker реализованы M5–M9 и описаны в текущем OpenAPI.

## Idempotency, audit и outbox

Receipt scope `(actor_id, command_id)`; canonical hash содержит action и immutable target ID.
Тот же key с другим action/target отклоняется. Старая join/leave кнопка не воздействует
на новую entry. Accepted replay возвращает cancelled booking, если отмена уже произошла.
Права owner/coordinator проверяются до replay, включая текущую active membership.
Thrown validation errors не создают receipt. Committed capacity refusal записывает
Session resource: повтор старого key не повторяет allocation/booking даже если место
позднее появилось; для нового действия нужен новый key.

Audit создаётся только при фактических переходах. Помимо минимальных M0 event types,
фиксируются waitlist_offered/left/fulfilled и session_open/full/completed. Cancellation
занятия использует утверждённое имя `event_cancelled`. Coordinator/system close создаёт
waitlist_left notification для WAITING; OFFERED получает notification своего offer;
подтверждённый участник — booking_cancelled. No-op не создаёт повторных уведомлений.

Outbox создаётся PENDING, доставка/lease/retry реализованы worker M6. Dedupe key =
`event_type:resource_id` для одноразовых уведомляемых переходов. Изменения domain,
audit/outbox и receipt атомарны; тест с injected storage failure проверяет rollback всех.
Внутри transaction нет внешнего HTTP IO.

## Transactions и retry — M4

READ COMMITTED, EventSession FOR UPDATE, для coordinator membership FOR SHARE,
DB decision time после lock. Вся команда, audit/outbox и receipt — один commit.
Lock timeout 2 секунды; statement timeout по умолчанию 5 секунд на statement.
40P01/40001 и только unique collision `uq_receipt_actor_command` повторяют всю
откатившуюся transaction в новом AsyncSession: максимум 3 попытки всего, с jitter.
Cross-session key collision после rollback возвращает `409 IDEMPOTENCY_CONFLICT`.
Другие DB errors, включая lock timeout/unknown commit, не повторяются автоматически.
SQLAlchemy errors получают safe `503 DATABASE_OPERATION_FAILED`; исключения вне
SQLAlchemy — общий safe 500, без SQL/tracebacks.

Если ответ потерян, caller повторяет **тот же** Idempotency-Key и payload.
Сохранённый receipt возвращает текущее состояние ресурса; новый key означает новую
команду. Accept дополнительно идемпотентен по source_offer_id: повтор после cancellation
возвращает CANCELLED, не создаёт новую booking. Проверки ownership выполняются до replay.

Tests `world` fixture очищают все 14 model tables **только выделенной `_test` БД** между
сценариями и используют настоящие commits. Нельзя запускать эти suites параллельно на
одной БД или направлять TEST_DATABASE_URL на полезные данные. Это test isolation,
не production demo reset.

Проверки и точные команды: [M3_REPORT.md](M3_REPORT.md), [M4_REPORT.md](M4_REPORT.md).

## M8 — Pass/check-in API

All routes require M7 verified identity. Credential values never belong in query strings.

| Route | Contract |
|---|---|
| GET `/api/me/bookings/{booking_id}/pass` | Owner only404 otherwise; no-store. booking details, derived status, optional check_in. token/short_code only when VALID. |
| POST `/api/me/bookings/{booking_id}/pass` | Owner-only idempotent repair of a missing legacy pass. No body required. Session lock, current booking validity; existing passes never regenerated. |
| GET `/api/check-in/sessions/{session_id}` | Active coordinator membership; event/time/venue/DEMO context only. No attendee catalog. |
| POST `/api/check-in/sessions/{session_id}` | JSON exactly one `{token: hex32}` or `{short_code: code10}` (optional central hyphen, lowercase accepted). Unknown fields422. |

New admission201: status CHECKED_IN, message «Посещение отмечено», check_in{id,checked_at},
booking_id, session_id, booking_status, session_status. Duplicate200: status ALREADY_CHECKED_IN,
message «Пропуск уже использован», the same check_in. Current membership still required.
No token/code or user PII in admission response. Business idempotency is per immutable pass,
so no extra Idempotency-Key needed; token/code submissions converge on the same CheckIn.

Errors:403 FORBIDDEN;404 PASS_NOT_FOUND (also foreign tenant);409 PASS_WRONG_SESSION or
PASS_INVALID;422 INVALID_PASS_INPUT;429 CHECKIN_RATE_LIMIT. Existing request error envelope
and human messages retained. Session lock timeout/DB faults return safe infrastructure errors.
30 attempts/minute per actor per API process; production ingress must retain no-body logging.
# M9 coordinator additions

All endpoints require the existing signed MAX actor (or explicitly guarded local DEV mode),
current active COORDINATOR membership and no-store responses. Membership is server-side.

| Method / path | Result |
|---|---|
| GET /api/admin/organizations | Only actor's active organizations; ordinary user gets empty items. |
| GET /api/admin/organizations/{id}/venues | Own organization's preconfigured venues. |
| GET /api/admin/organizations/{id}/sessions?offset=0 | Summaries,20/page,has_more. |
| POST /api/admin/organizations/{id}/sessions | Draft; id,venue_id,title,capacity,starts_at,ends_at,instructions,waitlist_enabled. First201, identical id/payload200, conflict409. |
| GET /api/admin/sessions/{id} | Summary plus confirmed/waitlisted/active_offers/offers_accepted/offers_expired/checked_in. |
| POST /api/admin/sessions/{id}/publish | Future DRAFT→OPEN; repeated OPEN/FULL200; terminal409. |
| GET /api/admin/sessions/{id}/participants?offset=0 | Booking history plus active queue records;20/page; no identity or credentials. |
| POST /api/admin/sessions/{id}/cancel | Existing operation, mandatory Idempotency-Key UUID; UI explicit confirmation. |

Existing M8 GET/POST /api/check-in/sessions/{id} reused unchanged. Foreign organization/venue
403, unknown object404, invalid/extra create fields422. No role-assignment HTTP endpoint.
Count definitions and transaction boundaries: current ARCHITECTURE.md and OpenAPI.

## M10 error-boundary clarification

Database transport/refusal/deadline failures escaping SQLAlchemy wrapping return503 with
`{"error":{"code":"BACKEND_UNAVAILABLE"},"request_id":"..."}`. SQLAlchemy errors retain
503 DATABASE_OPERATION_FAILED. X-Request-ID matches the response field; no exception text,
SQL or secrets are exposed. Retry mutations with their original idempotency key; a lost
response does not prove rollback. Unexpected programming errors still return sanitized500.
