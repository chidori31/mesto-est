# «Место есть» — Implementation Plan M1–M14

**Дата исходного design:** 2026-09-16. План создан как documentation artifact M0.

Исходный план создан на M0; списки ниже сохраняют план и исторические milestone notes.
Текущий статус: реализован MVP M1–M13; выполнен локальный финальный аудит M14.
Свежие результаты — FINAL_TECHNICAL_REPORT.md и FINAL_REQUIREMENTS_MATRIX.md.
Live MAX/HTTPS отсутствует по подтверждению пользователя: NOT VERIFIED — LIVE ENVIRONMENT REQUIRED.
Создание нового deployment без отдельной команды не разрешено. Старые checklist отметки и proposed paths ниже не заменяют текущий код/архитектуру.

**Goal:** воспроизводимый путь в MAX: waitlist → cancellation → offer → accept → confirmed booking → pass → check-in, с безопасной конкуренцией и demo за 60–90 секунд.

**Architecture:** modular monolith; FastAPI + PostgreSQL; общий domain layer; durable inbox/outbox; отдельный worker; React mini-app static bundle. Основание: [ARCHITECTURE.md](ARCHITECTURE.md), [MAX matrix](MAX_INTEGRATION_MATRIX.md), [PDF traceability](REQUIREMENTS_TRACEABILITY.md).

**Tech stack:** Python 3.12+, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, PostgreSQL, httpx; React/TypeScript/Vite; Docker/Compose, GitHub Actions, pytest, ruff, ESLint. Версии выбрать совместимые и зафиксировать в M1/M7, не объявлять непроверенные версии совместимыми на M0.

## Правила выполнения

- Только после явной команды пользователя `Продолжай M<N>`. Этот план **не разрешает** реализацию, commit, push, PR или deployment.
- Каждый milestone заканчивается relevant verification, MILESTONE REPORT и остановкой. Не объединять M1–M14 в один запуск.
- При реализации применять Superpowers planning/TDD/debugging/verification; последовательное выполнение здесь достаточно. Делегирование не требуется этим планом.
- Для domain logic: failing test → minimal implementation → refactor → relevant checks. Сначала показать реальный failing result, затем реальный passing result.
- Перечисленные далее команды — **будущие проверки, NOT RUN на M0**. Папки/функции/тесты в них создаются только указанным milestone. Это целевые команды; после фактического выбора package runner пути уточняются согласованно в docs.
- Команды backend выполнять из `backend/` в подготовленном Python environment; frontend — из `frontend/`; Docker — из repository root. PostgreSQL test URL задавать через защищённое окружение, не печатать значение. `pytest` работает с установленным backend package, не с фиктивным PYTHONPATH.
- На M1–M10 для DB tests использовать установленный PostgreSQL или доступный контейнер, не ждать M11. Минимальный запуск тестовой БД — prerequisite, а не разработка всей Docker infrastructure заранее.
- Нельзя объявлять integration PASS по mocked ответам, а concurrency PASS по SQLite. В отчёте разделять unit/integration/live.

## Общие interfaces и зависимость milestones

Порядок: `M0 → M1 → M2 → M3 → M4 → M5 → M6 → M7 → M8 → M9 → M10 → M11 → M12 → M13 → M14`.

Domain input: server-derived `Actor(user_id)` и immutable session/booking/entry/offer IDs; coordinator role берётся из БД. Command context: command_id, request_hash, correlation_id. Возврат: resource id + current domain status + outcome enum. Транспорт преобразует outcome в HTTP/text, а не исключением откатывает committed expiration.

| Producer | Interface | Consumer |
|---|---|---|
| M1 | settings, db session factory/UoW, health/ready | M2+ |
| M2 | entities/enums/constraints, command/outbox/inbox records | M3+ |
| M3 | book_session, join_waitlist, leave_waitlist, cancel_booking, accept_offer, decline_offer, expire_offers, cancel_session, complete_session | M4/M5/M6/M9 |
| M4 | проверенный transaction protocol и concurrency fixture | все последующие mutations |
| M5 | MAX REST client, webhook ingress, actor mapper, bot renderer; process_inbox_once / deliver_outbox_once для контролируемой проверки | M6 |
| M6 | durable worker lifecycle, lease/retry, expiration/reminders | M7–M14 |
| M7 | verified initData dependency, own bookings API, mini-app shell/Bridge wrapper | M8/M9 |
| M8 | issue_pass внутри booking transaction; get_pass; check_in | M9/M14 |
| M9 | coordinator routes/UI/organization permissions | M10+ |

