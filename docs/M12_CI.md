# M12 — CI и quality gates

Workflow: `.github/workflows/ci.yml`. События: `push`, `pull_request`, `workflow_dispatch`.
Не выполняет deploy, push image или изменения GitHub settings. Permissions: `contents: read`;
checkout не сохраняет credentials. Production/MAX secrets не нужны.

## Проверки

| Job | Команды / назначение |
|---|---|
| Backend and PostgreSQL | hash-locked pip install, editable install без dependency resolution, pip check, Ruff check/format, полный pytest |
| Frontend | npm ci, ESLint, TypeScript, Vitest, production build, Playwright Chromium fixtures |
| Workflow and secret scan | actionlint, Gitleaks текущего дерева с redacted output |
| Docker and Compose smoke | Docker build, up/wait, health/ready/miniapp, schema head, seed/main scenario, down |
| Quality gate | success только если все четыре job завершились success; failure/skipped/cancelled не подходят |

Backend service: настоящий PostgreSQL 17.9, не SQLite. `TEST_DATABASE_URL` содержит
публичные credentials одноразового CI service и имя `mesto_ci_test`. Fixture откажется
работать без явно заданной `_test` БД. Полный suite включает migrations, races,
worker restart, auth и demo tests; `-m`/`-k` фильтров и `continue-on-error` нет.
Нельзя запускать suite параллельно против одной БД: tests выполняют schema reset.

Browser fixtures подменяют backend/MAX transport, не являются real MAX smoke test.
`CI=true` выбирает Chromium и запрещает `test.only`. Локальный default Edge сохранён.

## Reproducibility и стоимость

Ubuntu 24.04 runner, Python 3.12.12, Node 24.18.0. Официальные actions закреплены
полными commit SHA (tags проверены через upstream `git ls-remote`). PostgreSQL и
quality-tool images закреплены digest. Python/npm dependencies используют lockfiles.
Cache только pip/npm download cache с ключом lockfile; `.venv` и node_modules не кэшируются.
Browser cache и сложный Docker cache не добавлены. Jobs ограничены timeout;
устаревшие запуски того же ref отменяются.

Docker smoke использует существующий образ M11. При ошибке сохраняется вывод logs,
`down` выполняется в `always()`; volume не удаляется. GitHub hosted runner одноразовый.

## Dependency/license evidence

`scripts/dependency_inventory.py python` читает metadata установленного Python окружения.
Режим `npm` читает все packages из lock, включая optional/platform dependencies.
JSON отчёты и backend JUnit загружаются artifacts с retention 7 дней. Неизвестные license
metadata остаются null: inventory не объявляет разрешение лицензии и не заменяет её аудит.
Inventory не является vulnerability scan. `reports/` исключён из Git.

Gitleaks сканирует исходники, tests, docs, lockfiles текущей revision. Исключены только
генерируемые/локальные директории из `.gitleaks.toml`; tests целиком не исключаются.
Git history этим job не сканируется. Положительный canary проверен отдельно.

## Required check

После публикации repository настройте branch ruleset с required status check **Quality gate**.
Одно наличие workflow не включает branch protection. Сейчас remote отсутствует, настройки
ветки не менялись. Успешный локальный запуск не означает REMOTE CI PASS.

## Локальные эквиваленты

Из `backend/`, с отдельной PostgreSQL БД `_test` и `TEST_DATABASE_URL`:

```sh
python -m pip install --require-hashes -r requirements.lock
python -m pip install --no-deps --no-build-isolation -e .
python -m pip check
python -m ruff check . ../scripts --config pyproject.toml
python -m ruff format --check . ../scripts --config pyproject.toml
python -m pytest -q --junitxml=../reports/backend.xml
python ../scripts/dependency_inventory.py python > ../reports/backend-dependencies.json
```

Из `frontend/`, `CI=true` (PowerShell: `$env:CI='true'`):

```sh
npm ci --no-audit --no-fund
npm run lint
npm run typecheck
npm test
npm run build
npx playwright install --with-deps chromium
npx playwright test
```

Из repository root, с работающим Docker и свободным DEMO_PORT:

```sh
docker compose config --quiet
docker compose build backend
bash scripts/ci_compose_smoke.sh
docker compose down
```

Cleanup обязателен и при ошибке smoke; workflow обеспечивает его через `always()`.
Для повторных локальных испытаний выбирайте отдельный `COMPOSE_PROJECT_NAME`.
Полный цикл persistence/reset остаётся в M11 script; короткий CI smoke не дублирует его.

Источники: [setup-python caching](https://github.com/actions/setup-python),
[setup-node](https://github.com/actions/setup-node),
[PostgreSQL service containers](https://docs.github.com/en/actions/tutorials/use-containerized-services/create-postgresql-service-containers).
