# M6 — durable worker

## Запуск

Python3.12+, PostgreSQL; отдельный процесс от FastAPI. Из `backend/` (PowerShell):

```powershell
& .venv\Scripts\python.exe -m alembic upgrade head
& .venv\Scripts\python.exe -m mesto_est.worker
```

Настройки берутся из environment или корневого ignored `.env`. Требуются DATABASE_URL,
MAX_BOT_TOKEN; optional MAX_CA_BUNDLE добавляет доверенные CA без отключения TLS проверки.
Один бот на одну DB. Несколько worker instances допустимы при **одинаковых WORKER_* settings**.
API readiness проверяет schema head; миграции не применяются worker автоматически.

```powershell
# Один ограниченный цикл (не drain всей очереди):
& .venv\Scripts\python.exe -m mesto_est.worker --once
# Expiration без MAX credentials:
& .venv\Scripts\python.exe -m mesto_est.worker --expiration-only --once
```

Default: 8 claims/attempts, lease60s, delivery budget20s, batch20, tick1s. Отдельные
асинхронные loops для inbox, delivery и expiration: медленная сеть не блокирует expiration.
Graceful SIGINT/SIGTERM останавливает новые claims; текущая операция завершается/истекает
по timeout. Жёсткое завершение оставляет PROCESSING для recovery после lease.

Старый single-record CLI теперь использует тот же fenced Worker. `process-inbox` создаёт
ответ в outbox; delivery выполняется worker или отдельным `deliver-notification`.
Exit0 означает завершение цикла, а не гарантию SENT каждой записи: смотреть persisted status.
Исторический M5 OneShotAdapter остаётся только тестовым harness; не запускать его на рабочей DB.

## Claim и границы транзакций

1. Короткая transaction выбирает одну due PENDING или lease-expired PROCESSING запись:
   `SELECT ... FOR UPDATE SKIP LOCKED`, ORDER BY next_attempt_at,id. Это порядок доставки,
   не domain FIFO. Claim увеличивает attempts, устанавливает новый UUID token и lease_until.
2. При исчерпании attempts запись становится FAILED; cleanup считается progress в batch,
   а не пустой очередью. Неактуальный poison item не блокирует следующие записи.
3. Inbox: без inbox row lock выполняются actor resolution и существующий domain service;
   domain + audit + receipt + domain outbox + reply outbox + fenced DONE коммитятся вместе.
   `execute_in(tx)` — тот же M4 код с caller-owned boundary. DomainError откатывает savepoint;
   DB error откатывает всю unit of work. Bounded M4 retry повторяет всю unit of work только
   после известных transaction aborts. Lease потерян → полный rollback.
4. Delivery: свежий owner-scoped read, release transaction, запрос MAX, затем короткий
   условный UPDATE status. WHERE проверяет PROCESSING + token + lease_until>DB clock.
   Старый worker не может перезаписать SENT/FAILED или completion нового владельца.

Нет inbox lock при ожидании EventSession. Claim никогда не держит domain locks.
У существующих mutations сохраняются session-first locking, READ COMMITTED, capacity C+ACTIVE.
Ни network IO, ни ожидание backoff не выполняются внутри domain transaction.

## Retry policy

| Сбой | Действие |
|---|---|
| Connection error, connect/read/total timeout | PENDING с backoff, до max attempts |
| HTTP429, HTTP5xx | PENDING с backoff, до max attempts |
| Остальные HTTP4xx / redirects | FAILED; произвольные ошибки клиента не повторяются |
| HTTP200 success=false | FAILED; для недоступного callback answer допускается один fallback DM |
| Некорректный success JSON / неизвестный результат отправки | Bounded retry; возможен дубликат сообщения |
| Исчерпаны8 claims, включая crash после claim | FAILED, автоматических попыток больше нет |
| Устаревший offer_created | SUPPRESSED без отправки |
| DB outage/неизвестный commit | Durable lease/receipt сохраняют возможность безопасного recovery |

