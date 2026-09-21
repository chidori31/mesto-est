# MILESTONE REPORT — M11

> Public edition M17: machine home paths and live object/request IDs were redacted where present; original verification outcomes and timestamps are preserved. `PRIVATE-LIVE-REF-*` values are publication labels, not API inputs.

Дата: 16.09.2026. **Статус: НЕ DONE — контейнерная верификация заблокирована Docker Desktop.**
M12 не начат.

## DONE

- Multi-stage Dockerfile: pinned Node build → pinned Python runtime, frontend раздаётся FastAPI.
- Compose: PostgreSQL persistent volume/healthcheck → migrations → idempotent seed → backend/worker.
- `/health` и `/ready` сохранены; readiness используется в container healthcheck.
- Runtime non-root/read-only, loopback-only published port, PostgreSQL без host port.
- `.dockerignore` исключает secrets, virtualenv, node_modules, local outputs; runtime dependencies
  выделены из существующего hash lock без обновления версий.
- Seed: требуемые организация/площадка/сеанс, capacity=1, A CONFIRMED с pass, B WAITING.
- CLI reset сохраняет историю, блокирует production/non-demo scope, отзывает старые passes,
  подавляет старый unsent domain outbox, идемпотентен по run UUID.
- CLI full scenario через существующие services; PowerShell script для всего Compose цикла.
- Независимый read-only review: блокирующих дефектов не найдено; предложенные проверки
  PROCESSING lease, COMPLETED history и real-data preservation добавлены и прошли.

## FILES

- `backend/Dockerfile`, `compose.yaml`, `.dockerignore`, `.env.example`, `.gitignore`.
- `backend/requirements-runtime.lock`.
- `backend/src/mesto_est/demo.py`, `backend/src/mesto_est/settings.py`.
- `backend/tests/integration/test_demo.py`, `backend/tests/test_demo_settings.py`.
- `scripts/verify_compose.ps1`.
- `docs/M11_DESIGN.md`, `docs/M11_REPRODUCTION.md`, `README.md`, `ARCHITECTURE.md`, этот отчёт.

## VERIFICATION

Workspace command root:
`<USER_HOME>\Documents\Codex\2026-09-16\firecrawl-plugin-app-6a314a73f8ac819195b0d55e36b9c609-openai-curated-2`.
Repository: `outputs/mesto-est`. Native PostgreSQL 17.11, Python 3.12.0,
Node 24.18.0/npm 11.16.0. Docker CLI 29.2.1, Compose 5.1.0.
Host: 20 logical CPUs, 16,886,784,000 bytes RAM. Docker engine not usable.

### Реально выполненные команды

Из workspace:

```powershell
$env:TEST_DATABASE_URL=Get-Content work/m10/db-url.txt
& outputs/mesto-est/backend/.venv/Scripts/python.exe -m pytest outputs/mesto-est/backend/tests/test_demo_settings.py outputs/mesto-est/backend/tests/integration/test_demo.py -q
```

**TDD RED: 8 FAIL / 2.48s** до реализации (guards отсутствуют, demo module отсутствует).
После реализации первая проверка выявила неверный ключ `checkin_id` в scenario;
исправлен на фактический `check_in.id`. **GREEN: 8 PASS / 3.66s**.
После добавления concurrency/rollback/real-data checks: **11 PASS / 7.32s**.

Из `outputs/mesto-est/backend`:

```powershell
$env:TEST_DATABASE_URL=Get-Content ../../../work/m10/db-url.txt
./.venv/Scripts/python.exe -m pytest -q
```

**PASS: 353 tests / 260.28s** на реальном PostgreSQL. Включены migration
downgrade → clean upgrade → repeated upgrade/check и существующие concurrency tests.
Перед этим запуск полного suite из workspace с длинным test path дал **FAIL: 3 collection
errors**, поскольку импорты `tests.security` требуют backend cwd. Повтор выше использовал
правильный documented cwd; product code для обхода не менялся.

После двух дополнительных review tests, из того же backend cwd:

```powershell
$env:TEST_DATABASE_URL=Get-Content ../../../work/m10/db-url.txt
./.venv/Scripts/python.exe -m pytest tests/integration/test_demo.py tests/test_demo_settings.py -q
```

**PASS: 15 tests / 9.39s**. Покрыты production/MAX/webhook/Railway guards,
seed/reset concurrency, повтор seed без reset, reset retry, rollback, wrong org,
mixed non-demo session, old pass, main scenario, real booking/pass/outbox,
PROCESSING notification claim fencing, COMPLETED history.
Итого full suite 353 PASS плюс два новых теста, проверенные в focused suite;
полный suite после добавления этих двух тестов повторно не запускался.

Из workspace:

```powershell
& outputs/mesto-est/backend/.venv/Scripts/python.exe -m ruff check outputs/mesto-est/backend
& outputs/mesto-est/backend/.venv/Scripts/python.exe -m ruff format --check outputs/mesto-est/backend
& outputs/mesto-est/backend/.venv/Scripts/python.exe -m pip check
docker compose -f outputs/mesto-est/compose.yaml config --quiet
```