`process_inbox_once` и `deliver_outbox_once` в M5 — минимальный исполняемый адаптер для проверки интеграции, без scheduler/retry daemon M6. Их финальная семантика leases появляется M6. Domain services M3 уже пишут outbox атомарно; M6 добавляет доставку, не исправляет заранее известную transaction дыру. Модели Pass/CheckIn M2 ещё не означают реализацию pass flow.

## M1 — Backend skeleton + DB + migrations

**Цель:** запускаемый пустой backend и управляемое подключение PostgreSQL.

**Зависимость:** M0; доступ к PostgreSQL, Python 3.12+. Bot token не нужен.

**Ожидаемые файлы:** `backend/pyproject.toml`, `backend/requirements.lock`, `backend/src/mesto_est/{main,settings,db}.py`, `backend/alembic.ini`, `backend/migrations/env.py`, пустая baseline revision, `.gitignore`, `.env.example`; `backend/tests/integration/test_bootstrap.py`.

- [ ] Зафиксировать зависимости и настройки DATABASE_URL; отсутствующий обязательный параметр даёт понятную ошибку без печати URL.
- [ ] Подключить session factory и Alembic baseline; никаких domain tables заранее.
- [ ] GET /health=200; /ready=200 только при доступной БД и ожидаемой revision; иначе 503.
- [ ] Проверить создание чистой test DB и повторный upgrade. Реальные .env secrets не добавлять в Git.

**Acceptance criteria:** backend запускается; metadata/migration baseline согласованы; readiness различает process и database; package import/lint исправны.

**Relevant verification:** `python -m ruff check .`; `python -m ruff format --check .`; `alembic upgrade head`; `alembic current`; `python -m pytest tests/integration/test_bootstrap.py -q`. Проверить DB unavailable ветку на тестовом connection target.

**Риски:** драйвер/SQLAlchemy URL mismatch, environment leakage, migrations на неверную БД. Guard test DB name и отдельные credentials. **Не входит:** domain, bot, frontend, production Docker/deploy.

## M2 — Domain model + state machines

**Цель:** schema, ограничивающая невозможные отношения, и явные переходы.

**Зависимость:** M1, I01–I17 и state machines ARCHITECTURE.

**Файлы:** `organizations/models.py`, `participation/{models,states}.py`, `checkin/models.py`, `messaging/models.py`, `audit.py`, schema migration; `tests/integration/test_constraints.py`, `tests/unit/test_states.py`.

- [ ] Тестами закрепить enum values и разрешённые/запрещённые переходы.
- [ ] Добавить минимальные entities, composite FK для tenant/offer ownership, partial unique bookings/waitlist, unique source_offer/pass/check-in/outbox keys/receipt.
- [ ] Добавить индексы FIFO, due offer, due outbox/inbox; DB CHECK capacity>0 и ends_at>starts_at.
- [ ] Проверить миграцию вверх/вниз на **одноразовой test DB**, затем чистый upgrade; не делать downgrade пользовательской БД.

**Acceptance:** повтор CONFIRMED/active entry/CheckIn запрещён БД; historical CANCELLED/LEFT могут сосуществовать; invalid cross-session offer отклонён; все состояния соответствуют документу. Межстрочная capacity ещё не считается доказанной constraints.

**Verification:** `python -m pytest tests/unit/test_states.py tests/integration/test_constraints.py -q`; `alembic upgrade head`; `alembic check`; backend ruff.

**Риски:** partial index predicate mismatch, ошибочные nullable unique, циклические FK. **Не входит:** работающие booking/pass services, bot, UI.

## M3 — Booking / waitlist / offer business logic

