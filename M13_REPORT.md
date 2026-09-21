# MILESTONE REPORT — M13

> Public edition M17: machine home paths and live object/request IDs were redacted where present; original verification outcomes and timestamps are preserved. `PRIVATE-LIVE-REF-*` values are publication labels, not API inputs.

## STATUS

**DONE** по уточнённым acceptance criteria пользователя. Только M13: submission documentation, API contract, technical verification package. M14/deployment не начаты. M13 DONE не означает готовность финального допуска без живого MAX-контура.

## DONE

- Повторно прочитан официальный PDF целиком (22стр.), требования страницы9–10 и допуска вынесены в checklist.
- README/ARCHITECTURE синхронизированы с реальным кодом, исправлен drift в DOMAIN_API/SCHEMA; прежний architecture design сохранён как history.
- PRODUCT: житель Казани18–30лет; hypotheses отделены от evidence. DEMO:85с режиссёрский план + проверенная локальная техническая репетиция, manual fallback. PITCH:11слайдов и публичный PDF без secrets.
- OpenAPI3.1:23реальных операции, signed MAX auth, request/response/error schemas, dynamic201/200, required fields. Изменены только metadata, не domain rules/handlers behavior.
- DATA-API:14зависимых проверок, YAML parse/endpoint/schema consistency и выполнение всех шагов через FastAPI с PostgreSQL. Official schema_version=UNCONFIRMED по прямому решению пользователя.
- Подготовлены synthetic dataset, private handoff template, route map, evidence, local source ZIP + SHA256/per-file manifest. Ни commit, ни push, ни публикации нет.

## FILES

Основные: README.md, ARCHITECTURE.md, PRODUCT.md, DEMO.md, PITCH.md, SUBMISSION_CHECKLIST.md, openapi.json, DATA-API.yaml, M13_REPORT.md.

Сверка исторических ссылок: DOMAIN_API.md, SCHEMA.md, MAX_INTEGRATION_MATRIX.md, REQUIREMENTS_TRACEABILITY.md, IMPLEMENTATION_PLAN.md, docs/history/ARCHITECTURE_M0-M12.md.

Пакет: docs/M13_PLAN.md; docs/submission/{PITCH.pdf,MAX_CURRENT.md,PRIVATE_HANDOFF_TEMPLATE.md,test-data.json,API_ROUTE_MAP.md,M13_REVIEW.md,SOURCE_MANIFEST.json,evidence/}.

Metadata/tools/tests: backend/src/mesto_est/{main.py,openapi.py}; backend/tests/test_openapi.py; backend/tests/integration/test_openapi_contract.py; backend/pyproject.toml; backend/requirements.lock; scripts/{export_openapi.py,verify_submission.py,package_submission.py}; .github/workflows/ci.yml (submission verification step).

В соседнем outputs: `mesto-est-M13-source.zip`, `mesto-est-M13-source.zip.sha256`. Hash вынесен в sidecar, чтобы избежать самоссылки report→archive→report. Manifest перечисляет hashes всех включённых файлов, кроме самого manifest.

## REQUIREMENTS

[SUBMISSION_CHECKLIST.md](SUBMISSION_CHECKLIST.md) содержит PDF requirement→artifact→verification→status, страницы и SHA256 исходного PDF. README/Docker/dependencies/OpenAPI/test data/public PDF/secret policy — подготовлены и проверены. Live MAX/mobile/web/HTTPS/final freeze — внешний GAP для M14. Private credentials не помещены на публичный первый слайд; шаблон закрытой передачи подготовлен. Пилот/партнёрство/внешние интеграции не выдуманы.

AGENTS.md в repository/проверенных предках не обнаружен; PROJECT CONTRACT и текущая уточнённая команда пользователя учтены. Требования PDF не трактовались как разрешение автоматически публиковать проект или передавать credentials.

## OPENAPI

**PASS:**23actual FastAPI operations =23exported operations; работающий Docker `/openapi.json` совпал с экспортом. OpenAPI3.1 validated by openapi-spec-validator0.9.0. FastAPI0.141 lazy included routers учтены при независимом обходе route map. Static `/miniapp/`, `/docs`, `/redoc`, OpenAPI utility routes не бизнес-операции.

