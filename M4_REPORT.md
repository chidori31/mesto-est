# MILESTONE REPORT — M4

Дата: 2026-09-16. Scope: transaction correctness, concurrency, race conditions,
idempotency hardening. PostgreSQL 17.11, Python 3.12.0, disposable `mesto_m4_test`.

## DONE

**M4 DONE.** Выполнен technical review всех mutations и adversarial review после исправления.
Матрица boundary/lock/order/constraint/idempotency/races находится в ARCHITECTURE §18.
Обнаружены и через TDD исправлены два дефекта M3:

- Одновременное использование одного actor/command key в разных session возвращало
  IntegrityError. Теперь проигравшая transaction целиком откатывается, повтор читает
  receipt победителя и возвращает `IDEMPOTENCY_CONFLICT`.
- Реальный PostgreSQL deadlock прекращал команду. Добавлены максимум 3 попытки всей
  transaction для 40P01/40001 и конкретной receipt collision; backoff после rollback.

В существующем session locking не потребовалось изменений: 39 сценариев реальной
конкуренции подтверждают допустимые outcomes. Добавлены ещё 11 проверок receipt/retry/
lost response. Финальный suite: **144 PASS**, в том числе **50 новых M4 cases**.

Product scope не расширен. M5 не начат; MAX integration, worker, frontend и check-in
use cases не добавлены. Migrations, schema и dependency lock сохранены.
AGENTS.md в проекте и применимых родительских каталогах не найден; изучены architecture,
implementation plan, M3 service/queries/allocation/auth, models, migrations и tests.

## FILES

| Файл | Изменение |
|---|---|
| `backend/src/mesto_est/participation/transactions.py` | Новый узкий retry wrapper для известного полного abort |
| `backend/src/mesto_est/participation/service.py` | Wrapper на execute/expire_offers/complete_session; актуальное описание |
| `backend/tests/integration/concurrency/race_helpers.py` | Независимые PostgreSQL PID, Events, pg_blocking_pids, cleanup tasks |
| `backend/tests/integration/concurrency/test_serialized_races.py` | 39 cases: допустимые порядки и adversarial inputs |
| `backend/tests/integration/test_transaction_retry.py` | 11 cases: receipt collision, настоящий deadlock, retry bounds, maintenance, lost response |
| `ARCHITECTURE.md` | §6 уточнён, §18: review matrix, locking, capacity, idempotency, deadlocks |
| `DOMAIN_API.md`, `README.md` | Текущий M4 contract, retry/error semantics, условия PostgreSQL tests |
| `IMPLEMENTATION_PLAN.md` | Фактические M4 paths/checklist, без начала M5 |
| `docs/verification/m4-results.json` | Машиночитаемые результаты, индивидуальные M4 case outcomes |
| `M4_REPORT.md` | Этот отчёт с картой proofs |

## VERIFICATION

Команды выполнялись из `outputs/mesto-est/backend` (PowerShell).
URL/пароль не включены в отчёт. Подготовка окружения перед DB suite:

```powershell
$env:TEST_DATABASE_URL=[IO.File]::ReadAllText((Resolve-Path '..\..\..\work\m4\db-url.txt'))
$env:DATABASE_URL=$env:TEST_DATABASE_URL
```