**Цель:** domain scenario работает через service API на PostgreSQL, атомарно с audit/outbox.

**Зависимость:** M2. Начальная lock strategy внедряется сразу; M4 доказывает её конкурентными тестами.

**Файлы:** `participation/{service,allocation,queries}.py`, `auth/permissions.py`, `api.py` (минимальный transport при необходимости, не публичный auth bypass), `tests/integration/test_participation.py`, `test_idempotency.py`, `test_session_lifecycle.py`.

- [ ] TDD join/duplicate join/FIFO/direct booking/cancel/offer accept/decline/expire/leave.
- [ ] Реализовать T1–T4 под EventSession lock; expired transitions сохраняются даже при domain conflict response.
- [ ] CommandReceipt с payload conflict и immutable resource targets; accepted replay после отмены возвращает cancelled booking.
- [ ] Cancel session/complete session domain, tenant permission checks, audit events и transactional outbox. Это необходимо для проверки гонок M4; coordinator UI остаётся M9.
- [ ] Проверить boundary now==expires_at, starts_at cutoff, waitlist_disabled, late worker, повторный join в хвосте.

**Acceptance:** I01–I09/I11–I13/I15–I17 в последовательных tests; seed A cancel приводит к ACTIVE offer B; accept даёт одну booking и FULFILLED entry. Pass не выдаётся до M8; отсутствие pass сейчас явно отражено в demo status.

**Verification:** `python -m pytest tests/integration/test_participation.py tests/integration/test_idempotency.py tests/integration/test_session_lifecycle.py -q`; backend ruff. Проверять rows после commit, а не только return values.

**Риски:** пропущенный direct booking writer, ошибочный rollback при expiration, старый callback отменяет новую entry. **Не входит:** runtime worker/MAX/mini-app.

## M4 — Transactions + concurrency correctness

**Цель:** доказать capacity/FIFO/idempotency при независимых соединениях.

**Зависимость:** M3; PostgreSQL, не SQLite.

**Фактические файлы:** `participation/{service,transactions}.py`,
`tests/integration/concurrency/{race_helpers,test_serialized_races}.py`,
`tests/integration/test_transaction_retry.py`. Существующий session lock/db.py/allocation.py
сохранены; tests размещены внутри integration для переиспользования world fixture M3.

- [x] Fixture barriers на независимых sessions/connections, явный контроль момента lock acquisition и pg_blocking_pids.
- [x] Два accept одного offer; K=1 конфликтные попытки; K>1 разные legitimate offers; одновременно cancel разных/одинаковых bookings.
- [x] Expire-vs-accept до/после границы; запрос, ждавший lock за пределами expires_at; cancel-session-vs-accept; cancel-booking-vs-retry-accept.
- [x] Direct-booking-vs-allocate; join ordering ties; concurrent receipt key conflict; DB retry после настоящего deadlock; повтор command после симулированной потери ответа на реальный commit.
- [x] Проверить отсутствие network I/O под lock; не создавать schema changes ради маскировки race.

**Acceptance:** persisted C+A≤K, unique booking/source_offer, FIFO детерминирован; никаких двойных domain events; retry не воскрешает отменённую booking. Отдельно объяснить, почему constraints без session lock недостаточны.

**Verification:** финальный `python -m pytest -q --tb=short --junitxml=../../../work/m4/full-suite.xml`:
144 PASS, включая 50 новых M4 cases; Ruff и Alembic check PASS.
Точные команды, TDD RED/GREEN, schedules и ограничения: [M4_REPORT.md](M4_REPORT.md).
Concurrency subset: `tests/integration/concurrency/` и `tests/integration/test_transaction_retry.py`.

**Риски:** тесты фактически делят connection, случайные sleep не воспроизводят race, ORM cache устарел. **Не входит:** M5 MAX.

## M5 — MAX bot integration

**Цель:** реальные MAX события преобразуются в уже проверенные domain commands; исходящие сообщения соответствуют текущему API.

**Зависимость:** M4, повтор MAX-01–08/12/16, для live smoke — токен организаторов и доступный HTTPS webhook либо development polling. Полноценный deploy остаётся M14.

