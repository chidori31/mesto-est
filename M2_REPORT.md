# MILESTONE REPORT — M2

**Дата:** 2026-09-16, Europe/Moscow. **Scope:** только Domain model + state machines.
**Результат:** PASS. M3 не начат.

## DONE

- Изучены архитектура M0, план M1–M14, весь существующий backend M1 и его миграция.
  В repository/применимых родительских каталогах AGENTS.md нет. Найденный AGENTS.md
  внутри `work/m0-tools/node_modules/cytoscape` относится к чужой dependency subtree
  и к этому backend не применяется.
- Исходный Git: локальная ветка `m1-foundation`, файлы M1 ещё untracked, commits нет.
  До изменений сохранён SHA-256 snapshot существующих файлов для проверки scope.
- Созданы 14 моделей: Organization, OrganizerMembership, Venue, EventSession, Booking,
  WaitlistEntry, Offer, Pass, CheckIn, NotificationOutbox, AuditLog, минимальный MaxUser,
  а также технические WebhookInbox и CommandReceipt из утверждённого M0/плана M2.
- UUID primary keys, timestamptz, обоснованные unique/query indexes, FK с RESTRICT,
  enum/status CHECK и pure state-transition rules.
- Составные FK обеспечивают tenant Venue→Session и ownership Entry→Offer→Booking.
- Partial UNIQUE физически запрещают повторные активные booking/waitlist;
  UNIQUE Pass.booking_id + CheckIn.pass_id запрещают двойной check-in одного booking.
- Создана миграция `0002_domain`; baseline `0001_baseline` сохранена без изменений.
- Обновлены ARCHITECTURE/README, добавлен подробный SCHEMA.md и фактические verification artifacts.

## FILES

### Новые

- `backend/src/mesto_est/model_support.py` — общие UUID/timestamp/enum mappings.
- `backend/src/mesto_est/models.py` — явный реестр всех таблиц.
- `backend/src/mesto_est/organizations/{__init__,models}.py`.
- `backend/src/mesto_est/participation/{__init__,models,states}.py`.
- `backend/src/mesto_est/checkin/{__init__,models}.py`.
- `backend/src/mesto_est/messaging/{__init__,models}.py`.
- `backend/src/mesto_est/audit.py` — AuditLog/CommandReceipt.
- `backend/migrations/versions/0002_domain_domain_model_and_postgresql_invariants.py`.
- `backend/tests/integration/{conftest,test_constraints,test_migrations}.py`.
- `backend/tests/unit/test_states.py`.
- `SCHEMA.md`, `M2_REPORT.md`, `docs/verification/m2-results.json`, `docs/verification/m2-schema.json`.

### Изменены существующие

- `backend/src/mesto_est/db.py` — naming convention metadata, актуальное описание Base.
- `backend/migrations/env.py` — регистрация models перед autogenerate/check.
- `backend/tests/integration/test_bootstrap.py` — ожидается текущая domain metadata/head,
  а не пустая M1 schema; общий settings fixture вынесен в conftest.
- `ARCHITECTURE.md` — M2 уточнения с причинами, границы DB guarantees.
- `README.md` — текущая стадия/схема и ссылки на M2.

Зависимости, M1 baseline, M0_REPORT и M1_REPORT не изменены — проверено hashes.
Не созданы service/allocator/accept/locking/MAX/frontend реализации.

## VERIFICATION

Среда: Python 3.12.0, PostgreSQL 17.11, существующий lock M1.
Все DB-тесты — реальный PostgreSQL через asyncpg; SQLite/mocks не использовались.

### RED → GREEN

До моделей и миграции из `backend/` выполнено:

```powershell
$env:TEST_DATABASE_URL = [IO.File]::ReadAllText((Resolve-Path '..\..\..\work\m1\db-url.txt'))
& '.venv\Scripts\python.exe' -m pytest tests/integration/test_constraints.py tests/unit/test_states.py -q --tb=short
```

