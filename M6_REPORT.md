# MILESTONE REPORT — M6

Дата2026-09-16. **DONE — transactional outbox, background worker, retries, offer expiration.**
M7 не начат.

## DONE

- Сохранён transactional outbox: domain mutation, audit, receipt и domain notification
  коммитятся вместе. Ошибка MAX не откатывает корректно сохранённую booking.
- Добавлен отдельный worker process с независимыми inbox/delivery/expiration loops,
  bounded batches, graceful stop и safe heartbeat/error events.
- PostgreSQL claim через FOR UPDATE SKIP LOCKED, lease, UUID fencing token, reclaim,
  finite attempt budget. Несколько worker instances используют общий протокол и rate gate.
- HTTP policy: timeout/connection/429/5xx retry; остальные4xx permanent; exponential
  equal jitter, max8 attempts. Retry-After не предполагается без documented guarantee.
- Expiration вызывает существующий domain service: ACTIVE→EXPIRED, освобождение reservation,
  предложение следующему FIFO участнику и outbox в одной transaction под session lock.
- Закрыт M5 разрыв: inbox domain effect + reply outbox + fenced DONE атомарны. Ответы MAX
  отправляются после commit и перечитывают актуальный backend status.
- **236 PASS**, включая38 новых M6 cases; настоящий PostgreSQL, реальные конкурентные
  transactions и kill/restart отдельного OS process. Redis/Celery не добавлены.

## FILES

| Основные файлы относительно корня проекта | Назначение |
|---|---|
| `backend/src/mesto_est/messaging/queue.py` | Claim, lease, fencing, progress при exhaustion |
| `messaging/{worker,processor,retry,rate_limit}.py` в том же source root | Inbox UoW, delivery, expiration, retry, общий rate gate |
| `backend/src/mesto_est/worker.py` | Отдельный executable worker, flags/shutdown |
| `backend/src/mesto_est/participation/service.py` | Прежнее execute body вынесено в caller-owned execute_in(tx); business rules сохранены |
| `backend/src/mesto_est/integrations/max/{bot,cli}.py` | Prepare без сети; ручной CLI использует M6 claims |
| `backend/src/mesto_est/messaging/models.py` | Reply payload и technical rate gate |
| `backend/migrations/versions/0003_worker_delivery.py` | JSONB object CHECK и singleton table; reversible migration |
| `backend/src/mesto_est/{settings,logging}.py`, `.env.example` | WORKER settings, budget validation, safe events |
| `backend/tests/integration/test_{outbox_worker,inbox_worker,worker_restart}.py` |29 новых real-PG cases |
| `backend/tests/integration/worker_process_probe.py` | Реальный дочерний процесс + локальный fake MAX |
| `backend/tests/max/test_worker_policy.py` |9 policy/timeout/loop tests |
| Schema/CLI regression tests M1/M2/M5 | Актуальные table counts и CLI dispatch contract |
| `ARCHITECTURE.md` §20, `SCHEMA.md`, `IMPLEMENTATION_PLAN.md`, `README.md`, `MAX_INTEGRATION_MATRIX.md` | Фактическая architecture и scope |
| `docs/M6_{DESIGN,WORKER}.md`, `docs/verification/m6-results.json` | Design checklist, runbook, результаты |

M5 `OneShotAdapter` сохранён только для legacy tests и явно помечен неподдерживаемым на
рабочей очереди. Ни worker, ни поддерживаемый CLI его не запускают.

## VERIFICATION

Среда: Python3.12.0, PostgreSQL17.11, disposable DB `mesto_m6_test`, localhost:5432.
Тесты запускались последовательно, не одновременно на общей очищаемой DB.
Все команды ниже — PowerShell из `outputs/mesto-est/backend`, если не указано иное.

Фактически выполненная настройка test URL без вывода credential:

```powershell
$env:TEST_DATABASE_URL=[IO.File]::ReadAllText((Resolve-Path '..\..\..\work\m6\db-url.txt'))
$env:DATABASE_URL=$env:TEST_DATABASE_URL
```