**Фактические файлы:** `integrations/max/{client,webhook,schemas,bot,callbacks,presentation,ports,gateway,once,cli}.py`, `messaging/inbox.py`, `participation/views.py`, `tests/max/{test_protocol,test_operations}.py`, `tests/integration/test_max_{webhook,bot}.py`. Fixtures синтетические, без реальных профилей или credentials.

- [x] HTTP contract tests: actual host, Authorization header, schema, callback user, nullable message, success=false.
- [x] Webhook secret validation и durable inbox commit before ACK; malformed/unknown updates; одинаковая доставка.
- [x] Start/event/waitlist/accept/decline/cancel/status; короткие callback payload с command IDs и русскими UX states.
- [x] Минимальные process/deliver-once adapters для smoke, без постоянного M6 scheduler; outbox только после commit.
- [ ] Выполнить живой start → callback → response через выданного бота в development окружении, если доступ предоставлен; сохранить evidence без токена.

**Acceptance:** simulated transport tests и реальные smoke выделены отдельно; identity нельзя подменить payload; повтор события не повторяет бизнес-эффект. Уточнение пользователя для M5: отсутствие token НЕ блокирует завершение code integration при соответствии официальному API и проходящих mock tests. Live criterion получает **NOT RUN**; production connectivity не считается проверенной.

**Verification:** `python -m pytest tests/max -q`; ruff; точные выполненные REST/smoke команды в отчёт без secret values. Проверка TLS trust, subscription update_types, получение event и исходящего сообщения. Не размещать webhook/секреты без разрешения текущего milestone.

**Риски:** CA chain, неверный endpoint, права выданного бота, недоступность ingress. **Не входит:** scheduler daemon/mini-app.

## M6 — Notification outbox + worker

**Цель (уточнение пользователя M6):** долговечная обработка inbox/outbox, offer expiration и delivery с recovery. Reminders/session completion из первоначального checklist отложены; текущий запрос их не включает.

**Зависимость:** M5, domain expiration M3, schema M2.

**Фактические файлы:** `messaging/{queue,processor,worker,rate_limit,retry}.py`, `worker.py`, migration `0003_worker_delivery.py`; `tests/integration/test_{outbox_worker,inbox_worker,worker_restart}.py`, subprocess probe, `tests/max/test_worker_policy.py`.

- [x] Claim/lease/fencing token, bounded batch, worker loop/shutdown, heartbeat; restart recovery.
- [x] DB transaction business + outbox; delivery вне transaction; duplicate sends допустимы, duplicate booking нет.
- [x] 8 attempts/backoff/jitter; 429/5xx/timeouts; permanent 4xx; success=false; stale offer SUPPRESSED; no Retry-After assumption.
- [x] Независимый expiration loop; атомарное EXPIRED → FIFO allocation → outbox через существующий service.
- [x] Fault injection после claim/после send/до SENT; два worker claim; реальное завершение и перезапуск отдельного процесса.
- [x] Inbox domain + reply outbox + fenced DONE атомарны; общий PostgreSQL rate gate для worker instances.

**Acceptance:** outbox переживает temporary MAX failure/restart; новые domain effects не теряются; poison item не блокирует всю очередь; stale lease completion rejected; доставка ограничена MAX rate limits при одном worker.

**Verification:** тесты `test_outbox_worker.py`, `test_inbox_worker.py`, `test_worker_restart.py`, `test_worker_policy.py`; полный regression suite, Ruff, Alembic upgrade/downgrade/check. Точные команды и результаты: [M6_REPORT.md](M6_REPORT.md).

**Риски:** неверный lease budget, starvation, late messages, желание обещать exactly-once. **Не входит:** полноценный UI.

## M7 — MAX mini-app

**Цель:** настоящий вход внутри MAX и список собственных записей с понятными состояниями.

**Зависимость:** M6; MAX-08–13/15, URL settings выданного бота для live integration.

**Файлы:** `auth/max_init_data.py`, `frontend/package.json`, lockfile, TS/Vite/ESLint config, `src/{api,bridge,App}.tsx/ts`, `pages/MyBookings.tsx`, `components/StatusMessage.tsx`; `tests/security/test_init_data.py`, `frontend/src/bridge.test.ts`, `MyBookings.test.tsx`.