| Реально выполненная команда | Результат |
|---|---|
| `& '.venv\Scripts\python.exe' -m pytest tests/integration/test_transaction_retry.py -q --tb=short` до исправления | **FAIL ожидаемый RED:** 4 failed, 4 passed; receipt IntegrityError, настоящий deadlock, нет retry |
| `& '.venv\Scripts\python.exe' -m pytest tests/integration/test_transaction_retry.py -q --tb=line` после добавления maintenance/08006 tests, до исправления | **FAIL ожидаемый RED:** 6 failed, 5 passed |
| `& '.venv\Scripts\python.exe' -m pytest tests/integration/test_transaction_retry.py -q --tb=short` после исправления | **PASS:** 11 passed in 4.22s |
| `& .venv/Scripts/python.exe -m pytest tests/integration/concurrency/test_serialized_races.py -q --tb=short` | **PASS:** первые 32 cases, 17.78s |
| `& .venv/Scripts/python.exe -m pytest tests/integration/concurrency/test_serialized_races.py -q --tb=short -k 'cancel_accepted or same_user_book or corrupt_overreserved'` | **PASS:** дополнительные 7 cases, 32 deselected, 3.82s |
| `& '.venv\Scripts\python.exe' -m pytest -q --tb=short --junitxml=../../../work/m4/full-suite.xml` | **PASS:** финальные 144 passed in 48.58s; все 39+11 M4 cases включены |
| `& '.venv\Scripts\python.exe' -m ruff check .` | **PASS:** All checks passed! |
| `& '.venv\Scripts\python.exe' -m ruff format --check .` | **PASS:** 51 files already formatted |
| `& '.venv\Scripts\python.exe' -m alembic check` | **PASS:** No new upgrade operations detected. |
| `& '.venv\Scripts\python.exe' -m alembic current` | **PASS:** 0002_domain (head) |

Полные root pytest выводы дополнительно сохранялись через `2>&1 | Tee-Object -FilePath`
в `work/m4/{red-retries,red-retries-full,green-retries,full-suite}.txt`, затем `exit $LASTEXITCODE`.
XML результата разобран в публичный JSON без credentials.

Существующий M2 migration-roundtrip и весь M3 regression входят в 144 PASS. Новые schema
changes не потребовались. Сверка baseline hashes и проверка отсутствия локальных DB
credentials в Git-visible файлах выполнены скриптом `work/m4/final_evidence.py`;
команда из рабочего корня: `& 'outputs\mesto-est\backend\.venv\Scripts\python.exe' work/m4/final_evidence.py`.

Environment note: первый обычный `pg_ctl ... start` **FAIL** из-за Windows sandbox
restricted-token error 87; запуск той же тестовой БД с разрешённой escalation **PASS**.
Это не ошибка backend. Docker не используется для доказательства M4.
После всех проверок локальный test PostgreSQL штатно остановлен:
`& 'work\m1\pg\pgsql\bin\pg_ctl.exe' -D work\m1\pgdata -m fast -w stop`
из рабочего корня — **PASS** с разрешённой escalation (обычный sandbox stop: FAIL,
Operation not permitted). Пользовательские БД не затрагивались.

## CONCURRENCY PROOFS

**Метод:** два независимых AsyncSession/transaction, разные PostgreSQL backend PID.
Первый удерживает EventSession row lock; второй запущен и действительно заблокирован —
это проверяет третье соединение через `pg_blocking_pids`. Только после наблюдения lock wait
первый отпускается. Никаких случайных sleep для выбора победителя. Для receipt collision
Barrier гарантирует два absent-receipt reads до writes; для deadlock Barrier создаёт
реальный обратный цикл row locks. После завершения перечитываются persisted rows.

Обозначения: K=capacity; C=CONFIRMED bookings; A=ACTIVE offers. `C+A<=K` проверяется
в каждой нормальной fixture, вместе со связностью статусов, owner/session, unique
booking/source-offer и несовместимостью confirmed booking/active entry.
Параметризованные строки ниже включают все указанные варианты в итоговом suite.
Имена относятся к `test_serialized_races.py`, если не указан префикс **retry**.

