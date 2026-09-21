# M6 design / execution checklist

Scope: PostgreSQL durable inbox/outbox consumer, bounded retries, expiration; no M7 UI,
Celery/Redis, reminders or product expansion. Existing M0/M6 design is authorized by user.
Latest M6 request narrows scheduler to offer expiration; reminders/session completion deferred.

- [x] TDD queue claims, fencing, crash recovery, max attempts, temporary/permanent MAX errors.
- [x] Claim one item just-in-time using short FOR UPDATE SKIP LOCKED transaction.
  PENDING due or expired PROCESSING lease; attempts counts claims including abandoned claims.
  Token UUID changes on reclaim; finish requires matching token and unexpired lease.
- [x] Default8 attempts, equal-jitter exponential backoff, base2s/cap300s; nonretryable4xx
  fail immediately. 429/5xx/transport timeout retry. No documented Retry-After guarantee;
  ignore header rather than invent MAX contract. HTTP10s; per-delivery total20s; lease60s.
- [x] Database rate gate serializes outbound request admission across worker instances
  (one MAX bot per DB), conservatively all methods combined at <=2rps. No DB lock during IO.
- [x] Inbox claim followed by transaction: existing domain use case + bot reply outbox +
  fenced DONE. Extract existing execute body into execute_in(tx) without business changes.
  DomainError rolls back its savepoint before safe response; transient failure rolls back UoW.
  Parent session lock precedes final inbox lock; claim never holds inbox while waiting domain.
- [x] Reply outbox stores safe presentation/refresh reference, never token/profile. Refresh
  current owner-scoped state before delivery; stable button keys across retry persisted.
- [x] Expiration tick finds bounded due sessions, invokes existing expire_offers; session
  lock/FIFO/atomic expiration+next-offer+outbox remain authoritative.
- [x] Separate executable worker process: bounded stages, stop event, safe logs/heartbeat;
  no daemon inside API process. Recovery uses PostgreSQL lease, not local memory.
- [x] Real PostgreSQL competing claims and expiration-vs-accept tests, subprocess restart,
  full regression/Ruff/Alembic schema checks, adversarial review and report.

Sources checked 2026-09-16:
[MAX HTTP errors/rate guidance](https://dev.max.ru/docs-api),
[send limits](https://dev.max.ru/docs-api/methods/POST/messages),
[PostgreSQL SKIP LOCKED queue semantics](https://www.postgresql.org/docs/17/sql-select.html).
MAX Retry-After text not found in either checked API page. No live MAX token.