Auth: X-Max-Init-Data для `/api/*`; webhook secret отдельно; health/ready публичны. ApiError требует error.code/request_id; message optional, соответствует безопасным infrastructure errors. Пропуск/check-in request допускает ровно один credential и фактические форматы. Реальные responses проверены JSON Schema с format checker. MAX webhook schema описывает Update envelope; детальная обработка recognized/ignored events остаётся в parser и официальном MAX Update protocol.

## DATA-API

- YAML parse: **PASS**.
- Endpoint/method/auth/status/schema consistency: **PASS**,14checks.
- Stateful execution: **PASS**, `test_every_data_api_check_runs_in_order_on_real_postgresql`.
- Checks: health, ready, initial session, A bookings, B duplicate join, cancelA, reservation, acceptB, repeat accept, bookingB, passB, check-in, repeat check-in, final counters.
- Initial B уже WAITING; join200 ожидаем и проверен. offer_id берётся из callback, local test только наблюдает committed Offer row; GET offers не придуман.
- **DATA-API SCHEMA STATUS: UNCONFIRMED. ORGANIZER INPUT REQUIRED.** Official validator **NOT RUN**, его версия/шаблон не предоставлены. Публичный HTTPS base_url и team_identifier ещё не заполнены. Default local verifier проходит; strict submission gate корректно возвращает exit2.

## DOCUMENTATION

README содержит одну основную команду, optional native checks, env required/optional/examples/components, ports, seed/reset/stop/restart, expected states и troubleshooting. Все применимые команды проверены ниже. ARCHITECTURE описывает15таблиц, state machines, READ COMMITTED/session locks, C+A≤capacity, resource/command idempotency и at-least-once outbox.6Mermaid diagrams парсятся.

PRODUCT/DEMO/PITCH согласованы: synthetic data, только выделенная квота, нет Timepad/Добро.рф/payment/Пушкинской карты; pilot не подтверждён.85с — план live показа, не ложный замер. PDF11страниц отрендерен и просмотрен. Live MAX timing/мобильная камера/web smoke не заменяются CLI или browser fixtures.

## SECURITY

**PASS: очевидные secrets не обнаружены.** Redacted Gitleaks8.30.1 проверил public tree; отдельно extracted PDF text и compiled frontend. Проверены `.gitignore`, оба `.env.example`, отсутствие реальных `.env`/private-key files в source scope. Local Compose password и unit-test canaries явно синтетические; это не внешние рабочие credentials.

Новый public handoff template пуст. Signed initData/pass code/token считаются чувствительными; не включены в dataset/evidence. Secret scan — автоматическая проверка известных паттернов, не абсолютная гарантия отсутствия любого секрета. Git history scan NOT APPLICABLE: репозиторий без HEAD.

## VERIFICATION

Дата2026-09-16. Host Windows/PowerShell, Docker Engine29.2.1/Compose5.1.0; Linux test containers Python3.12.12, Node24.18.0, PostgreSQL17.9. Test DB отдельная `mesto_ci_test`, не demo DB. Compose project `mesto-m13-docs`; в PowerShell задано `$env:COMPOSE_PROJECT_NAME="mesto-m13-docs"`. Base images уже загружены. Сервисы после проверки остановлены, volume сохранён.

### Backend: Linux, cwd `/repo/backend`, executable `/tmp/m13-venv/bin/python`

Выполненный launcher из корня repo:

```powershell
docker start mesto-m12-postgres
docker run --rm --name mesto-m13-backend-tests --network container:mesto-m12-postgres -v "${PWD}:/repo" -v "${PWD}/../../work/m13:/checks:ro" -w /repo/backend -e TEST_DATABASE_URL=postgresql+asyncpg://ci:ci-local-only@127.0.0.1:5432/mesto_ci_test python:3.12.12-slim-bookworm@sha256:593bd06efe90efa80dc4eee3948be7c0fde4134606dd40d8dd8dbcade98e669c sh /checks/backend-check.sh
```

Оба **PASS**, Docker test exit0. Точное содержимое helper сохранено в `docs/submission/evidence/backend-check.sh`; для воспроизведения можно смонтировать эту директорию как `/checks`.

