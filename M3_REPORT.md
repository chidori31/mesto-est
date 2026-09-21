# MILESTONE REPORT — M3

**Дата:** 2026-09-16. **Результат:** PASS для последовательного execution scenario.
**Concurrency-safe реализация не заявляется. M4 не выполнен и не начат.**

## DONE

- Изучены M0 architecture/API contract, M3 implementation plan, модели/constraints M2,
  foundation M1 и существующие тесты. Нового применимого AGENTS.md в repository нет.
- TDD: критический набор записан до реализации, первый RED — 19 failures из-за отсутствующего
  сервиса. Реализованы join/duplicate join/leave, cancel booking, capacity, FIFO allocator,
  create/accept/decline/expire offer, cancel session.
- По утверждённому плану M3 также реализованы direct booking и domain complete_session,
  без дополнительных публичных scheduler/admin CRUD endpoints.
- Decline/expiration → entry LEFT; новое вступление создаёт новую entry в хвосте.
  FIFO = joined_at + queue_seq, без ranking.
- Accept атомарно переводит offer ACCEPTED, entry FULFILLED и создаёт CONFIRMED booking.
  Sequential repeat возвращает прежний booking ID и текущий статус, включая CANCELLED.
- Audit/outbox/receipt сохраняются в одной transaction с domain effect. Outbox worker отсутствует.
- Добавлены семь REST endpoints, обязательный UUID Idempotency-Key, ownership и scoped
  coordinator permission. Raw DB/exception text клиенту не возвращается.
- HTTP auth закрыт до M7; проверки transport выполняются с test-only dependency override Actor.
- Документированы подтверждённые гарантии и границы M3/M4; schema M2 не менялась.

## FILES

### Новые

- `backend/src/mesto_est/participation/contracts.py` — Action/Command/Result/DomainError.
- `backend/src/mesto_est/participation/queries.py` — C/A/F, active records, FIFO.
- `backend/src/mesto_est/participation/allocation.py` — expiration/allocation/projection,
  state transitions, audit/outbox records.
- `backend/src/mesto_est/participation/service.py` — use cases, transaction boundary,
  idempotency, session lifecycle.
- `backend/src/mesto_est/participation/routes.py` — minimal REST adapter.
- `backend/src/mesto_est/auth/{__init__,actor,dependencies,permissions}.py` — trusted identity seam,
  fail-closed HTTP dependency, coordinator permission.
- `backend/tests/integration/domain_helpers.py`, `test_participation.py`, `test_idempotency.py`,
  `test_session_lifecycle.py`, `test_participation_api.py`.
- `backend/tests/unit/test_deadlines.py`.
- `DOMAIN_API.md`, `M3_REPORT.md`, `docs/verification/m3-results.json`.

### Изменены

- `main.py` — router wiring, безопасные domain/DB error handlers.
- `settings.py`, `.env.example` — OFFER_TTL_SECONDS, default 1200.
- `tests/integration/conftest.py` — committed scenario fixture для выделенной test DB.
- `ARCHITECTURE.md`, `README.md` — актуальное состояние M3 и explicit limitations.

Migration files, dependency lock/pyproject и исторические M0–M2 reports не изменены:
сравнение с pre-M3 SHA-256 snapshot — PASS. Commit/push/deployment не выполнялись.

## VERIFICATION

**Среда:** Python 3.12.0, PostgreSQL 17.11, существующие pinned dependencies M1.
Реальная отдельная БД `mesto_m3_test`, loopback port 55439. PostgreSQL integration tests
не заменялись SQLite/mocks. Команды выполнялись последовательно на одной test DB.

### Создание test DB

Фактически выполнено из workspace:

```powershell
& 'work\m1\pg\pgsql\bin\pg_ctl.exe' -D work\m1\pgdata -l work\m1\postgres.log -o '-h 127.0.0.1 -p 55439' -w start
$env:PGPASSWORD = [IO.File]::ReadAllText((Resolve-Path 'work\m1\pg-password.txt'))
& 'work\m1\pg\pgsql\bin\createdb.exe' -h 127.0.0.1 -p 55439 -U mesto_test_admin mesto_m3_test
Remove-Item Env:\PGPASSWORD
```