| Точная команда | Фактический результат |
|---|---|
| `& '.venv\Scripts\python.exe' -m pytest -q --tb=short --junitxml=../../../work/m6/full-suite.xml` | **PASS —236 passed in84.86s**, exit0 |
| `& '.venv\Scripts\python.exe' -m ruff check .` | PASS — All checks passed |
| `& '.venv\Scripts\python.exe' -m ruff format --check .` | PASS —81 files already formatted |
| `& '.venv\Scripts\python.exe' -m alembic current` | PASS —0003_worker (head) |
| `& '.venv\Scripts\python.exe' -m alembic check` | PASS —No new upgrade operations detected |
| `& '.venv\Scripts\python.exe' -m pip check` | PASS —No broken requirements found |
| `& '.venv\Scripts\python.exe' -m mesto_est.worker --expiration-only --once` | PASS —process start/stop, exit0, без MAX credentials |
| `& '.venv\Scripts\python.exe' -m pytest tests/integration/test_outbox_worker.py::test_worker_payload_and_rate_gate_constraints_really_exist tests/integration/test_migrations.py -q --tb=short` | PASS —2 tests; actual CHECK violations, two clean downgrade/upgrade cycles |
| `& '.venv\Scripts\python.exe' -m pytest tests/integration/test_outbox_worker.py tests/integration/test_inbox_worker.py tests/integration/test_worker_restart.py -q --tb=short` | Промежуточный PASS —27 cases in17.16s; последующие дополнительные cases входят в финальные236 |

Из корня workspace:

```powershell
& 'outputs/mesto-est/backend/.venv/Scripts/python.exe' work/m6/verify_files.py
```

PASS:236 tests/0 failures,38 M6 cases; SHA256 подтверждает неизменность domain models,
allocation, queries, states, transaction retry, requirements.lock и pyproject.toml.
Service изменён только для caller-owned transaction interface; его правила покрыты
полным M3/M4 regression suite. Git commits отсутствуют, файлы исходно untracked;
изменения сверены по baseline hashes, не по вымышленному git diff.

### TDD и исправленные failures

| Команда / проверка | RED | Исправление / финальный результат |
|---|---|---|
| `python -m pytest tests/integration/test_outbox_worker.py -q --tb=short` |15 FAIL,1 PASS до Worker/QueueStore |16 PASS после реализации; финальные дополнительные тесты PASS |
| `python -m pytest tests/integration/test_inbox_worker.py -q --tb=short` |5 FAIL до inbox UoW/rate gate |Все PASS в полном suite |
| `python -m pytest tests/max/test_worker_policy.py -q --tb=short` |2 FAIL,7 PASS: нет loop/budget validation |9 PASS |
| `python -m pytest tests/integration/test_outbox_worker.py::test_exhausted_claim_counts_as_progress_and_batch_reaches_healthy_row -q --tb=short` |FAIL: healthy row оставалась PENDING после exhausted item |Exhausted sentinel считает cleanup progress; PASS |
| Первичный full regression |2 FAIL,233 PASS: ожидаемое число schema tables устарело |Ожидания обновлены на15 application tables |
| Actual M6 constraint/migration tests |2 FAIL: doubled CHECK name и ненужная singleton sequence |op.f(), autoincrement=False;2 PASS и full236 PASS |

Эти pytest-команды запускались через `& '.venv\Scripts\python.exe' -m ...`.
Ruff первоначально выявлял formatting/import errors; они исправлены, финальные checks PASS.
Первые setup attempts использовали старый порт55439 и завершились connection refusal;
новый test URL приведён к фактически запущенному cluster port5432 до валидных RED/GREEN тестов.
Это не скрывается и не считается продуктовой concurrency проверкой.

### CONCURRENCY / RECOVERY PROOFS