| Initial state | Concurrent operations | Expected final outcome | Test name | Actual result |
|---|---|---|---|---|
| K=1, A=1, owner B | Два accept одного offer; одинаковый/разный key | Одна CONFIRMED booking, один accepted/confirmed effect, одинаковый booking ID | `test_simultaneous_same_offer_accept_creates_one_booking` | **PASS ×2** |
| K=2, A=2 разных owners | Два accept разных offers | C=2, A=0, две корректные bookings | `test_simultaneous_distinct_offers_accept_capacity_two` | **PASS** |
| K=1, C=A=0 | Два пользователя book | Одна booking; второй NO_CAPACITY | `test_two_users_compete_for_one_unreserved_place` | **PASS** |
| K=2, C=1, A=1, ещё один WAITING | Cancel booking / accept offer, оба порядка | C=1, A=1 следующему FIFO; сумма 2 | `test_cancel_booking_vs_accept_offer` | **PASS ×2** |
| Один ACCEPTED offer с booking | Cancel этой booking / повтор accept, оба порядка и оба типа key | Единственная историческая booking CANCELLED, не воскрешается | `test_cancel_accepted_booking_vs_accept_replay_never_resurrects` | **PASS ×4** |
| A=1; deadline уже прошёл либо ещё нет | Expire / accept, оба порядка | Due→EXPIRED без booking; valid→ACCEPTED, worker не отменяет | `test_expiration_vs_accept` | **PASS ×4** |
| Valid ACTIVE; EventSession lock занят | Accept ждёт, DB clock проходит expires_at, lock освобождается | OFFER_EXPIRED, нет source booking | `test_accept_uses_database_clock_after_waiting_for_session_lock` | **PASS** |
| K=1, C=1, двое WAITING | Два cancel одной booking, одинаковый/разный key | Одно освобождение, один offer первому; один cancel audit/outbox | `test_two_cancellations_of_same_booking_allocate_once` | **PASS ×2** |
| K=2, C=2, двое WAITING | Cancel разных bookings | C=0, A=2 разным FIFO entries | `test_two_distinct_booking_cancellations_fill_two_places` | **PASS** |
| Одна свободная capacity и двое WAITING | Два allocator/expire_offers | Ровно один ACTIVE offer первому, один offer_created effect | `test_concurrent_offer_creation_allocates_single_reservation` | **PASS** |
| K=1 занят | Один user join дважды, одинаковый/разный key | Одна WAITING entry, один joined event | `test_concurrent_duplicate_join_has_one_active_entry` | **PASS ×2** |
| K=1 занят | Два разных join под конкурирующими locks, затем cancel | Первый по lock/queue order получает offer | `test_concurrent_join_preserves_commit_lock_order_fifo` | **PASS** |
| K=1 свободен | Два разных join | Одна OFFERED и одна WAITING; один offer | `test_concurrent_joins_to_free_place_create_one_offer` | **PASS** |
| K=1 занят, B/C WAITING | Leave B / cancel booking, оба порядка | ACTIVE только C; B LEFT | `test_waiting_entry_leave_vs_booking_cancellation` | **PASS ×2** |
| Две WAITING с равным joined_at, одна free capacity | Два allocator | Выбран меньший queue_seq, ровно один offer | `test_fifo_tie_breaker_survives_concurrent_allocators` | **PASS** |
| B OFFERED, A=1 | Leave B / accept B, оба порядка | Leave первым→LEFT/CANCELLED без booking; accept первым→FULFILLED/CONFIRMED | `test_leave_offered_entry_vs_accept` | **PASS ×2** |
| A=1, session published | Coordinator cancel session / accept, оба порядка | CANCELLED session без C/A/active entries; принятая первой booking затем CANCELLED | `test_cancel_session_vs_accept` | **PASS ×2** |
| Есть free capacity и старый WAITING | Direct booking новичка / allocator, оба порядка | FIFO offer, newcomer NO_CAPACITY | `test_direct_booking_vs_allocator_preserves_waitlist_priority` | **PASS ×2** |
| Offer owner B | Accept чужим user / accept B, оба порядка | Чужой NOT_FOUND; booking только B | `test_wrong_user_cannot_accept_racing_with_owner` | **PASS ×2** |
| ACTIVE offer | Decline / accept, оба порядка | Ровно один terminal outcome; проигравший OFFER_NOT_ACTIVE | `test_decline_vs_accept_has_one_terminal_outcome` | **PASS ×2** |
| K=1 свободен | Один user book / join, оба порядка | Book первым→booking без entry; join первым→offer, book WAITLIST_ACTIVE | `test_same_user_book_vs_join_keeps_participation_compatible` | **PASS ×2** |
| **Повреждённая fixture:** K=1, A=2 через raw SQL | Два accept разных offers | Оба INVARIANT_VIOLATION, ноль новых booking/effects; corruption не «чинится» скрыто | `test_corrupt_overreserved_fixture_fails_closed_for_two_accepts` | **PASS** |
| Два разных занятия, receipt отсутствует | Один actor/key, book обеих session после Barrier | Только один commit; проигравший conflict, без booking/audit/outbox | **retry:** `test_cross_session_receipt_collision_returns_conflict_and_rolls_back_loser` | **PASS** |
| Два занятия, сначала domain writes | Test-only inverse locks создают цикл двух transactions | Реальный 40P01; один retry; две команды, ровно два effect sets | **retry:** `test_real_postgres_deadlock_retries_whole_transaction` | **PASS** |
| Accept совершил настоящий commit | Ответ потерян, caller повторяет тот же command | Тот же booking ID, без новых effects; после cancel replay=CANCELLED | **retry:** `test_network_loss_after_accept_commit_replays_current_booking` | **PASS** |