| Actual command inside container | Result |
|---|---|
| `python -m venv /tmp/m13-venv` | PASS |
| `/tmp/m13-venv/bin/python -m pip install --require-hashes -r requirements.lock` | PASS; locked dependencies installed |
| `/tmp/m13-venv/bin/python -m pip install --no-deps --no-build-isolation -e .` | PASS |
| `/tmp/m13-venv/bin/python -m pip check` | PASS; no broken requirements |
| `/tmp/m13-venv/bin/python -m ruff check . ../scripts --config pyproject.toml` | PASS |
| `/tmp/m13-venv/bin/python -m ruff format --check . ../scripts --config pyproject.toml` | PASS;110files at full-suite run |
| `/tmp/m13-venv/bin/python -m pytest -q --junitxml=../reports/m13-backend.xml` | **PASS360**,88.01s,0failed/0errors/0skipped |

Evidence: [backend.xml](docs/submission/evidence/backend.xml). Includes PostgreSQL migrations/constraints/races/outbox/restart/auth/check-in and two new HTTP contract flows. New tests:3unit +2integration, including all14DATA-API steps; source code had355tests before M13.

### Frontend: Linux, cwd `/tmp/m13-frontend`, `CI=true`

```powershell
docker run --rm --name mesto-m13-frontend-tests -e CI=true -v "${PWD}:/repo:ro" -v "${PWD}/../../work/m13:/checks:ro" node:24.18.0-bookworm-slim@sha256:6f7b03f7c2c8e2e784dcf9295400527b9b1270fd37b7e9a7285cf83b6951452d sh /checks/frontend-check.sh
```

Launcher **PASS**, exit0. Helper copies frontend source into a disposable directory; source node_modules не меняется. Script preserved in evidence.

| Actual command | Result |
|---|---|
| `npm ci --no-audit --no-fund` | PASS |
| `npm run lint` | PASS |
| `npm run typecheck` | PASS |
| `npm test` | **PASS23**,4files,1.17s |
| `npm run build` | PASS; Vite145ms (TypeScript также прошёл) |
| `npx playwright install --with-deps chromium` | PASS |
| `npx playwright test` | **PASS7**,4.5s; mobile360px/web1280px fixtures, manual/denied scanner |

Evidence: [frontend.txt](docs/submission/evidence/frontend.txt), selected original stdout. Real MAX smoke **NOT RUN**.

### Docker / README walkthrough: cwd repository root

| Actual command | Result |
|---|---|
| `docker version --format '{{.Server.Version}}'` | PASS29.2.1 |
| `docker compose version --short` | PASS5.1.0 |
| `docker compose config --quiet` | PASS |
| `docker compose build` | PASS; measured14.3408841s, cached bases/layers, not fresh cold build |
| `docker compose up --build -d --wait --wait-timeout 120` | PASS; fresh project/volume, migration/seed completed, backend healthy |
| `docker compose ps` | PASS; backend/postgres healthy, worker running |
| `curl.exe --fail http://127.0.0.1:8000/health` | PASS200/status ok |
| `curl.exe --fail http://127.0.0.1:8000/ready` | PASS200/status ready |
| `docker compose exec -T backend python -m alembic current` | PASS0003_worker(head) |
| `docker compose exec -T backend python -m alembic upgrade head` | PASS, idempotent |
| `docker compose exec -T backend python -m mesto_est.demo seed` | PASS, same run |
| `docker compose exec -T backend python -m mesto_est.demo status` | PASS before/after/reset/restart; expected counters |
| `docker compose exec -T backend python -m mesto_est.demo scenario` | PASS twice on separate fresh runs; confirmed1/checked_in1/active_offers0/reused=true |
| `docker compose exec -T backend python -m mesto_est.demo reset --organization 3f3f7aea-e160-576a-9a7c-8b2bcd59ba9b` | PASS new run; confirmed1/waiting1/checked_in0 |
| `docker compose restart backend worker` | PASS; same run/counters persisted |
| `docker compose logs --tail=80 migrate backend postgres` | PASS; inspected safe logs |
| `curl.exe --fail --silent http://127.0.0.1:8000/openapi.json -o ../../work/m13/runtime-openapi.json` | PASS; parsed JSON equals checked-in export |
| `curl.exe --fail --silent http://127.0.0.1:8000/miniapp/ -o ../../work/m13/miniapp.html` | PASS static shell |
| `docker compose down` | PASS; volume retained |
| `docker compose up --build` | PASS actual foreground command after down; same run/session persisted, ready200 |
| `docker compose exec -T backend python -m mesto_est.demo reset --organization 3f3f7aea-e160-576a-9a7c-8b2bcd59ba9b --run-id 98c6eb35-dfbf-4418-8604-79e3bc76d986` | PASS twice; same run/session, no second reset effect |
| `docker compose down` / `docker stop mesto-m12-postgres` | PASS cleanup; no volume deletion |

