# MILESTONE REPORT — M1

**Дата:** 2026-09-16, Europe/Moscow. **Результат:** PASS, выполнен только M1.

## DONE

- Создан новый Git repository `outputs/mesto-est`, ветка `m1-foundation`, без commits,
  push, deployment. До M1 доступный workspace содержал документы M0, а не backend repository.
- `AGENTS.md` не обнаружен в workspace, outputs или проверенных родительских каталогах.
  Прочитаны `ARCHITECTURE.md`, `IMPLEMENTATION_PLAN.md`, проверено исходное состояние.
- Python backend: FastAPI, Pydantic v2, SQLAlchemy 2 asyncio/asyncpg, Alembic, PostgreSQL.
- Environment settings, SecretStr для DB URL, валидация, `.env.example`, приоритет env над dotenv.
- Connection/session/transaction foundation, READ COMMITTED, UTC, pool pre-ping,
  bounded timeouts, освобождение ресурсов в lifespan.
- Пустая baseline `0001_baseline`; из постоянных таблиц есть только `alembic_version`.
- `/health`, `/ready` с проверкой PostgreSQL **и schema head**; safe error envelope,
  серверный request_id, JSON logging с разрешённым набором полей.
- Полный lock зависимостей с hashes, pytest и Ruff. README с установкой и запуском.
- Бизнес-сущности и логика, MAX bot, worker, frontend, pass/check-in не добавлены.

## FILES

| Файлы | Назначение |
|---|---|
| `.env.example`, `.gitignore` | Конфигурация без реальных secrets; исключения Git |
| `backend/pyproject.toml`, `backend/requirements.lock` | Package metadata, зависимости, pytest/Ruff |
| `backend/src/mesto_est/{__init__,__main__,main}.py` | Package, CLI, composition root/lifespan |
| `backend/src/mesto_est/{settings,db}.py` | Settings, async engine/session/UoW, пустой Base |
| `backend/src/mesto_est/{api,errors,logging,migrations}.py` | Infra API, безопасные ответы/логи, Alembic heads |
| `backend/alembic.ini`, `backend/migrations/env.py`, `script.py.mako`, `versions/0001_baseline.py` | Infrastructure миграций |
| `backend/tests/test_{settings,http,logging}.py` | 13 unit/security/config HTTP проверок |
| `backend/tests/integration/test_bootstrap.py` | 4 проверки реального PostgreSQL |
| `README.md`, `M1_REPORT.md`, `docs/verification/m1-results.json` | Запуск, отчёт, фактические результаты |
| Пять документов M0 в корне | Скопированы побайтно без изменений |

Проверочные скрипты и временный native PostgreSQL находятся в workspace `work/m1`,
не в исходниках проекта. `.venv` — локальная установка, исключена Git.

## VERIFICATION

**Среда фактического прогона:** Windows x64, Python **3.12.0**, PostgreSQL **17.11**,
FastAPI **0.141.1**, Pydantic **2.13.5**, SQLAlchemy **2.0.54**, Alembic **1.20.0**,
asyncpg **0.31.0**, Uvicorn **0.53.0**, pytest **9.1.1**, Ruff **0.16.7**.
Это не утверждение о проверке остальных OS/Python versions.

### Установка — PASS

Из workspace фактически выполнены:

```powershell
git init -b m1-foundation outputs/mesto-est
py -3.12 -m venv outputs/mesto-est/backend/.venv
& 'outputs\mesto-est\backend\.venv\Scripts\python.exe' -m pip install uv
```

Из `outputs/mesto-est/backend`:

```powershell
& '.venv\Scripts\python.exe' -m uv pip compile pyproject.toml --extra dev --generate-hashes --output-file requirements.lock --python-version 3.12 --universal --quiet
& '.venv\Scripts\python.exe' -m uv pip sync requirements.lock --require-hashes
& '.venv\Scripts\python.exe' -m pip install --no-deps --no-build-isolation -e .
```