- [x] Backend validation по официальному алгоритму; valid/forged/expired/future/duplicate/encoding test vectors, no frontend token.
- [x] Bridge wrapper: routing hints, platform, отсутствие API; no native storage dependency.
- [x] My bookings, loading/empty/error/expired auth/reopen states; «Данные тестовые»; plain external browser fail-closed.
- [ ] Basic responsive UI и клавиатурная навигация; реальное web MAX embedding и mobile launch smoke.
- [x] Pass/coordinator screens не делать заранее: до M8 достаточно честного статуса booking без фальшивого QR.

**Acceptance:** чужой user_id не открывает bookings; routing не даёт authority; старый initData отклонён; рабочий список в MAX mobile/web; dependency versions зафиксированы. Figma только если необходима визуальная проработка конкретного экрана.

**Verification:** `python -m pytest tests/security/test_init_data.py -q`; `npm ci`; `npm run lint`; `npm run typecheck`; `npm run test -- --run`; `npm run build`; отдельный live smoke с указанной версией клиента.

**Риски:** различия parsing, nested URL encoding, web iframe/CSP, недоступные settings. **Не входит:** pass/check-in implementation.

**M7 execution:** code/checks completed; local responsive browser fixtures verified. Real MAX mobile/web launch NOT RUN. Latest user M7 instruction permits this status; local fixtures do not establish live acceptance. Actual compact files and commands: M7_REPORT.md. No M8 work.

## M8 — Pass + check-in

**Цель:** полноценный пропуск после booking и ровно один check-in.

**Зависимость:** M7, schema M2, transaction infrastructure M4, MAX-14.

**Файлы:** `checkin/service.py`, изменение booking transaction issuance, pass routes, `frontend/src/pages/{Pass,CheckIn}.tsx`; `tests/integration/test_checkin.py`, `tests/concurrency/test_checkin.py`, `tests/security/test_pass_access.py`.

- [x] TDD pass issue в той же transaction, что booking; safe backfill только существующих тестовых confirmed bookings для переходного milestone.
- [x] QR opaque token, short code generation/unique collision, cancellation revoke; отображение QR/code без PII.
- [x] Minimal check-in endpoint + coordinator permission и экран: конкретная session, scanner try/catch + manual entry всегда.
- [x] Duplicate/check-in-vs-cancel race; wrong org/session; invalid code; ended session; early demo check-in как явная политика.

**Acceptance:** I10/I14/I17 доказаны; два параллельных check-in создают одну row; QR unavailable/permission denied/web всё равно позволяют ручной check-in; replay выдаёт «Пропуск уже использован».

**Verification:** `python -m pytest tests/integration/test_checkin.py tests/concurrency/test_checkin.py tests/security/test_pass_access.py -q`; frontend relevant tests/lint/typecheck/build; mobile QR smoke и web manual smoke отдельно.

**Риски:** reused codes, leak через logs, неправильные validity checks, несовместимость scanner. **Не входит:** полный coordinator management M9.

**M8 execution:** done for requested code scope; pass/API/UI and true PG race tests complete. Missing legacy passes use explicit owner-scoped idempotent repair instead of bulk backfill (reason in ARCHITECTURE M8). Real MAX camera/client smoke NOT RUN; local real-backend manual path and mocked Bridge browser path verified. Actual files/results: M8_REPORT.md. M9 not started.

## M9 — Coordinator flow

**Цель:** минимальный operational interface для своих занятий.

**Зависимость:** M8; domain cancel M3. Publish отсутствовал в M3 и добавлен в M9 (см. ARCHITECTURE).

**Фактические файлы:** `coordinator.py`, `organizations/membership.py`, `Coordinator.tsx`, `tests/integration/test_coordinator.py`, `test_membership_bootstrap.py`, frontend component/browser tests.

