# MILESTONE REPORT — M9

## DONE

Реализован только M9 — coordinator workflow внутри существующего MAX mini-app.

- Backend проверяет активный OrganizerMembership(COORDINATOR) на каждом запросе.
- Список собственных организаций/занятий, detail, создание черновика и публикация.
- Capacity, confirmed, WAITING+OFFERED, ACTIVE, accepted/expired offers, checked-in — из БД.
- Отмена через существующий ParticipationService с отдельным подтверждением и command key.
- Обзор записей/активной очереди без имён, MAX ID, user ID, QR и short code; pagination20.
- Переход к M8 check-in: документированный scanner при наличии, ручной код всегда.
- Операторский CLI выдачи/отзыва роли; HTTP self-service повышения прав отсутствует.
- Проверены tenant isolation, подмена org/venue, отзыв роли, повторы и конкурентные операции.
- Полная регрессия331 PASS, затем финальные20 M9 PASS после уточнения updated_at при regrant.

M10 не начат. Production deploy и live membership changes не выполнялись.

## FILES

- `backend/src/mesto_est/coordinator.py` — scoped queries, draft/create/publish, counts/participants.
- `backend/src/mesto_est/organizations/membership.py` — trusted grant/revoke CLI + audit.
- `backend/src/mesto_est/main.py` — router и безопасное сообщение ошибки времени.
- `backend/tests/integration/test_coordinator.py`, `test_membership_bootstrap.py` —20 cases.
- `frontend/src/Coordinator.tsx`, `Coordinator.test.tsx`, `App.tsx`, `api.ts`, `style.css`.
- `frontend/browser-tests/coordinator.spec.ts`, `smoke/local-coordinator.mjs`.
- `ARCHITECTURE.md`, `IMPLEMENTATION_PLAN.md`, `DOMAIN_API.md`, `README.md`, `docs/M9_DESIGN.md`.
- `docs/m9-create-{360,1280}.png`, `m9-confirm-{360,1280}.png`, `m9-live-local-confirm.png`.

Скриншоты содержат только синтетические DEMO-данные. Secrets сохранены только в private work,
не в deliverables. Миграции/зависимости не менялись: существующей схемы достаточно.
Git по-прежнему без commits; исходный проект был untracked. Commit/deploy не заявляются.

## VERIFICATION

Windows, Python3.12.0, PostgreSQL17.11, Node24.18.0/npm11.16.0, Microsoft Edge.
Основной disposable DB — `mesto_m9_test`; отдельный local smoke — `mesto_m9_smoke_test`.
DB test suites одного экземпляра запускались последовательно.

### Реальные backend команды

Рабочая директория `outputs/mesto-est/backend`:

```powershell
$env:TEST_DATABASE_URL=[IO.File]::ReadAllText((Resolve-Path '..\..\..\work\m9\db-url.txt'))
$env:DATABASE_URL=$env:TEST_DATABASE_URL
& .venv/Scripts/python.exe -m pytest tests/integration/test_coordinator.py -q
& .venv/Scripts/python.exe -m pytest tests/integration/test_membership_bootstrap.py -q
& .venv/Scripts/python.exe -m pytest tests/integration/test_membership_bootstrap.py -k deadlock -q --tb=short
& .venv/Scripts/python.exe -m pytest tests/integration/test_membership_bootstrap.py -k grant_revoke -q --tb=short
& .venv/Scripts/python.exe -m pytest -q
& .venv/Scripts/python.exe -m pytest -q --tb=short
& .venv/Scripts/python.exe -m pytest tests/integration/test_coordinator.py tests/integration/test_membership_bootstrap.py -q
& .venv/Scripts/python.exe -m ruff check .
& .venv/Scripts/python.exe -m ruff format --check .
& .venv/Scripts/python.exe -m pip check
& .venv/Scripts/python.exe -m alembic current
& .venv/Scripts/python.exe -m alembic check
```

| Проверка | Фактический результат |
|---|---|
| Initial coordinator TDD | ожидаемый RED:5 FAIL до реализации маршрутов |
| Initial role CLI TDD | ожидаемый RED:2 FAIL до реализации CLI |
| Первые расширенные coordinator/CLI tests |16 PASS /13.07s |
| Review deadlock reproduction | RED: PostgreSQL DeadlockDetectedError при audit FK vs revoke |
| Deadlock correction |3 membership tests PASS /2.58s, включая реальное ожидание lock |
| Первый полный запуск |330 PASS /1 FAIL: новый pagination fixture без cancelled_at; исправлен |
| Повтор полного запуска |**331 PASS /236.12s**, без skipped/xfail |
| Final regrant timestamp regression | RED: updated_at не менялся в ON CONFLICT UPDATE; явно добавлен func.now() |
| Финальный полный набор M9 после timestamp fix |**20 PASS /16.61s** |
| Ruff check / format |**PASS**,99 файлов после final formatting |
| pip check |**PASS**, no broken requirements |
| Alembic current / check |**PASS**,0003_worker(head), no new upgrade operations |

Полный331-test run предшествовал последней точечной правке updated_at; после неё повторены
все20 M9 tests, включая revoke race. Остальные модули этой правкой не затронуты.
Промежуточные тестовые ошибки также исправлены: fixture app.state.settings, корректный
created_at для истёкшего Offer, вызов существующего expire_offers вместо отсутствующего action.

### Security / transaction evidence