PASS / exit 0. URL создан в scratch `work/m3/db-url.txt`; реальные credentials в исходники
или report не включены. `world` fixture использует настоящие commits, а assertions читают
состояние через новые SQLAlchemy sessions. Между сценариями очищаются model tables
только этой одноразовой БД. Это test isolation, не реализация demo reset.

### RED и исправления

Из `backend/` с TEST_DATABASE_URL, прочитанным из указанного scratch:

```powershell
& '.venv\Scripts\python.exe' -m pytest tests/integration/test_participation.py tests/integration/test_idempotency.py tests/integration/test_session_lifecycle.py -q --tb=short
```

- До domain реализации: **FAIL, exit 1 — 19 failed**, модули отсутствовали.
- После первого implementation: **18 passed, 1 failed**. Ошибка самого lifecycle test:
  вместо booking ID передавался session ID; target исправлен без ослабления ожидаемого поведения.
- REST RED: `.venv/Scripts/python.exe -m pytest -q tests/integration/test_participation_api.py -k mutations_fail_closed --maxfail=1`
  — **FAIL**, ожидался 401, до добавления маршрутов был 404.
- REST GREEN: `.venv/Scripts/python.exe -m pytest -q tests/integration/test_participation_api.py`
  — **PASS, 13 passed in 5.22s**.
- Read-only review выявил отсутствие outbox для WAITING при отмене занятия. Добавлен тест:

```powershell
& '.venv\Scripts\python.exe' -m pytest tests/integration/test_session_lifecycle.py::test_session_cancel_notifies_waiting_users_once -q --tb=short
```

  **FAIL, exit 1:** ожидалось одно сообщение, было ноль. Исправлена запись durable notification;
  имя audit event приведено к утверждённому `event_cancelled`. Финальный набор содержит этот тест.

Целевой набор после исправлений:

```powershell
& '.venv\Scripts\python.exe' -m pytest tests/integration/test_participation.py tests/integration/test_idempotency.py tests/integration/test_session_lifecycle.py tests/integration/test_participation_api.py tests/unit/test_deadlines.py -q --tb=short
```

**PASS — 45 passed in 17.44s.** Повторный read-only review оставшихся конкретных
дефектов последовательного flow не обнаружил; это дополнительная проверка, не замена тестов.

### Финальный regression

Точные команды, cwd `outputs/mesto-est/backend`:

```powershell
$env:TEST_DATABASE_URL = [IO.File]::ReadAllText((Resolve-Path '..\..\..\work\m3\db-url.txt'))
$env:DATABASE_URL = $env:TEST_DATABASE_URL
& '.venv\Scripts\python.exe' -m pytest -q --tb=short
& '.venv\Scripts\python.exe' -m alembic check
& '.venv\Scripts\python.exe' -m ruff check .
& '.venv\Scripts\python.exe' -m ruff format --check .
```

| Проверка | Фактический результат |
|---|---|
| Полный pytest | **PASS — 94 passed in 29.24s**, без skips |
| Alembic check | **PASS — No new upgrade operations detected** |
| Ruff lint | **PASS — All checks passed** |
| Ruff format | **PASS — 47 files already formatted** |
| `.venv\Scripts\python.exe -m alembic current` | **PASS — 0002_domain (head)** |
| Сравнение migrations/lock/pyproject/historical reports | **PASS**, без изменений |
| Проверка Git-visible files на созданные PG credentials | **PASS**, совпадений нет |

Последние три проверки выполнены script `work/m3/final_evidence.py` из workspace:

```powershell
& 'outputs\mesto-est\backend\.venv\Scripts\python.exe' work\m3\final_evidence.py
```

Фактические результаты сохранены: [m3-results.json](docs/verification/m3-results.json).
Script сохраняет уже полученный итог pytest, не выдаёт его за новый запуск.