Все три команды завершились с кодом 0. Editable package установлен; lock включает
транзитивные зависимости, build tooling и dev tooling. Последующий `pip check` — PASS.

### Финальная проверка — PASS

Перед проверкой environment передан через чтение локального закрытого от Git scratch-файла;
значение URL не выводилось. Из `backend/` фактически использовались:

```powershell
$env:DATABASE_URL = [IO.File]::ReadAllText((Resolve-Path '..\..\..\work\m1\db-url.txt'))
$env:TEST_DATABASE_URL = [IO.File]::ReadAllText((Resolve-Path '..\..\..\work\m1\db-url.txt'))
```

Финальный runner вызывает следующие **реальные** команды, cwd = `backend/`:

| Точная команда | Фактический результат |
|---|---|
| `.venv\Scripts\python.exe --version` | PASS / exit 0 — Python 3.12.0 |
| `.venv\Scripts\python.exe -m pip check` | PASS / exit 0 — No broken requirements found |
| `.venv\Scripts\python.exe -m alembic upgrade head` | PASS / exit 0 |
| `.venv\Scripts\python.exe -m alembic current` | PASS / exit 0 — 0001_baseline (head) |
| `.venv\Scripts\python.exe -m alembic check` | PASS / exit 0 — No new upgrade operations detected |
| `.venv\Scripts\python.exe -m pytest -q` | PASS / exit 0 — **17 passed in 3.66s**, без skips |
| `.venv\Scripts\python.exe -m ruff check .` | PASS / exit 0 — All checks passed |
| `.venv\Scripts\python.exe -m ruff format --check .` | PASS / exit 0 — 15 files already formatted |

Дополнительно реально выполнено `.venv\Scripts\python.exe -m alembic upgrade head --sql`:
PASS / exit 0; генерируется только служебная Alembic table/revision, без domain schema.

Результаты и SHA-256 lock: [m1-results.json](docs/verification/m1-results.json).
Runner фактически запущен из workspace:

```powershell
& 'outputs\mesto-est\backend\.venv\Scripts\python.exe' work\m1\verify_final.py
```

### Реальный HTTP и остановка БД — PASS

Из workspace:

```powershell
& 'outputs\mesto-est\backend\.venv\Scripts\python.exe' work\m1\verify_live.py
```

Скрипт запускает `.venv\Scripts\python.exe -m mesto_est` отдельным процессом
(cwd `backend/`, HOST=127.0.0.1, PORT=58039), делает настоящие HTTP-запросы,
останавливает/запускает только выделенный кластер на порту 55439 через `pg_ctl`.

| Состояние | /health | /ready |
|---|---|---|
| PostgreSQL работает, миграция применена | 200 PASS | 200 PASS |
| PostgreSQL остановлен | 200 PASS | 503 PASS |
| PostgreSQL перезапущен, тот же backend process | — | 200 PASS |

Все ответы имели X-Request-ID. Проверены JSON-логи и отсутствие тестового пароля,
строки соединения и traceback. После проверки HTTP-процесс остановлен.
После всех проверок временный PostgreSQL также остановлен: из workspace выполнена
`& 'work\m1\pg\pgsql\bin\pg_ctl.exe' -D work\m1\pgdata -m fast -w stop` —
PASS / exit 0, `server stopped`. Системная PostgreSQL-служба не устанавливалась.
Integration-тесты отдельно проверяют отсутствие revision, неверную revision,
downgrade → upgrade → повторный upgrade, commit, rollback и rollback при session close.
Это PostgreSQL-проверки, не SQLite и не mock readiness.

### История FAIL → исправление → PASS

- Первые `.venv\Scripts\python.exe -m pytest -q`: FAIL collection — Starlette требует
  `httpx2`; затем FAIL collection — сторонний AnyIO deprecation. Добавлен `httpx2`
  в lock, настроен узкий warning filter только для конкретного alias Starlette.