Delay = Uniform(ceiling/2, ceiling), ceiling=min(300,2^attempt) seconds. Первая пауза1–2s.
Время расписания и lease берётся из PostgreSQL. attempt считается при claim, поэтому crash
также расходует budget. Terminal FAILED требует диагностики и явного управляемого replay;
безусловный автоматический reset attempts не предусмотрен.

HTTP client имеет connect timeout3s и общий запрос10s; worker delivery20s включает ожидание
rate gate и возможный callback fallback. Settings запрещают lease<=delivery_timeout+5s.
MAX API не вызывается в retry loop клиента: каждая попытка — отдельный persisted claim.

Официальные источники проверены2026-09-16:
[MAX HTTP codes/rate guidance](https://dev.max.ru/docs-api),
[MAX POST messages](https://dev.max.ru/docs-api/methods/POST/messages),
[PostgreSQL queue locking](https://www.postgresql.org/docs/17/sql-select.html).
В проверенных MAX страницах гарантия Retry-After не найдена; header не является частью
реализованной policy. Код не предполагает его наличие или единицы измерения.

## Rate gate и доставка

PostgreSQL singleton max_delivery_budget обеспечивает общее разрешение на запрос не чаще
одного раза за0.55s для всех методов/адресатов. Gate transaction завершается до HTTP.
Это консервативнее documented 2 messages/s/dialog и общей рекомендации30rps.
Gate ограничивает admission, не гарантирует интервалы фактического сетевого прибытия
при произвольной остановке/задержке процесса; ответ429 по-прежнему обрабатывается retry policy.

Доставка — **at-least-once attempts с ограниченным retry budget**, не exactly-once и не
гарантия получения пользователем. Crash после send, до SENT или потерянный ответ MAX могут
повторить сообщение. Fencing защищает DB completion, но не может отозвать внешний HTTP
запрос у старого владельца. Транзакции PostgreSQL и MAX не объединяются.

Business effects защищены atomic outbox/receipt и session locks. Каждая retry-карточка
получает стабильный command key UUIDv5(outbox_id,action/resource), поэтому повторная отправка
не меняет identity кнопки. Перед delivery reply перечитывает current resource; cancelled
booking не отображается confirmed. Данные могут измениться после чтения, поэтому callback
снова проверяет backend. Raw user profile, token, SQL и тексты исключений не логируются.

## Expiration

Loop выбирает bounded batch session IDs с due ACTIVE offers. Для каждого вызывает
`ParticipationService.expire_offers`: session FOR UPDATE, DB decision clock, EXPIRED/LEFT,
освобождение reservation, FIFO allocation и соответствующие outbox/audit в одной transaction.
Повтор двух workers безопасен; accept конкурирует за тот же session lock. Уже ACCEPTED
offer не истекает; истёкший до решения accept не создаёт booking.

Cursor по session UUID вращает scan; ошибка одной session логируется и не блокирует
следующие. Cursor может потеряться при restart: корректность и idempotency живут в БД.
Tick1s — интервал между bounded scans, не обещание точности scheduler в1s под любой нагрузкой.
Reminders и session completion из первоначального широкого M0 checklist в уточнённый M6
не включены; здесь реализован только запрошенный offer expiration.

## Наблюдение

Structured safe events: worker_started/stopped/tick/failed/expiration_failed. Tick — process
heartbeat, не обещание успешной доставки. Для диагностики читать только metadata очереди:

```sql
SELECT status, count(*), min(created_at), min(next_attempt_at)
FROM notification_outbox GROUP BY status;
SELECT id, kind, attempts, last_error_code FROM notification_outbox WHERE status='FAILED';
SELECT id, lease_until FROM notification_outbox
WHERE status='PROCESSING' AND lease_until < clock_timestamp();
```

Proofs и точные commands — [M6_REPORT.md](../M6_REPORT.md).
**REAL MAX SMOKE TEST: NOT RUN**: token отсутствует; HTTP tests используют mock MAX,
restart tests — настоящий отдельный процесс, настоящий PostgreSQL и локальный fake sender.