- [x] Sessions list/detail, create draft/publish/cancel, counts capacity/confirmed/waitlist/active offers.
- [x] Интегрировать check-in screen M8; safe double submit и confirmation UI только для event cancellation.
- [x] Server-side tenant authorization каждого метода; IDOR/role spoof/revoked membership tests.
- [x] Фактические счётчики из DB rows: confirmed, WAITING+OFFERED, ACTIVE, accepted/expired, CheckIn; audit сохраняет историю мутаций. Current state не восстанавливается из audit. DEMO явно маркирован.

**Acceptance:** coordinator не видит и не меняет другую org; displayed counts соответствуют DB; cancel-session закрывает зависимые состояния и outbox согласован; только нужные поля формы.

**Verification:** `python -m pytest tests/integration/test_coordinator.py tests/integration/test_membership_bootstrap.py -q`; frontend admin flow tests, lint/typecheck/build.

**Риски:** global admin по client flag, count drift, избыточный ERP scope.

## M10 — Tests hardening

**Цель:** закрыть пробелы цепочки и негативных сценариев существующего MVP.

**Зависимость:** M9. Текущая команда пользователя разрешает только tests/error-path/adversarial
hardening и запрещает новые product features. Она имеет приоритет над исходным M0 plan.

**Артефакты:** docs/M10_TEST_GAP_ANALYSIS.md; tests/integration/test_end_to_end_flow.py,
test_delivery_references.py; tests/test_http.py; frontend regression tests; M10_REPORT.md.

- [x] Сопоставить I01–I17, architecture, code и tests; AGENTS.md в проекте/предках отсутствует.
- [x] Полный HTTP/domain/transport flow с real PostgreSQL и actual MaxBotClient + HTTP stub.
- [x] Reproduce→fix: start/deeplink delivery reference, DB unavailable503, stale pass request,
  coordinator cross-org stale venues. Дополнительные credential/authorization UX regressions.
- [x] Independent adversarial review; повторная проверка исправлений.
- [x] Полная финальная regression verification:340 backend,23 component,7 browser tests PASS; M10_REPORT.md.
- **NOT RUN:** live MAX/camera E2E — соответствующая среда недоступна.
- **OUT OF CURRENT SCOPE:** новый demo.py seed/reset CLI из исходного M0 плана. Его нет в коде;
  он не добавлен из-за текущего запрета новых функций. Disposable test fixture isolation
  не выдаётся за production reset и не доказывает безопасность отсутствующего CLI.

**Acceptance:** I01–I17 сопоставлены с meaningful tests; все категории последней команды
покрыты relevant suite; без skipped/xfail, скрывающих инварианты; найденные ошибки исправлены,
known risks честно отделены. Нет arbitrary coverage threshold.

**Verification:** `python -m pytest -q --tb=short`; Ruff check/format; pip/Alembic checks;
frontend test/lint/typecheck/build и Playwright. Точные реальные результаты в M10_REPORT.md.

**Риски:** реальная MAX среда не проверена; отсутствует production demo reset; at-least-once
network duplicates допустимы; legacy FAILED notifications требуют explicit operator review.

## M11 — Docker + reproducibility

**Цель:** одна команда запуска локальных воспроизводимых компонентов.

**Зависимость:** M10; Docker Engine/Compose доступен.

**Файлы:** `backend/Dockerfile` с frontend build stage, `compose.yaml`, `.dockerignore`, `.env.example`, `scripts/verify_compose.ps1`, соответствующий README draft.

- [ ] Multi-stage build с pinned dependencies/base images; api и worker один image; PostgreSQL volume/healthcheck, migration one-shot.
- [ ] FastAPI отдаёт static frontend; Vite dev server в production не нужен.
- [ ] Compose dependencies/readiness, graceful stop, schema upgrades, понятные порты/env.
- [ ] Замер cold build после pre-pull base images: ≤300s; отдельно зафиксировать warm build и host specs.
- [ ] Restart/down/up без `-v`, проверить сохранение booking/pass/check-in/outbox. Destructive cleanup только отдельной test project volume.

**Acceptance:** `docker compose up --build` приводит к готовым api/worker/db; данные переживают restart; Docker не подменяет реальный MAX; внешние token/HTTPS условия описаны.