Последняя строка проверяет **управляемую потерю ответа после реального commit**, а не
физический разрыв TCP. Это проверка idempotency при неизвестном caller результате,
не две перекрывающиеся transactions.

Дополнительно **PASS ×6**: `test_retry_is_bounded_and_does_not_retry_unrelated_database_errors`
использует PostgreSQL RAISE после flushed writes. 40P01/40001 — 3 попытки всего;
55P03/23514/неизвестный 23505/08006 — одна. Все attempted effects откатываются.
**PASS ×2**: `test_maintenance_retries_aborted_transaction` — expire/complete после injected
40001 повторяются и завершаются корректно. Injection 40001 не называется естественным
serialization failure при READ COMMITTED; injection 08006 не является разрывом TCP.

## RISKS

- Capacity и cross-table state coupling защищены общим service lock. Произвольный SQL
  владельца БД может нарушить их; DB CHECK для межстрочной capacity не заявлен.
- Будущие writers обязаны соблюдать parent-first protocol. Multi-session operations,
  membership administration и M8 check-in потребуют своих tests при добавлении.
- Тесты доказывают указанные schedules на PostgreSQL 17.11; это не нагрузочный benchmark
  и не доказательство невозможности любого deadlock с внешним DDL/SQL.
- При исчерпании retries/timeout caller получает безопасный отказ. Неизвестный commit
  требует повторного запроса с тем же key; неизвестный outcome не трактуется как успех.

## DECISIONS

- READ COMMITTED + EventSession FOR UPDATE сохранены; Redis/distributed locks/SERIALIZABLE
  не добавлены. Нет необходимости усложнять установленный session boundary.
- Единственная модель: **C+A<=K**, где все ACTIVE резервируют capacity до terminal transition.
- Retry узкий, после rollback и session close; 3 попытки всего. 23505 проверяется по
  структурированному имени constraint, а не тексту SQL/ошибки.
- Отдельный тестовый service subclass управляет schedules; production hooks не добавлены.
- Размещение `tests/integration/concurrency/` переиспользует disposable world fixture M3.
  Это уточнение предложенного дерева M0, не изменение архитектуры продукта.

## BLOCKERS

Нет blockers для M4. Для этих проверок MAX credentials не нужны.

## NEXT

M5 — MAX bot integration по утверждённому плану, только после команды пользователя.
Работы M5 не начаты.

## REASONING

**Рекомендую High:** в M5 нужно внимательно проверить текущие MAX contracts и безопасную
связь transport identity с уже проверенными domain commands.

Остановлено. Ожидается **«Продолжай M5»**.