| Начальное состояние → операции | Ожидание | Test | Actual |
|---|---|---|---|
| Один due outbox; row lock / два независимых claims | SKIP LOCKED не ждёт, claim получает один worker | `test_two_workers_claim_different_rows_and_skip_locked` | PASS |
| Worker1 внутри network send; worker2 claim | Второй не отправляет; DB lock не удерживается на сети | `test_inflight_delivery_excludes_second_worker_without_holding_db_lock` | PASS |
| Lease истёк; новый claim; старый completion | Новый token, old finish отклонён, current finish сохраняется | `test_crash_after_claim_reclaimed_and_stale_token_cannot_finish` | PASS |
| Успешный send, crash до SENT, reclaim | Возможны2 messages; одна booking; те же button command keys | `test_crash_after_send_duplicates_message_but_not_business` | PASS |
| Два workers видят один due ACTIVE offer и WAITING successor | Один EXPIRED event, одно следующее ACTIVE offer | `test_expiration_creates_next_fifo_offer_and_notifications_once` | PASS |
| Expiration держит session lock; accept действительно ждёт по pg_blocking_pids | Истёкший offer не принят, booking не создана | `test_worker_expiration_races_accept_on_real_session_lock` | PASS |
| Два inbox updates с одним command key обрабатываются параллельно | Одна booking/receipt/domain notification | `test_concurrent_duplicate_inbox_commands_have_one_business_effect` | PASS |
| Domain выполнен, final inbox fence отвергнут | Rollback booking/receipt/domain+reply outbox; inbox не DONE | `test_failed_final_fence_rolls_back_domain_and_reply` | PASS |
| Реальный process killed после claim / после send; новый OS process | Persisted lease reclaim;1/2 sends соответственно; одна booking | `test_killed_worker_process_recovers_lease_without_duplicate_business` (2 cases) | PASS |
| Два limiter instances одновременно после открытия gate | Одно admission разрешение | `test_shared_postgres_rate_gate_across_instances` | PASS |

Состояние проверяется отдельными DB reads, а не только HTTP-кодом. В process restart tests
срок сохранённого lease переводится в прошлое SQL, чтобы не ждать60s; kill/restart и PostgreSQL
реальные. MAX sender локальный fake: физическая сеть MAX не выдаётся за протестированную.
Все прежние M4 race tests также входят в236 PASS.

Независимый read-only review выявил batch starvation при exhausted item; дефект воспроизведён
до исправления. После фикса reviewer подтвердил устранение; unresolved critical/important нет.

**REAL MAX SMOKE TEST: NOT RUN.** Token отсутствует. Live requests/subscription/deployment
не выполнялись. HTTP policy проверена MockTransport; business/delivery state — real PostgreSQL.

## RISKS

- At-least-once attempts с конечным budget: успешная доставка не гарантирована, после8 claims
  возможен FAILED. Повтор network message после unknown send outcome допустим.
- Fencing защищает DB completion, но не отменяет внешний HTTP старого владельца. PostgreSQL
  и MAX не имеют общей transaction. Дубликат сообщения не означает повтор booking mutation.
- Rate gate ограничивает admission между workers одного bot/DB; scheduler/network могут
  сдвинуть фактическое время запроса.429 остаётся частью policy.
- Tick1s — номинальный интервал; большой backlog/DB outage задерживает expiration/delivery.
- Необходимы реальные MAX credentials/public ingress/TLS smoke перед live demo. M6 не deploy.
- FAILED/lease lag диагностируются через DB metadata и safe logs; operational dashboards не добавлялись.

## DECISIONS

- Использована PostgreSQL очередь, без Redis/Celery и SERIALIZABLE.
- Существующая reservation model C+ACTIVE и FIFO не менялись; expiration не копирует allocator.
- execute_in(tx) закрывает M5 atomic inbox gap, не переносит business rules в handlers/worker.
- Reply payload + общий rate gate — техническое schema extension с migration0003.
- Default timeout10s, общий delivery budget20s, lease60s, max8 claims, jitter/cap300s.
- Обычные4xx permanent; callback fallback DM — отдельный UX path, не слепой retry того же POST.
- В текущей документации MAX не найден Retry-After contract; заголовок не используется.
- В рамках уточнённого M6 реализован offer expiration; дополнительные reminders/session
  completion из первоначального M0 checklist отложены. M7 не реализован.

## BLOCKERS

Для запрошенного M6 — **нет**. Отсутствие token ограничивает только live MAX smoke.

## NEXT

M7 — MAX mini-app/authentication по утверждённому плану, только после новой команды.
Остановился. Жду **«Продолжай M7»**.

## REASONING

**Рекомендую High** — M7 включает проверку подписи initData, identity и авторизацию.