**FAIL, exit 1: 25 failed.** DB-тесты явно обнаружили отсутствие domain tables;
state tests — отсутствующий модуль. Сборка тестов работала; это исходный RED перед реализацией.

После моделей/миграции та же команда: **PASS, exit 0: 25 passed in 3.63s**.
Полный набор затем: **43 passed**. Добавлены дополнительные проверки реальных constraints
и миграционного roundtrip; итоговый набор — 49 тестов.

Генерация миграции, cwd `backend/`:

```powershell
& '.venv\Scripts\python.exe' -m alembic revision --autogenerate --rev-id 0002_domain -m 'Domain model and PostgreSQL invariants'
```

**PASS, exit 0.** DDL просмотрен; migration не импортирует runtime models.
Первый `ruff check . --fix`: **FAIL** — две строки CHECK длиной 170 символов;
разбиты на соседние строковые литералы без изменения SQL. Финальный Ruff — PASS.

### Отдельная чистая БД

Из workspace реально создана новая `mesto_m2_test`, отдельно от M1:

```powershell
$env:PGPASSWORD = [IO.File]::ReadAllText((Resolve-Path 'work\m1\pg-password.txt'))
& 'work\m1\pg\pgsql\bin\createdb.exe' -h 127.0.0.1 -p 55439 -U mesto_test_admin mesto_m2_test
Remove-Item Env:\PGPASSWORD
```

**PASS, exit 0.** Credentials не печатались и не добавлены в repository.
URL новой БД записан в локальный scratch `work/m2/db-url.txt` через SQLAlchemy URL.set;
проверочный runner передаёт его как DATABASE_URL и TEST_DATABASE_URL.

### Финальный прогон

Реально выполнено из workspace:

```powershell
& 'outputs\mesto-est\backend\.venv\Scripts\python.exe' work\m2\verify.py
```

**PASS, exit 0.** Runner выполнил следующие команды, cwd `outputs/mesto-est/backend`:

| Точная команда | Фактический результат |
|---|---|
| `.venv\Scripts\python.exe -m alembic upgrade head` | PASS / 0, с новой пустой БД |
| `.venv\Scripts\python.exe -m alembic downgrade base` | PASS / 0 |
| `.venv\Scripts\python.exe -m alembic upgrade head` | PASS / 0, повторный clean upgrade |
| `.venv\Scripts\python.exe -m alembic upgrade head` | PASS / 0, no-op повтор |
| `.venv\Scripts\python.exe -m alembic current` | PASS / 0 — `0002_domain (head)` |
| `.venv\Scripts\python.exe -m alembic check` | PASS / 0 — No new upgrade operations detected |
| `.venv\Scripts\python.exe -m pytest -q` | PASS / 0 — **49 passed in 12.43s**, без skips |
| `.venv\Scripts\python.exe -m ruff check .` | PASS / 0 — All checks passed |
| `.venv\Scripts\python.exe -m ruff format --check .` | PASS / 0 — 32 files already formatted |
| `.venv\Scripts\python.exe -m pip check` | PASS / 0 — No broken requirements found |

49 тестов = 18 unit/HTTP/config/state tests и 31 PostgreSQL integration test.
Подробный вывод: [m2-results.json](docs/verification/m2-results.json).

### Что доказано тестами

- Дубликат CONFIRMED booking отвергается именно `uq_booking_confirmed`; после CANCELLED
  новая booking разрешена. UNIQUE source_offer действует и на отменённую историю.
- Все четыре пары WAITING/OFFERED дубликатов запрещены; после LEFT новый join-record разрешён,
  queue_seq возрастает даже при пропусках sequence.
- Offer с чужим user, session или отсутствующей entry отвергается composite FK.
  Booking не может ссылаться на offer другого user/session; вторая попытка offer на entry запрещена.
- Venue другого tenant не может быть связана с EventSession; несуществующий user отклоняется FK.
- Дубли pass на booking, token, short_code и check-in отклоняются именованными constraints.
  Удаление связанного pass/booking блокируется RESTRICT.