| Case | Проверка / итог |
|---|---|
| Ordinary user | список organizations пуст; read/create/publish/cancel/check-in403 |
| Foreign coordinator | чужие sessions/detail/participants/venues/publish/cancel/check-in403 |
| Forged organization | лишний organization_id в body422; venue другой org403; нет новых rows |
| Revoked membership | следующий запрос403; role metadata клиента не используется |
| Cancel | существующая mutation отменяет Booking, отзывает Pass; UI требует отдельное подтверждение |
| Statistics | после expiry→next offer→accept→check-in: confirmed1,waitlisted0,ACTIVE0,accepted1,expired1,checked_in1 |
| Concurrent create | два HTTP POST, один201/один200, одна session_created audit |
| Concurrent publish | два HTTP POST200, одна session_published audit |
| Revoke vs authorized audit | разные PostgreSQL connections; pg_blocking_pids подтверждает revoke wait; audit insert и revoke оба commit; active=false |
| Terminal session | публикация отменённого занятия409, статус не оживает |
| Privacy/pagination | точный whitelist participant fields;21 records возвращаются20+1 без дублей |

Тест revoke — `test_revoke_waits_for_mutation_without_user_fk_deadlock`; тест конкурентного
создания — `test_concurrent_create_and_publish_are_idempotent`. Существующие M4/M8 races
входили в полную регрессию. Новая универсальная concurrency-safe гарантия не выдумывается.

### Frontend команды

Рабочая директория `outputs/mesto-est/frontend`:

```powershell
npm test -- src/Coordinator.test.tsx
npm run typecheck
npm run lint
npm test
npm run build
npx playwright test browser-tests/coordinator.spec.ts
npx playwright test
node smoke/local-coordinator.mjs ../../../work/m9/smoke-auth.json
```

| Проверка | Фактический результат |
|---|---|
| Initial component TDD | RED: отсутствующий Coordinator module, затем2 PASS |
| Unknown create result/navigation regression | RED, затем3 coordinator tests PASS |
| TypeScript / ESLint |**PASS**; ранняя ошибка discriminated union исправлена |
| Vitest |**17 PASS /4.12s** |
| Production build |**PASS**,49 modules, JS273.08kB /gzip86.18kB |
| Coordinator Playwright |**2 PASS**,360/1280px |
| Полный Playwright |**7 PASS /12.7s**,including M7/M8 |
| Visual inspection | create/confirmation mobile screenshots просмотрены; horizontal overflow absent |
| Production bundle + real local API/PG |**PASS**, signed auth/list/detail/create201/publish/cancel, manual check-in и count1 |

Browser fixtures не являются MAX smoke. Local API smoke использовал synthetic signed initData
и реальную проверку подписи. Только Bridge был подменён; API responses не mock.
Первый check-in вернул201; script остановился на регистрозависимом DOM assertion «Пришли»
vs CSS uppercase. Assertion исправлен; повтор вернул200 и прежний check-in, затем весь
create/publish/cancel flow прошёл, browser errors отсутствовали.

Фактическая подготовка local smoke (backend):

```powershell
$env:TEST_DATABASE_URL=[IO.File]::ReadAllText((Resolve-Path '..\..\..\work\m9\smoke-db-url.txt'))
$env:DATABASE_URL=$env:TEST_DATABASE_URL
& .venv/Scripts/python.exe -m alembic upgrade head
& .venv/Scripts/python.exe tests/local_checkin_smoke.py ../../../work/m9/smoke-auth.json
$fixture=Get-Content '..\..\..\work\m9\smoke-auth.json' -Raw | ConvertFrom-Json
$env:MAX_BOT_TOKEN=$fixture.server_token
$env:APP_ENV='production'
$env:HOST='127.0.0.1'
$env:PORT='8000'
& .venv/Scripts/python.exe -m mesto_est
```

REAL MAX MINI-APP / CAMERA SMOKE: **NOT RUN**.
Native API compatibility остаётся ограничением M7/M8; M9 не добавляет новых Bridge methods.

## RISKS

- Реальная MAX mobile/web embedding и camera не проверены в аккаунте MAX.
- Создание сохраняет UUID/payload в памяти открытого экрана; после полного reload/закрытия
  нужно проверить список перед новым созданием. Внутренние переходы/refresh при неизвестном
  результате блокируются; повтор отправляет исходный payload.
- Организация и площадка должны быть заранее настроены; onboarding ERP в M9 не добавлен.
- Операторский CLI требует доверенного доступа к БД; HTTP пользователям он недоступен.
- M8 process-local check-in rate limiter сохраняет прежнюю single-API границу.
- Большие production datasets/performance и live deployment не проверялись.

## DECISIONS

- Повторно использованы OrganizerMembership, signed auth, cancellation/outbox и M8 CheckIn.
- Никакого расширения ролей, внешнего web login или отдельной бизнес-логики в UI.
- Draft publication отсутствовала в M3 вопреки формулировке плана; добавлена как малая
  guarded M9 transition. Причина явно записана в ARCHITECTURE/IMPLEMENTATION_PLAN.
- Current counts читаются из domain rows одним SQL snapshot; audit — журнал изменений.
  Это уточнение M0 вместо реконструкции текущего состояния из audit.
- Проверка review привела к устранению настоящего DB deadlock и сброса pending create key.
- DB schema/head сохранены; Redis, новые workers, CRM/ERP не добавлены.

## BLOCKERS

Нет blockers для завершения code milestone M9. Отсутствие real MAX smoke указано отдельно.

## NEXT

Остановиться. Ждать только команды **«Продолжай M10»**.

## REASONING

Координатор управляет собственными занятиями, а authority, counts и check-in остаются на
сервере. Повторное использование существующих доменных операций сохраняет доказанные
инварианты и атомарность outbox. TDD, реальный PostgreSQL, независимый review и browser/API
smoke проверяют процесс и границы доступа без расширения product scope.