**Verification:** `docker compose config --quiet`; `docker compose build --pull` (замер без base image download отдельно); `docker compose up -d`; `docker compose ps`; `Invoke-RestMethod http://localhost:8000/ready`; `pwsh -File scripts/verify_compose.ps1`; `docker compose restart`; повтор persistence query; `docker compose down` без удаления volume.

**Риски:** запускаются две миграции, Node runtime увеличивает image, build>5min, secrets в build args/layers. Все конфиги без значений секретов в отчёте.

## M12 — CI + quality gates

**Цель:** GitHub Actions воспроизводит релевантные проверки проекта.

**Зависимость:** M11; GitHub repository для live CI run. Без remote workflow можно проверить локально, но не писать CI PASS.

**Файлы:** `.github/workflows/ci.yml`, license/dependency evidence, при необходимости runner scripts.

- [ ] Backend ruff + pytest с PostgreSQL service; concurrency tests не пропускаются.
- [ ] Frontend npm ci, lint, typecheck, meaningful tests, build.
- [ ] Docker build; зависимости lockfiles; secret scan и лицензии согласно PDF стр. 7.
- [ ] Минимальные workflow permissions, no production secrets в PR jobs, action versions pinned после проверки.

**Acceptance:** фактический CI run на нужной revision зелёный; failing domain test блокирует merge; не нужны real MAX token для обычного CI. Commit/push запускать лишь при отдельном явном разрешении текущего milestone.

**Verification:** те же команды, что M10/M11, workflow syntax validation и ссылка на реальный Actions run при доступности. Отдельно показать NOT RUN для remote CI, если не разрешён push.

**Риски:** PostgreSQL version drift, skipped integration suite, утечка CI secrets. **Не входит:** deploy workflow.

## M13 — README + OpenAPI + DATA-API + submission docs

**Цель:** проверяющий воспроизводит систему по материалам, привязанным к одной версии.

**Зависимость:** M12; PDF стр. 9–10; official DATA-API schema/sample и evaluator authentication protocol.

**Файлы:** `README.md`, актуальные `ARCHITECTURE.md`, `PRODUCT.md`, `DEMO.md`, `PITCH.md`, `IMPLEMENTATION_PLAN.md`, `openapi.json`, `DATA-API.yaml`, sanitized test dataset JSON, `docs/submission/` public materials, `scripts/verify_submission.py`.

- [ ] README: назначение, сценарий, компоненты, MAX split, data provenance, requirements/env/ports, one-command Docker, tests/expected results, limitations, stop/restart.
- [ ] OpenAPI 3.0/3.1 export из реального FastAPI; проверить отсутствие undocumented auth bypass.
- [ ] DATA-API по точной схеме организаторов: schema version, team/product, HTTPS base URL, checks, method/path, params/body/headers, role, expected codes/format/required fields.
- [ ] Согласовать способ API проверки с MAX auth: реальные роли A/B/coordinator, краткоживущие валидные initData или одобренный организаторами тестовый контур. Не отключать signature check ради evaluator.
- [ ] PRODUCT/PITCH: As Is/To Be, гипотезы отдельно от evidence, метрики пилота, перенос на другие организации/города и условия выделенной квоты.
- [ ] Презентация PDF: public copy без credentials; отдельный приватный служебный слайд/пакет для жюри вне Git. На M13 может быть draft адресов до M14; это явно помечено, final submission не готова до M14.
- [ ] Архив/manifest с checksum или approved commit hash. Финальная фиксация версии и рабочих адресов в M14.

**Acceptance (уточнение пользователя M13):** документация соответствует code/tests; нет объявленной Timepad/Добро.рф интеграции; синтетика маркирована; все 9 DATA-API пунктов присутствуют. Пользователь подтвердил отсутствие официальной schema/version/validator: `UNCONFIRMED` + `ORGANIZER INPUT REQUIRED` допускают завершение M13. Проверяем YAML, реальные paths/methods/auth/responses и stateful HTTP scenario локально. Official machine compatibility не заявляется; это внешний input перед финальной подачей, не blocker M13.