- Capacity 0/-1 и неверный интервал запрещены; capacity 1 допустима.
- Unknown statuses отвергаются raw SQL; ORM восстанавливает BookingStatus, а timestamp — timezone-aware.
- Receipt/outbox/inbox dedupe keys уникальны; статус/timestamp и PROCESSING/lease guards работают.
- Каждая таблица реально имеет UUID PK, created_at timestamptz и RESTRICT FK.
- Graph tests перебирают все пары Booking/Waitlist/Offer/Session и сравнивают с буквальными
  рёбрами M0; запрещены обратные, self- и cross-enum переходы.
- Upgrade/downgrade/clean-upgrade проходят два цикла в тесте; после downgrade нет domain
  tables или orphan sequence; после upgrade есть 14 domain tables и одна owned sequence.
- HTTP/bootstrap проверки M1 продолжают проходить; readiness учитывает новую head.

PostgreSQL inspection подтвердил **14 таблиц M2, 17 FK, 24 CHECK constraints** плюс
PK/UNIQUE/partial indexes. Снимок настоящего каталога, включая predicates:
[m2-schema.json](docs/verification/m2-schema.json). Это inspection БД, не печать ORM metadata.

После проверки временный PostgreSQL остановлен командой из workspace:
`& 'work\m1\pg\pgsql\bin\pg_ctl.exe' -D work\m1\pgdata -m fast -w stop` —
**PASS / exit 0**, `server stopped`.

## RISKS

- Capacity C+A≤K, связность статусов нескольких таблиц, FIFO, deadlines, authorization,
  idempotent use cases и атомарный audit/outbox требуют транзакционного слоя M3/M4.
  PASS schema tests не означает доказанную конкурентную корректность приложения.
- Полиморфные aggregate/resource IDs не имеют фиктивных FK: существование и tenant проверят сервисы.
- Audit append-only пока policy приложения; privileged SQL не блокируется. Доступы runtime
  и отдельная migration role решаются при дальнейшей инфраструктуре.
- Downgrade удаляет данные M2, применяется здесь только к одноразовой test DB.
  Нельзя запускать integration suite на пользовательской БД или параллельно с другими writers.
- Pass format/unique не доказывают случайность; CSPRNG и check-in permissions принадлежат M8.
- ORM updated_at onupdate не является DB trigger; raw SQL writers обязаны обновлять timestamp.

## DECISIONS

- Capacity строго **>0**, как I01 в M0.
- Enum хранится VARCHAR+CHECK: допустимые значения физически защищены без lifecycle
  глобальных native enum types. Именованные constraints дают точную диагностику тестов.
- FK только RESTRICT: история не исчезает каскадом. Один Pass на Booking и один CheckIn
  на Pass достаточны для уникальности check-in на Booking, без дублирования booking_id.
- MaxUser нужен как единая identity для всех FK. Inbox/receipt созданы только как records,
  согласно §3 M0 и явному scope плана M2; integrations не реализованы.
- Исправлено реальное противоречие текста M0: «Pass появляется в M8» теперь означает
  функциональность M8, а таблица создаётся M2. Причина зафиксирована в ARCHITECTURE §3/§16.
- Дополнительные timestamps, representations и row-local checks описаны с причинами
  в ARCHITECTURE §16 и [SCHEMA.md](SCHEMA.md); бизнес-архитектура не заменена.

## BLOCKERS

Блокеров завершения M2 нет. Внешние MAX/Railway credentials для этой стадии не нужны.

## NEXT

**Остановиться. Ждать команды «Продолжай M3».**
Нет waitlist service, offer selection, accept offer, row locking, MAX integration или frontend.
Commit, push, deployment не выполнялись.

## REASONING

Схема защищает устойчивые локальные и ссылочные ограничения обычными PostgreSQL
механизмами. Исторические cancellation/LEFT не мешают новой записи, а составные FK
исключают незаметное смешение user/session/tenant. Межстрочные бизнес-правила явно
оставлены одному будущему transaction layer вместо ненадёжных CHECK/triggers.