- После настройки тестового окружения тот же `pytest -q`: **11 failed** — реализации
  `main/settings` ещё не было. Это исходный RED bootstrap; не доказательство бизнес-TDD.
- После реализации: **2 failed, 9 passed** — SQLAlchemy ArgumentError при неверном URL
  не преобразовывался в безопасный ValidationError. Обработка исправлена.
- Первый `ruff check .`: FAIL, две длинные строки. После форматирования — PASS.
- `docker info --format '{{.ServerVersion}}'` не дал рабочего daemon: FAIL доступности.
  Docker Desktop сообщает ошибку создания `dockerInference` listener. Состояние
  Docker не сбрасывалось; использован native PostgreSQL из официального EDB archive.
- Первый `verify_live.py`: INCOMPLETE, зависание pipe при `pg_ctl start` на Windows,
  остановлен проверочный процесс. stdout/stderr subprocess перенаправлены в DEVNULL.
  Повторный и финальный прогоны — PASS, включая DB recovery.

### Scope/security review — PASS

- `verify_final.py` побайтно сравнил пять документов с M0 originals: совпадают.
- Этот же скрипт проверил все Git-visible файлы: созданных DB credentials нет.
- `git -C outputs/mesto-est check-ignore .env backend/.venv/pyvenv.cfg backend/.pytest_cache/README.md`:
  PASS, все три пути исключены.
- `git -C outputs/mesto-est status --short`: только новые M0 docs и M1 files;
  нет commits/push/deployment. Постоянные domain tables отсутствуют — проверено SQL inspection.

## RISKS

- Docker Desktop в данном окружении неработоспособен; M1 проверен на локальном PostgreSQL.
  Окончательная контейнерная воспроизводимость остаётся M11.
- Тесты integration меняют schema revision: допускается только выделенная одноразовая
  БД с суффиксом `_test`, без параллельного запуска этих тестов.
- Логи подавляют произвольные тексты сторонних библиотек/исключений; меньше диагностических
  подробностей, зато SQL, URL, bodies и credentials не попадают в application logs.
- Подтверждён editable/source-tree способ запуска. Wheel-only packaging и migration
  orchestration для deployment пока не заявлены; миграции запускает один оператор/процесс.
- TLS, роли production БД, load/concurrency business tests и внешние среды не проверялись
  в M1. Будущий lock protocol не заменяется наличием READ COMMITTED.

## DECISIONS

- Архитектура M0 сохранена; реальных противоречий не обнаружено. Новые технические
  модули `errors/logging/migrations` уточняют её инфраструктурный слой.
- Async SQLAlchemy + asyncpg; отдельная session на задачу, явная transaction boundary.
- M1 baseline пустая. Создание сущностей не нужно для проверки migration foundation.
- `/ready` проверяет schema head согласно M0; `/health` не зависит от БД.
- Native PostgreSQL **только для локальной проверки**, loopback, SCRAM password,
  отдельная БД; без системной службы и без изменения production/deployment архитектуры.
- Реальные credentials хранятся только в scratch `work/m1`, не в `.env.example` или repository.
- M0 документы остаются историческими; отметка о завершении M1 хранится в этом отчёте.

## BLOCKERS

Блокеров завершения M1 нет. Docker failure обойдён без изменения архитектуры.
Доступ к MAX/Railway для M1 не нужен.

## NEXT

**Остановиться. Ждать только команды «Продолжай M2».**
M2 не начат. Следующий разрешаемый scope: domain model/state machines/constraints
по утверждённому IMPLEMENTATION_PLAN, после отдельной команды пользователя.

## REASONING

Минимальная основа изолирует HTTP, конфигурацию, соединения и транзакции. Проверки
показывают, что процесс переживает недоступность БД, не объявляет неподготовленную
схему ready, откатывает неуспешные изменения и не раскрывает внутренние ошибки.
Это даёт техническую основу M2, сохраняя бизнес-решения и границы M0.
