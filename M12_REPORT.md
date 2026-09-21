# MILESTONE REPORT — M12

**M12 реализован. LOCAL CI EQUIVALENT: PASS. REMOTE CI: NOT RUN.**
Дата: 16.09.2026. M13 не начат.

## DONE

- GitHub Actions workflow на push/PR/manual dispatch, без deployment и production secrets.
- Backend: hash-locked dependency install, editable install, pip check, Ruff check/format,
  полный pytest с настоящим PostgreSQL service.
- Frontend: npm ci, ESLint, TypeScript, Vitest, production build и Chromium browser fixtures.
- Docker build + Compose smoke: migrations, health/ready/miniapp, основной domain scenario.
- Workflow lint, current-tree secret scan, dependency/license metadata artifacts.
- SHA-pinned actions, digest-pinned PostgreSQL/quality images, Python/Node versions,
  pip/npm cache, job timeouts, read-only permissions, no persisted checkout credentials.
- Aggregate **Quality gate** допускает только success всех jobs.

## FILES

- `.github/workflows/ci.yml` — четыре jobs + aggregate gate.
- `.gitleaks.toml` — default rules; исключены generated/local directories, source/tests сканируются.
- `scripts/ci_compose_smoke.sh` — минимальная проверка Compose.
- `scripts/dependency_inventory.py` — inventory metadata установленного Python и npm lock.
- `frontend/playwright.config.ts` — Chromium и forbidOnly в CI; Edge локально.
- `.gitignore` — `reports/`; `README.md` — ссылки на CI.
- [Инструкция](docs/M12_CI.md), этот отчёт. Временный план выполнения агентом исключён из публичного repository M17.

## LOCAL CI EQUIVALENT — PASS

### Backend / PostgreSQL

Чистый Linux Python 3.12.12 container, PostgreSQL 17.9 container. Backend использовал
network namespace PG container, поэтому test URL указывает на `127.0.0.1`, как в Actions.
Не использовались native Windows virtualenv dependencies для backend proof.

Реально выполненные команды внутри `/repo/backend`:

```sh
python -m pip install --require-hashes -r requirements.lock
python -m pip install --no-deps --no-build-isolation -e .
python -m pip check
python -m ruff check . ../scripts --config pyproject.toml
python -m ruff format --check . ../scripts --config pyproject.toml
python -m pytest -q --junitxml=../reports/backend.xml
python ../scripts/dependency_inventory.py python > ../reports/backend-dependencies.json
```

**PASS:** dependency installation, consistency, Ruff, format (105 files).
**355 tests PASS / 164.02s**, JUnit: failures=0, errors=0, skipped=0.
Suite включает constraints, concurrency, migrations upgrade/downgrade/check,
worker restart, auth/tenant isolation, outbox, demo seed/reset.

Запуск PG (из workspace):

```powershell
docker run -d --name mesto-m12-postgres -e POSTGRES_USER=ci -e POSTGRES_PASSWORD=ci-local-only -e POSTGRES_DB=mesto_ci_test --health-cmd 'pg_isready -U ci -d mesto_ci_test' --health-interval 3s --health-timeout 3s --health-retries 20 postgres:17.9-alpine@sha256:c7526c0f6c3f30260a563d7bcf8ad778effac59a44f8ffa86678c35418338609
```

Первый немедленный `pg_isready` вернул not ready; запуск tests дождался состояния healthy.
Backend image: `python:3.12.12-slim-bookworm@sha256:593bd06efe90efa80dc4eee3948be7c0fde4134606dd40d8dd8dbcade98e669c`.
Container arguments: `--network container:mesto-m12-postgres`, repository bind mount
`/repo`, workdir `/repo/backend`, `TEST_DATABASE_URL=postgresql+asyncpg://ci:ci-local-only@127.0.0.1:5432/mesto_ci_test`.
Это публичные disposable test credentials, не реальные secrets.

### Frontend

Чистый Linux container Node 24.18.0, `CI=true`, новая установка npm dependencies:

```sh
npm ci --no-audit --no-fund
npm run lint
npm run typecheck
npm test
npm run build
npx playwright install --with-deps chromium
npx playwright test
```

**PASS:** install, ESLint, TypeScript, 23 Vitest tests (2.26s), build (Vite 267ms),
7 Playwright tests (30.8s). Browser fixtures не являются real MAX smoke.
Image: `node:24.18.0-bookworm-slim@sha256:6f7b03f7c2c8e2e784dcf9295400527b9b1270fd37b7e9a7285cf83b6951452d`.
Source скопирован в чистый `/checks`; Windows node_modules не использовался.
GitHub runner — Ubuntu 24.04; локальная проверка — Linux Debian containers.
Remote runner bootstrap, cache restore и artifact upload локально не эмулировались.

### Docker / Compose

Из repository root:

```sh
docker compose build backend
bash scripts/ci_compose_smoke.sh
docker compose down
```

**PASS:** image build; smoke с `COMPOSE_PROJECT_NAME=mesto-m12-smoke`, fresh volume:
API/DB ready, `/health` и `/ready` 200, `/miniapp/` 200, `0003_worker (head)`,
cancel → offer → accept/retry → pass → check-in/retry.
Итог: confirmed=1, active_offers=0, checked_in=1, duplicate_checkin_reused=true.
Shell локально — Git Bash; все Compose services — Linux containers.
`down` выполнен, volume не удалён. Отдельный test PostgreSQL остановлен командой
`docker stop mesto-m12-postgres`.

### Workflow / security / gate

Из workspace; `$repoPath` — абсолютный путь `outputs/mesto-est`:

```powershell
docker run --rm -v "${repoPath}:/repo:ro" -w /repo rhysd/actionlint@sha256:b1934ee5f1c509618f2508e6eb47ee0d3520686341fec936f3b79331f9315667 .github/workflows/ci.yml
docker run --rm -v "${repoPath}:/repo:ro" -w /repo ghcr.io/gitleaks/gitleaks@sha256:c00b6bd0aeb3071cbcb79009cb16a60dd9e0a7c60e2be9ab65d25e6bc8abbb7f dir /repo --config /repo/.gitleaks.toml --redact --no-banner
```

**PASS:** actionlint; Gitleaks no leaks (~1.17 MB scanned).
Отдельный synthetically generated token вне repository: Gitleaks **exit 1** — expected PASS
для отрицательной проверки. Простой последовательный token-canary сначала был пропущен
default rules как очевидный placeholder; случайный synthetic canary надёжно обнаружен.
Реальные secrets не использовались и не печатались.

Точный shell aggregate gate проверен в Linux: `FRONTEND=failure` → exit 1;
все четыре значения success → exit 0. **PASS.**
Независимый read-only review обнаружил отсутствие `forbidOnly`; исправлено до финального
Linux browser run. Других блокирующих findings не получено.

### Dependency/license evidence

Python inventory: 39 packages; npm lock inventory: 248 entries.
License metadata отсутствует только у first-party `mesto-est`; у npm entries отсутствующих
значений нет. Inventory — evidence, не legal approval и не vulnerability scan.
Локальные JSON и backend JUnit находятся в `reports/` (ignored); CI публикует их artifacts
с retention 7 дней. Лицензия самого проекта не выбиралась от имени пользователя.

### Зафиксированные промежуточные FAIL

- Первый backend quality run остановился на Ruff format нового inventory script:
  использовалась default длина строки вместо backend config. Переформатировано с
  `--config backend/pyproject.toml`; финальный чистый Linux run PASS.
- Windows frontend lint/typecheck/unit/build прошли, но 7 browser tests не смогли
  запустить скачанный Chromium (`spawn UNKNOWN`). Проверка перенесена в Linux,
  где та же CI-конфигурация прошла все 7 tests. Защиты Windows не обходились.

## REMOTE CI — NOT RUN

```sh
git -C outputs/mesto-est remote -v
git -C outputs/mesto-est rev-parse --verify HEAD
```

Первый вывод пуст; второй: `fatal: Needed a single revision`. Remote отсутствует,
repository пока без commits. Push/создание remote отдельно не разрешались и не выполнялись.
Ссылки на actual Actions run нет. **REMOTE CI PASS не заявляется.**

## RISKS

- GitHub runner-specific bootstrap/cache/artifact behavior ещё не проверен actual run.
- Branch protection не настроена: для блокировки merge нужно сделать **Quality gate**
  required status check после публикации repository. Сам workflow этого не делает.
- Gitleaks проверяет текущую revision, не всю Git history и не гарантирует обнаружение
  любого возможного секрета. Dependency inventory не заменяет license/security audit.
- Локальный Windows Chromium launch failure остаётся ограничением этой Windows среды;
  CI использует проверенный Linux путь.

## DECISIONS

Полный backend suite вместо выборки, отдельный настоящий PostgreSQL service,
одна frontend версия, короткий Compose smoke, download cache без сложной инфраструктуры.
Никаких deploy jobs, MAX secrets, Redis/Celery, remote mutations или новых product features.
Action pins подтверждены upstream tags; workflow syntax проверен actionlint.

## BLOCKERS

Для кода и LOCAL CI EQUIVALENT блокеров нет. Actual remote run требует GitHub remote,
опубликованной revision и отдельного разрешения на push/запуск там.

## NEXT

Остановиться и ждать **«Продолжай M13»**.

## REASONING

Успех подтверждён чистыми установками и исполнением команд на Linux с настоящим PostgreSQL,
а не только YAML-проверкой. Локальные результаты и недоступный remote run разграничены.