**Verification:** `python scripts/verify_submission.py`; OpenAPI validation, DATA-API schema validation по предоставленному validator; walkthrough README в чистом окружении; source/version cross-check; presentation PDF render review и secret scan только public tree.

**Риски:** неизвестные schema version/auth, противоречие live URLs до deploy, случайное попадание private slide в repo. Уточнить только необходимые external inputs.

## M14 — Demo hardening + deployment verification + final review

**Цель:** рабочая версия в MAX и проверяемая финальная поставка.

**Зависимость:** M13; разрешение deployment в текущей команде M14, Railway project/budget/settings, MAX bot access, A/B/coordinator identities, согласованный канал секретов и срок доступности.

**Файлы:** окончательные deployment config/runbook, `docs/verification/M14.md`, updated URLs/version в submission docs, final PDF/private packet, artifact checksum. Исходный code после submission freeze не менять без разрешённого регламентом окна.

- [ ] Проверить Railway account/region/согласованные условия; поднять api+worker+PostgreSQL, persistent storage и backups; миграции один раз.
- [ ] Public HTTPS и CA, webhook registration/secret/update_types, mini-app URL, /health и /ready; исходящий MAX send и incoming callback.
- [ ] Реальный A→B→pass→check-in в mobile MAX и web MAX; web manual code; camera denied путь.
- [ ] Не менее трёх успешных полных репетиций с reset, фиксировать время активной части; основной happy path 60–90 секунд. Expiry/failure сценарии отдельно.
- [ ] Restart api/worker/db и recovery pending outbox; duplicate accept/check-in; wrong-owner; cancel-session; expired offer; ссылка остаётся доступна для проверки.
- [ ] Final technical review I01–I17, secrets/licenses, source freshness, known limitations; данные и screenshots соответствуют финальной revision.
- [ ] Обновить итоговые addresses/hash в документах и PDF, подготовить неизменяемый архив. Передача приватных credentials/публикация — отдельное явное действие, не автоматический эффект PDF инструкции.

**Acceptance:** весь Project DoD доказан фактическими результатами; никаких NOT RUN по обязательному MAX flow, mobile/web, capacity concurrency, persistence. Fallback работает внутри MAX. Нет unresolved failures, нарушающих DoD.

**Verification:** полный relevant suite на финальной revision; `docker compose up --build` и persistence; live `GET <deployed>/health`, `/ready`; end-to-end action log с client version и timestamps; schema/checksum/secret validation; public URLs вручную проверены. Реальные команды, адреса без секретов, результаты и evidence вписать в отчёт.

**Риски:** provider/MAX outage, lost subscription, leaked demo credentials, неподдержанная камера, новый API change, превышение бюджета; не заявлять production ready вместо verified hackathon MVP.

## Покрытие инвариантов / tests

| Инварианты | Первичное доказательство | Дополнительная проверка |
|---|---|---|
| I01/I04 capacity + reservations | M3 service tests, M4 real DB races | M10 e2e, M14 live |
| I02/I03 uniqueness | M2 DB constraints | M3/M4 duplicates |
| I05 FIFO | M3 ordering | M4 ties/concurrent joins |
| I06/I07 owner/deadline | M3 domain | M4 wait-on-lock; M5 callback; M7 auth |
| I08/I09 retry | M3 receipts/resource states | M4 races; M6 worker restart |
| I10/I14 check-in/pass | M8 DB/security/races | M9 permissions, M14 scanner/fallback |
| I11/I12/I13 state consistency | M2/M3 | M4 cancel vs accept, M10 reset |
| I15 atomic outbox/audit | M3 rollback/commit tests | M6 fault injection |
| I16 all writers locked | M3 implementation review | M4/M8/M9 writer inventory |
| I17 tenant scope | M2 FK, M3 permission | M8/M9 IDOR, revocation |

## Definition of ready для следующего шага

M1 можно начать без MAX token, Figma, Railway или DATA-API schema. Нужны только явная команда **«Продолжай M1»** и доступный Python/PostgreSQL environment. Если пользователь укажет существующий repository, сначала сравнить этот design с ним; не переносить документы поверх работающего кода вслепую.