После проверок тестовый PostgreSQL остановлен:
`& 'work\m1\pg\pgsql\bin\pg_ctl.exe' -D work\m1\pgdata -m fast -w stop`
— **PASS / exit 0, server stopped**.

### Проверенные invariants

- C+A≤K, OPEN/FULL projection; отдельный K=2 scenario; ACTIVE резерв не крадётся прямой записью.
- CONFIRMED booking несовместима с WAITING/OFFERED того же user/session.
- Offer принадлежит конкретным entry/user/session; ACTIVE↔OFFERED; ACCEPTED→FULFILLED
  и ровно одна историческая booking.
- FIFO при равных joined_at определяется queue_seq; direct booking не обгоняет очередь.
- При now==expires_at предложение expired; TTL ограничен starts_at; после starts_at новый offer не выдаётся.
- Expired accept/decline коммитят EXPIRED/LEFT; следующий FIFO offer сохраняется даже при HTTP 409.
- Wrong-user accept скрыт 404 до и после принятия. Coordinator replay проверяет текущую membership.
- Повторы join/cancel/accept/leave не создают вторых domain effects; старый leave не трогает новую entry.
- Same key + different action/target → conflict; accepted replay после cancel возвращает CANCELLED booking.
- CANCELLED session без confirmed bookings/active offers/active entries; COMPLETED сохраняет confirmed history.
- Инъекция storage failure при INSERT outbox откатывает booking/entry/offer, audit, outbox и receipt вместе.
- HTTP auth fail-closed на всех семи маршрутах, обязательный UUID key, safe error correlation.

## RISKS

- **Concurrency correctness не доказана.** Independent connections/barriers, races, deadlock retries,
  cross-session command-key collisions и неизвестный commit outcome остаются M4.
- Базовый EventSession lock/READ COMMITTED присутствует по M0; наличие lock не заменяет race tests.
  SQLAlchemy DB failure сейчас преобразуется в безопасный 503; детальная retry policy впереди.
- Обычный domain REST сейчас возвращает 401: подлинная MAX authentication появится M7.
  Работоспособность проверена с trusted test Actor, не с production auth bypass и не MAX E2E.
- Outbox только записывается; сообщения ещё не доставляются. Worker/scheduler — M6.
- Полный test suite очищает выделенную `_test` DB и запускается последовательно; нельзя
  направлять его на реальные данные или одновременно запускать второй suite на ту же БД.

## DECISIONS

- Сохранены state machines/schema M0–M2; новая миграция не понадобилась.
- DomainError = rollback; Result.code = committed conflict. Это сохраняет expiry effects при HTTP 409.
- CommandReceipt связывает actor/key с action/hash/immutable target и возвращаемым ресурсом;
  повтор не воскрешает прошлую запись. NO_CAPACITY replay не запускает новую попытку с прежним key.
- Decline и expiration выводят из очереди, новый явный join становится в хвост.
- REST остаётся закрытым без настоящей identity; не введены user_id authentication или demo secrets.
- Direct booking, complete_session, audit/outbox/receipts включены, поскольку это scope утверждённого
  M3 IMPLEMENTATION_PLAN, а не worker или UI следующих milestones.
- Cancel учитывает существующие Pass/CheckIn для политики M0. Выдача pass, check-in use case
  или endpoint не реализованы.

## BLOCKERS

Блокеров завершения последовательного M3 нет. Подключение реальной HTTP identity
планово остаётся M7; это явно ограничивает текущий внешний запуск domain endpoints.

## NEXT

**Остановиться. Ждать только команды «Продолжай M4».**
M4, MAX bot, outbox worker, mini-app и check-in implementation не начаты.

## REASONING

Один service layer обеспечивает один последовательный flow для будущих REST/MAX adapters.
DB constraints M2 дополняются domain guards, FIFO и атомарным сохранением фактов/уведомлений.
Проверки читают committed state и показывают корректность повторных последовательных действий;
они намеренно не объявляются доказательством поведения при конкуренции.