M11 historical cold-build evidence44.73s after base pre-pull; M13 fresh measured14.34s uses cache. Both below PDF300s, but the M13 number is not represented as cold build.

### Contract / tools / lint: native, cwd backend

| Actual command | Result |
|---|---|
| `.venv/Scripts/python.exe -m uv pip compile pyproject.toml --extra dev --generate-hashes --output-file requirements.lock --python-version 3.12 --universal --quiet` | PASS; development validators pinned, runtime lock unchanged |
| `.venv/Scripts/python.exe -m pip install --require-hashes -r requirements.lock` | PASS native install |
| `.venv/Scripts/python.exe -m pip check` | PASS |
| `.venv/Scripts/python.exe ../scripts/export_openapi.py` | PASS, no DB/secrets required |
| `.venv/Scripts/python.exe ../scripts/verify_submission.py` | PASS OpenAPI standard/parity, YAML/check references/files |
| `.venv/Scripts/python.exe ../scripts/verify_submission.py --strict` | **Expected FAIL/exit2**: organizer schema, HTTPS URL, team identifier missing; guard works |
| `.venv/Scripts/python.exe -m pytest tests/test_openapi.py -q` | Initial expected RED3FAIL; final **PASS3**,0.84s |
| `.venv/Scripts/python.exe -m ruff check . ../scripts --config pyproject.toml` | Final PASS |
| `.venv/Scripts/python.exe -m ruff format --check . ../scripts --config pyproject.toml` | Final PASS111files including packaging tool |

### Secrets / workflow / presentation / source package

From repository root:

```powershell
docker run --rm -v "${PWD}:/repo:ro" -w /repo rhysd/actionlint@sha256:b1934ee5f1c509618f2508e6eb47ee0d3520686341fec936f3b79331f9315667 .github/workflows/ci.yml
docker run --rm -v "${PWD}:/repo:ro" ghcr.io/gitleaks/gitleaks@sha256:c00b6bd0aeb3071cbcb79009cb16a60dd9e0a7c60e2be9ab65d25e6bc8abbb7f dir /repo --config /repo/.gitleaks.toml --redact --no-banner
docker run --rm -v "${PWD}/../../work/m13/public-scan:/scan:ro" ghcr.io/gitleaks/gitleaks@sha256:c00b6bd0aeb3071cbcb79009cb16a60dd9e0a7c60e2be9ab65d25e6bc8abbb7f dir /scan --redact --no-banner
git check-ignore .env backend/.env frontend/.env frontend/dist/index.html
git check-ignore .env.example frontend/.env.example
.\backend\.venv\Scripts\python.exe scripts/package_submission.py
```

Results: actionlint **PASS**; both scans **PASS no leaks found** (tree and PDF/frontend separately); secret files/build ignored **PASS**; example files not ignored **PASS** (git exit1 expected for no match); packaging **PASS ZIP readback + SHA256**. Actual archive checksum in sidecar. `rg --files --hidden --no-ignore -g ".env" -g "*.pem" -g "*.key" -g "*.p12" -g "*.pfx" -g "!.git/**" -g "!backend/.venv/**" -g "!frontend/node_modules/**" -g "!reports/**"` found no source-scope private files (exit1=no matches).

Workspace-only PDF/diagram tools, exact commands:

```powershell
node <USER_HOME>/.codex/plugins/cache/openai-primary-runtime/pdf/26.909.11814/skills/pdf/container_tools/mark_artifact_operation_started.mjs --operation-kind create --expected-output-count 1 --output-format pdf
& '<USER_HOME>/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe' work/m13/create_pitch.py
& '<USER_HOME>/.cache/codex-runtimes/codex-primary-runtime/dependencies/native/poppler/Library/bin/pdftoppm.exe' -scale-to 1280 -png outputs/mesto-est/docs/submission/PITCH.pdf work/m13/pitch-pages/slide
node work/m13/verify_diagrams.mjs
```