**PASS:** Ruff, formatting 104 files, pip dependency consistency, Compose schema.
PowerShell AST parse `scripts/verify_compose.ps1`: **PASS** (syntax only).

Из `outputs/mesto-est/frontend`:

```powershell
npm run typecheck
npm run lint
npm test -- --run
npm run build
```

**PASS:** TypeScript, ESLint, 23 Vitest tests (24.26s), production build
(Vite bundling 415ms; это НЕ Docker build time).

Runtime lock generation, workspace:

```powershell
& outputs/mesto-est/backend/.venv/Scripts/python.exe -m uv pip compile outputs/mesto-est/backend/pyproject.toml --constraint outputs/mesto-est/backend/requirements.lock --generate-hashes --python-version 3.12 --universal --output-file outputs/mesto-est/backend/requirements-runtime.lock --quiet
```

**PASS.** Registry manifests для `python:3.12.12-slim-bookworm`, `node:24.14.0-alpine`,
`postgres:17.9-alpine` прочитаны через `docker manifest inspect --verbose`; multi-platform
digests дополнительно подтверждены registry HEAD и закреплены в Dockerfile/Compose.
Образы при этом не были загружены в engine.

### Docker cycle — фактическое состояние

```powershell
docker compose -f outputs/mesto-est/compose.yaml build --no-cache backend
& outputs/mesto-est/scripts/verify_compose.ps1
```

Обе команды **FAIL / exit 1**: отсутствует рабочий
`npipe:////./pipe/dockerDesktopLinuxEngine`.
Предыдущая попытка build остановлена timeout через 45s, ещё до usable engine.

| Требование | Факт |
|---|---|
| 1. Clean Docker build | FAIL: engine unavailable |
| 2. Clean Compose start | NOT RUN: prerequisite failed |
| 3. Container migrations | NOT RUN; native migration tests PASS |
| 4. Container seed | NOT RUN; native seed tests PASS |
| 5. Container restart | NOT RUN |
| 6. Volume persistence | NOT RUN |
| 7. Container reset_demo | NOT RUN; native reset tests PASS |
| 8. Full main domain scenario | Native PostgreSQL PASS; Compose NOT RUN |
| 9. Compose stop | NOT RUN: stack never started |
| 10. Second Compose start | NOT RUN |
| Cold/warm Docker build time | NOT MEASURED; limit 300s unverified |

Подготовленный `verify_compose.ps1` выполнит все эти проверки на исправном engine,
измеряя base pulls отдельно от cold build. Не заявляется, что script runtime уже проверен.

## RISKS

- Docker image и startup graph ещё не подтверждены исполнением, несмотря на static checks.
- Лимит задания 300 секунд не подтверждён; оптимизации сборки есть, измерения нет.
- Default demo offline: frontend вне MAX показывает launch shell, delivery остаётся PENDING;
  реальные MAX callbacks/initData/camera требуют отдельной MAX среды.
- Для обновления schema требуется остановка текущего runtime; rolling migration здесь нет.
- Reset рассчитан на offline worker. Он не предназначен для прекращения уже отправленного
  network request реального MAX worker.

## DECISIONS

- Один image для API/worker, frontend static; лишний frontend runtime не добавлен.
- Только PostgreSQL и существующий worker; без Redis/Celery.
- Production settings по умолчанию остаются безопасными. Compose явно задаёт изолированный
  demo environment и не импортирует реальные MAX secrets из `.env`.
- Seed сохраняет прогресс между запусками; reset не использует DELETE/TRUNCATE/down -v.
- Фиксированные demo identity IDs зарезервированы; коллизия с существующим MaxUser блокирует seed.
- Main scenario выполняется существующими domain services, без дублирования business rules
  и без нового authentication bypass.
- Startup barriers следуют [официальному Compose startup ordering](https://docs.docker.com/compose/how-tos/startup-order/).

## BLOCKERS

Docker Desktop 4.65.0 падает до старта engine на повреждённых Windows socket/reparse points.
Сначала `Docker/run/dockerInference`; каталог runtime переименован в сохранённый
`run.m11-backup-*` и создан заново, данные Docker volumes не удалялись.
Следующий fatal error: `docker-secrets-engine/engine.sock` — “The file cannot be accessed
by the system”. Автоматическая проверка безопасности отклонила попытку удалить этот
служебный socket (`blocked by policy`). Запрет не обходился; factory reset не выполнялся.
`docker desktop stop --force --timeout 30` завершился успешно; сломанный Desktop остановлен.
Требуется восстановить Docker Desktop на хосте, затем повторить контейнерный цикл M11.

## NEXT

После восстановления Docker Engine выполнить `scripts/verify_compose.ps1`, устранить
возможные runtime defects и дополнить этот отчёт реальными build times / PASS для десяти
пунктов. **M11 пока не закрыт. M12 не начат.**

## REASONING

Нативные PostgreSQL tests подтверждают корректность seed/reset и неизменность domain flow,
но не подтверждают Docker build, volume persistence или Compose runtime. Поэтому готовые
артефакты не приравниваются к завершённому M11. Новые product features не добавлены.