All **PASS**:11PDF pages, rendered/contact-sheet+full-slide visual review;6Mermaid diagrams parse. PDF text extraction checked11pages and was scanned. Source generator/render tools are local artifact tooling, not runtime dependencies or required application launch steps.

### Nonpassing exploratory runs, resolved / honest boundaries

- First3OpenAPI tests failed as expected before metadata fix (missing security/ApiError/success schema).
- Intermediate Ruff: long metadata strings/import order/new packaging format failed; fixed. A diagnostic Ruff call from repo root (`.\backend\.venv\Scripts\python.exe -m ruff check backend scripts --config backend/pyproject.toml`) produced40import classification errors due cwd; no mass reformat done. Documented backend cwd command passes.
- Initial frontend helper copied nonexistent `frontend/e2e` and failed before tests; corrected to `browser-tests`/`smoke`. First Linux browser run without `CI=true` failed7cases because msedge absent; final explicit CI=true run passed7.
- Initial route verifier counted only top-level APIRoute and failed; fixed for FastAPI lazy routers, final23=23.
- Bundled `import fitz` failed ModuleNotFoundError; Poppler `.cmd` wrapper failed path resolution. Actual bundled `Library/bin/pdftoppm.exe` succeeded. A temporary work-only PyMuPDF install succeeded but was not needed for final rendering; not a project dependency.
- Первый source manifest с mapping filename→SHA256 дал15generic-api-key срабатываний на строки с именами api/auth файлов. Все231значения пересчитаны и совпали с SHA256 реальных файлов; это checksums, не credentials. Manifest изменён на отдельные поля path/sha256; scanner не отключён и allowlist не расширен, после изменения выполнен повторный scan.
- Foreground Compose TUI после проверки был прерван; attached process завершился exit1 после остановки, это не ошибка запуска. `docker compose down` успешно остановил/удалил только тестовые containers, volume сохранён.
- Early file reads for nonexistent `backend/tests/test_miniapp.py`/root conftest failed; actual files under tests/integration were then read. These were discovery failures, not application test failures.
- Дополнительная inline-проверка sidecar сначала использовала `Path('.').parent` и искала ZIP в корне repo вместо соседнего outputs. Исправлена на resolved absolute root; packaging tool изначально использовал корректный absolute path и успешно проверял ZIP readback.
- Public HTTPS smoke, real MAX smoke/mobile/web/camera, official DATA-API validator, remote GitHub Actions: **NOT RUN**. No equivalent local check is labelled remote PASS.

## RISKS

Live MAX/HTTPS provision and identities not supplied; platform camera varies; actual delivery can duplicate after crash. Pilot unconfirmed, only owned/allocated quota. API scale-out needs shared check-in limiter; operational backups/retention/alerts remain to configure. Public PDF first slide contains placeholders, not a finished private verification packet. Final version freeze must occur after authorized M14 checks.

## ORGANIZER INPUT REQUIRED

Official DATA-API schema/version/template/validator and accepted evaluator auth-refresh procedure. UNCONFIRMED is intentional and approved; no fabricated version. Team identifier/contacts and real account/access values also needed before final submission.

## DECISIONS

No new product features, domain rewrites, migrations, MAX deployment or token transmission. OpenAPI generated from real app with explicit metadata for manual auth/dict responses. DATA-API14checks validated locally without pretending an official evaluator standard. Archive+checksum is used because current Git has no HEAD/remote. Public/private verification materials separated.

## BLOCKERS

**M13: none** under the user's clarified acceptance criteria. External final-submission gaps are listed above and do not silently authorize M14.

## NEXT

Only after «Продолжай M14»: live MAX/HTTPS setup verification, mobile/web main flow, timed rehearsals, final addresses/private access and source freeze.

## REASONING

Для M14 рекомендован **PRO**: требуется проверить согласованную работу MAX, HTTPS, authorization, worker delivery и поведения нескольких клиентов. M13 остановлен на документации и локальной проверке.
