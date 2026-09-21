# Место есть

**Возвращаем освободившиеся места в городские активности: от отмены одного участника до подтверждённого места другого внутри MAX.**

«Место есть» — сервис повторного распределения освободившихся мест в городских активностях с ограниченной вместимостью. Бот ведёт очередь и предлагает место, mini-app показывает запись и пропуск, координатор отмечает посещение.

**Приоритетный пользователь:** уже выбрал конкретную бесплатную или доступную активность, но мест нет; хочет получить освободившееся место без ручного мониторинга. Целевой сегмент — молодые жители российских городов 18–30 лет. **Вторая сторона:** организатор с ограниченной квотой, отменами и очередью желающих. **Первый планируемый пилот — Казань / Татарстан**, соглашение пока не подтверждено.

**Проблема:** после заполнения записи пользователь может вручную следить за отменами или писать организатору, а организатор — искать замену. Освободившееся место не всегда быстро переходит следующему желающему. Частота проблемы и ожидаемое снижение ручной работы — гипотезы для пилота. Продукт разделяет очередь и подтверждённое участие и управляет собственной/выделенной квотой.

**Почему MAX:** место освобождается асинхронно; уведомление превращает ожидание в короткое «Подтверждаю», затем доступны статус, пропуск и check-in. Реализация не является каталогом событий или системой продажи билетов. Product brief, B2B2C value и roadmap — [PRODUCT.md](PRODUCT.md).

## Deployment status

По проверкам **19–20.09.2026** приложение развёрнуто на собственном VPS: [бот MAX](https://max.ru/t728_hakaton_max_bot), [mini-app по HTTPS](https://147.45.216.95/miniapp/), [health](https://147.45.216.95/health), [OpenAPI](https://147.45.216.95/openapi.json). Mini-app подключена к боту организаторами. Организаторский hosting и отдельный hackathon API не предоставляются; используются стандартные MAX Bot API и Bridge.

- Реальная передача места A → B в боте — PASS; booking/offer/waitlist сверены с БД.
- Android: запуск mini-app, signed initData, пропуск, ручной check-in и повтор без дубля — PASS.
- MAX Web: запуск mini-app и использованный пропуск — PASS по ручному подтверждению пользователя. Остальные Web/check-in/camera проверки учитываются отдельно.
- Две непрерывные репетиции с замером, оставшиеся live error paths и final submission freeze ещё не завершены. M17 публикует текущую версию и не объявляет M16 полностью завершённым.

Границы доказательств — [M16 live report](M16_MAX_E2E_REPORT.md), технический baseline — [M14 report](FINAL_TECHNICAL_REPORT.md). Demo deployment не имеет заявленного SLA; статусы относятся к указанным датам.

**Редакция M15:** изменены только позиционирование и презентационные материалы. [M15_POSITIONING_REPORT.md](M15_POSITIONING_REPORT.md) фиксирует аудит. Архив, manifest и технический отчёт M14 сохранены как исторический snapshot: они не являются контрольными суммами обновлённых текстов M15. Нового технического или live PASS эта редактура не добавляет.

## Основной сценарий

A занимает единственное место; B ждёт. A отменяет запись, B получает предложение, подтверждает и открывает пропуск. Координатор проверяет QR или короткий код. Повторный accept/check-in возвращает существующий результат. Очередь **не является записью**.

Гончарный мастер-класс в Казани — demo case этого процесса. Масштабируется одно ядро booking/waitlist/offer/pass/check-in; адаптируются организации, площадки, сессии, квоты, координаторы и совместимые правила. План проверки: один оператор Казани → несколько организаций города → другие города Татарстана → организации других регионов. Набережные Челны и Альметьевск — потенциальные направления; договорённостей и подтверждённой переносимости пока нет. Подробные условия каждого шага — в PRODUCT.

## Один запуск

Ниже — автономный локальный DEMO. Действующий VPS с реальным MAX обслуживается отдельно: [VPS runbook](deploy/vps/README.md), [результаты M16](VPS_LIVE_DEPLOYMENT_REPORT.md).

Из корня repository, при работающем Docker Engine и Compose v2+ (Linux containers):

```sh
docker compose up --build
```

`.env` не нужен. Дождитесь healthy backend. В другом терминале:

```sh
docker compose ps
curl --fail http://127.0.0.1:8000/health
curl --fail http://127.0.0.1:8000/ready
docker compose exec -T backend python -m alembic current
docker compose exec -T backend python -m mesto_est.demo status
docker compose exec -T backend python -m mesto_est.demo scenario
```

На Windows используйте `curl.exe`, если `curl` — PowerShell alias. `/health` → `{"status":"ok"}`; `/ready` → `{"status":"ready"}` при доступной БД и актуальных migrations, иначе503. Сценарий заканчивается `confirmed=1`, `checked_in=1`, `active_offers=0`, `duplicate_checkin_reused=true`.

Это реальные PostgreSQL/domain transactions **без доставки в MAX**. `/miniapp/` отдаёт static shell; вне MAX он просит открыть приложение из MAX. Это не самостоятельный web login. Для интерактивной MAX-проверки нужен внешний контур ниже.

### Migrations / seed / reset

Compose: PostgreSQL healthy → `migrate` (`alembic upgrade head`) → `demo seed` → backend/worker. Exit0 у migrate/demo нормален. Сервисы не стартуют в обход migration dependency.

```sh
docker compose exec -T backend python -m alembic upgrade head
docker compose exec -T backend python -m mesto_est.demo seed
docker compose exec -T backend python -m mesto_est.demo reset --organization 3f3f7aea-e160-576a-9a7c-8b2bcd59ba9b
docker compose exec -T backend python -m mesto_est.demo status
```

Seed не обнуляет существующий run. Reset создаёт новый run/session, закрывает активные состояния только demo organization и сохраняет историю/CheckIn. Для повторения конкретного reset используйте одинаковый `--run-id <UUID>`; новый UUID означает новый reset. Production и real organization отвергаются. Перед повторной демонстрацией выполните reset.

### Stop / restart

```sh
docker compose restart backend worker
docker compose down
docker compose up --build
```

Named volume сохраняется; не добавляйте `-v`, если данные нужны. `Ctrl+C` завершает foreground запуск. Повторный up не сбрасывает разыгранный сценарий.

## Архитектура / components

Python3.12+, FastAPI, Pydanticv2, SQLAlchemy2/asyncpg, Alembic; PostgreSQL17.9; React/TypeScript/Vite. Modular monolith: participation, organizations, checkin, auth, messaging, integrations/max. Worker — отдельный процесс того же backend image. FastAPI отдаёт собранный frontend; Node нужен только при build. Redis/Celery отсутствуют.

Repository: `backend/src/mesto_est/` — API/domain/integrations/worker; `backend/migrations/` — Alembic; `backend/tests/` — unit/security/PostgreSQL/races; `frontend/src/` — MAX user/coordinator UI; `scripts/` — verification; `docs/submission/` — public technical package; `.github/workflows/` — CI. Полное дерево и ответственность модулей — ARCHITECTURE.md.

```text
backend/          API, domain services, worker, migrations, tests, Dockerfile
frontend/         React MAX mini-app, component and browser tests
deploy/           deployment templates and public CA trust anchor
docs/             design, verification and submission documentation
scripts/          reproducibility and contract verification
.github/          CI, CODEOWNERS, pull request template
compose.yaml      one-command offline local demo
openapi.json      exported real API contract
DATA-API.yaml     organizer-reference verification contract
```

```mermaid
flowchart LR
  U[User / coordinator] --> MAX[MAX bot + mini-app]
  MAX --> API[FastAPI]
  API --> DB[(PostgreSQL)]
  W[Worker] --> DB
  W --> M[MAX Bot API]
  M --> MAX
```

Занято/зарезервировано = CONFIRMED bookings + все ACTIVE offers ≤ capacity;
свободно = capacity − CONFIRMED − ACTIVE. Overdue offer удерживает reservation до атомарного expiration. Seat mutations сериализуются на EventSession. Outbox коммитится вместе с domain state; сбой MAX не откатывает booking. Network delivery at-least-once. Подробности — [ARCHITECTURE.md](ARCHITECTURE.md).

## MAX integration / real vs demo

Реализованы webhook→durable inbox→thin bot handler→service, MAX HTTP transport/outbox/retries, Bridge/initData validation, user pass и coordinator UI. Официальные источники — [MAX_CURRENT.md](docs/submission/MAX_CURRENT.md).

Для собственного live-развёртывания нужны MAX bot/token, HTTPS mini-app URL `/miniapp/`, webhook `/integrations/max/webhook`, подписка, реальные A/B/coordinator identities и membership. Worker запускается без `--expiration-only`. [Checklist](docs/LIVE_MAX_VERIFICATION.md) перечисляет URL, env names, provisioning и доказательства существующего deployment. **Не добавляйте MAX credentials в offline Compose:** DEMO_MODE guard это запрещает. Public [handoff template](docs/submission/PRIVATE_HANDOFF_TEMPLATE.md) пуст; реальные значения передаются закрыто.

REST принимает `X-Max-Init-Data` с подписанной строкой MAX Bridge, проверяет HMAC/freshness/owner. Нет password login/JWT endpoint или доверенного arbitrary `user_id`. Coordinator authorization — backend. DEV auth выключен в production/Compose; допустим только native loopback development с фиксированной identity.

| Demo object | Synthetic data |
|---|---|
| Organization | Парки Казани — DEMO |
| Venue | Творческий павильон — DEMO |
| Session | Гончарный мастер-класс, capacity=1, начало через сутки после reset |
| A / B / Coordinator | MAX IDs 900000000001 / 900000000002 / 900000000003 |
| Initial state | A CONFIRMED, B WAITING; coordinator membership |

Названия не означают соглашение с площадкой. [Test dataset](docs/submission/test-data.json) содержит стабильные IDs и правила динамических IDs. Local DB/domain/pass/check-in/expiration реальны; MAX delivery выключен. Тесты подменяют внешний MAX HTTP transport. Timepad/Добро.рф не используются.

## Requirements / ports / dependencies

- Docker Engine/Compose с `service_completed_successfully`, интернет для initial image/package download, свободный loopback8000. Build budget задания ≤300s без первого pull base images; фактический замер в отчёте.
- Native: Python3.12+ (CI3.12.12), Node24.18.0/npm, PostgreSQL17.9.
- Host `127.0.0.1:8000` → API/static frontend. `DEMO_PORT` меняет host port. PostgreSQL5432 только во внутренней Compose network. Worker порт не открывает. Native Vite dev server5173.
- Python runtime lock `backend/requirements-runtime.lock`; test/tools lock `backend/requirements.lock` с hashes. Frontend `frontend/package-lock.json`. Base images pinned digest. MAX Bridge — внешний официальный CDN, не offline dependency.

## Environment

Образец `.env.example` не содержит рабочих secrets. Native backend читает корневой `.env` или environment; Compose использует явную изолированную конфигурацию.

| Variable | Purpose / default |
|---|---|
| DATABASE_URL | Обязательный PostgreSQL URL native backend/worker; secret |
| APP_ENV / DEMO_MODE | production / false; Compose development / true |
| HOST / PORT / DEMO_PORT | native127.0.0.1 / 8000; Compose host port8000 |
| LOG_LEVEL | INFO; timestamp/level/request_id/event, без bodies/tokens/SQL |
| DB_CONNECT_TIMEOUT_SECONDS / DB_POOL_TIMEOUT_SECONDS | 3 / 2 |
| DB_STATEMENT_TIMEOUT_MS / READINESS_TIMEOUT_SECONDS | 5000 / 5 |
| OFFER_TTL_SECONDS | 1200 |
| MAX_BOT_TOKEN / MAX_WEBHOOK_SECRET | Пусто; для live bot. Только webhook secret ограничен32–256 URL-safe chars; bot token выдаёт MAX |
| MAX_BOT_USERNAME / MAX_CA_BUNDLE | Пусто; bot return link / PEM CA bundle |
| WORKER_MAX_ATTEMPTS / WORKER_LEASE_SECONDS | 8 / 60 |
| WORKER_DELIVERY_TIMEOUT_SECONDS / WORKER_BATCH_SIZE / WORKER_TICK_SECONDS | 20 / 20 / 1 |
| DEV_AUTH_ENABLED / DEV_AUTH_SECRET / DEV_MAX_USER_ID | false / пусто / пусто; native isolated local development |

### Required / safe examples / component

Значения в этой таблице — только безопасные defaults/placeholders. `operator-supplied` не является действующим credential.

| Name | Required | Safe example | Component |
|---|---|---|---|
| DATABASE_URL | Да для native; Compose задаёт сам | `postgresql://user:operator-supplied@localhost/mesto_dev` | API, worker, Alembic, CLI |
| APP_ENV | Optional | `production` | API/worker/CLI safety |
| DEMO_MODE | Optional | `false` | Offline demo CLI |
| DEV_AUTH_ENABLED | Optional | `false` | API auth |
| DEV_AUTH_SECRET | Только при DEV auth | пусто | API, local developer input; не frontend bundle |
| DEV_MAX_USER_ID | Только при DEV auth | пусто | API fixed local identity |
| MAX_BOT_TOKEN | Только live MAX auth/worker | пусто | API/worker, не frontend |
| MAX_WEBHOOK_SECRET | Только live webhook | пусто | API/subscription operator |
| MAX_BOT_USERNAME | Optional | пусто | API return-to-bot link |
| MAX_CA_BUNDLE | Optional, если trust store требует CA | пусто | MAX HTTP client |
| HOST | Optional | `127.0.0.1` | API bind/guards |
| PORT | Optional | `8000` | API |
| DEMO_PORT | Optional | `8000` | Compose host mapping |
| LOG_LEVEL | Optional | `INFO` | API/worker |
| DB_CONNECT_TIMEOUT_SECONDS | Optional | `3` | DB adapter |
| DB_POOL_TIMEOUT_SECONDS | Optional | `2` | DB adapter |
| DB_STATEMENT_TIMEOUT_MS | Optional | `5000` | DB adapter |
| READINESS_TIMEOUT_SECONDS | Optional | `5` | API readiness |
| OFFER_TTL_SECONDS | Optional | `1200` | Domain service/worker |
| WORKER_MAX_ATTEMPTS | Optional | `8` | Delivery worker |
| WORKER_LEASE_SECONDS | Optional | `60` | Worker queue claim |
| WORKER_DELIVERY_TIMEOUT_SECONDS | Optional | `20` | Worker HTTP budget |
| WORKER_BATCH_SIZE | Optional | `20` | Worker |
| WORKER_TICK_SECONDS | Optional | `1` | Worker |
| VITE_DEV_AUTH | Optional; production build rejects1 | `0` | Native Vite only, frontend/.env.example |
| TEST_DATABASE_URL | Да для complete tests | isolated PostgreSQL database ending `_test` | pytest, never production |
| CI | Для Chromium browser tests на Linux | `true` | Playwright selection |

## Native local development

Для работы без Docker нужны собственная локальная PostgreSQL и Python environment. Из корня создайте venv и установите зависимости:

```sh
python -m venv backend/.venv
```

Активируйте venv (`source backend/.venv/bin/activate` на Linux/macOS, `backend/.venv/Scripts/Activate.ps1` в PowerShell), скопируйте `.env.example` в `.env` и задайте в закрытом `.env` `DATABASE_URL` своей локальной БД. Для разработки используйте `APP_ENV=development`, сохраняя `HOST=127.0.0.1` и `DEV_AUTH_ENABLED=false`.

```sh
cd backend
python -m pip install --require-hashes -r requirements.lock
python -m pip install --no-deps --no-build-isolation -e .
python -m alembic upgrade head
python -m mesto_est
```

Отдельный frontend dev server: из `frontend` выполните `npm ci --no-audit --no-fund`, затем `npm run dev`. Vite использует backend на loopback8000. Полный offline domain demo проще запускать основной Compose-командой; работа с MAX требует подписанного запуска и своего закрытого live-контура.

## API / technical verification package

[OpenAPI3.1](openapi.json) также доступен `/openapi.json` и `/docs`. [DATA-API.yaml](DATA-API.yaml) описывает реальные операции в формате DATA-API 1.0, предоставленном организаторами; `api.baseUrl` — действующий HTTPS API. [Runbook](docs/submission/DATA_API_RUNBOOK.md) описывает 14 последовательных проверок, отдельную тестовую session, роли, переменные и завершающую отмену этой session. [DEMO](DEMO.md), [PRODUCT](PRODUCT.md), [PITCH](PITCH.md), [PDF](docs/submission/PITCH.pdf).

**DATA-API SCHEMA STATUS: CONFIRMED FROM ORGANIZER REFERENCE.** Организаторы предоставили [example-data-api](https://gitverse.ru/stasnorman/example-data-api); исходник зафиксирован на commit `8504a6d9b39e6f652bce689d96e88538d7541c6b`, schemaVersion **1.0**. Схема и эталонный validator сохранены в `docs/submission/data-api-reference/` вместе с лицензией и provenance. [Результаты проверки](docs/submission/DATA_API_VERIFICATION.md): upstream validator — **PASS**, exit 0, 12 предупреждений о внешних inputs; verifier `--strict` — **PASS**, 23 OpenAPI operations, 14 checks + 1 cleanup; **7 targeted tests PASS** на отдельной локальной PostgreSQL. Структурный validator не выполняет HTTP-запросы. **Live authenticated DATA-API scenario: NOT VERIFIED**. Исторический `UNCONFIRMED` в M13/M14 отражает состояние до получения образца.

## Tests / documentation verification

Установите backend в virtual environment; из `backend`:

```sh
python -m pip install --require-hashes -r requirements.lock
python -m pip install --no-deps --no-build-isolation -e .
python -m pip check
python -m ruff check . ../scripts --config pyproject.toml
python -m ruff format --check . ../scripts --config pyproject.toml
python -m pytest -q
python ../scripts/export_openapi.py
python ../scripts/verify_submission.py
```

Полный pytest требует `TEST_DATABASE_URL` отдельной disposable PostgreSQL DB с суффиксом `_test`. Fixtures очищают **все таблицы этой DB**; SQLite/Compose demo DB не подходят. CI example: `postgresql+asyncpg://ci:ci-local-only@127.0.0.1:5432/mesto_ci_test`. Windows venv executable: `.venv/Scripts/python.exe`; Linux `.venv/bin/python`.

Из `frontend`. Перед browser-командами на Linux задайте `export CI=true`
(PowerShell: `$env:CI='true'`): выбирается устанавливаемый Chromium; без CI конфигурация выбирает локальный msedge.

```sh
npm ci --no-audit --no-fund
npm run lint
npm run typecheck
npm test
npm run build
npx playwright install --with-deps chromium
npx playwright test
```

Playwright использует fixtures, не live MAX. Windows host имел ограничение запуска Chromium; Linux/CI-equivalent проверен в отчёте. Workflow `.github/workflows/ci.yml` использует реальный PostgreSQL. Фактический статус нового public CI фиксируется в [M17 release report](M17_GITHUB_RELEASE_REPORT.md).

Verifier выполняет offline schema/semantic validation через эталонный upstream validator, проверяет OpenAPI standard/parity, DATA-API references, параметры, auth placeholders и HTTP-коды. `--strict` проверяет полноту submission configuration; успешный exit не подтверждает live readiness или выполнение authenticated HTTP-сценария. Отдельная upstream-команда и фактические результаты — в [DATA-API verification](docs/submission/DATA_API_VERIFICATION.md).

## Known limitations

- Demo data synthetic; pilot и соглашение с площадкой не подтверждены.
- Timepad integration отсутствует; Добро.рф integration отсутствует; payment отсутствует; Пушкинская карта отсутствует.
- Только собственная/выделенная квота, без синхронизации внешнего билетного оператора.
- Нет каталога событий/CRM/billing/advanced reports/внешнего импорта.
- Native scanner/камера и часть live failure paths ещё не проверены. Подтверждённые Android/Web шаги перечислены в deployment status выше; manual short code работает на Android.
- Offline Compose не доставляет MAX notifications; outbox допускает сетевой дубль после crash.
- Check-in rate limit process-local; для API scale-out нужен shared limiter. Production backups/retention/alerts требуют настройки.
- Worker обрабатывает expiration offers, но не планирует автоматический COMPLETED для всех sessions.

## Troubleshooting

| Symptom | Action |
|---|---|
| Docker daemon unavailable | Запустить Docker Desktop/Linux containers; `docker version` |
| Port busy | Изменить DEMO_PORT в `.env`, повторить up и использовать новый порт |
| `/ready`503 | `docker compose ps`; `docker compose logs --tail=80 migrate backend postgres`; проверить DB/migrations |
| migrate/demo nonzero | Исправить причину, повторить up; не обходить dependency |
| Старое demo после restart | Protected reset; не удалять volume |
| Mini-app shell / API401 | Открыть из настроенного MAX-бота; внешний browser не имеет initData |
| Auth expired | Закрыть и снова открыть mini-app, не менять auth_date вручную |
| Нет уведомлений local | Compose intentionally expiration-only; live transport требует отдельного контура по docs/LIVE_MAX_VERIFICATION.md |
| MAX TLS error | Актуальный официальный CA/MAX_CA_BUNDLE; не отключать TLS verification |
| Scanner unavailable / denied | Ввести 10-символьный код; допускается дефис после5символов |
| pytest требует URL | Отдельная PostgreSQL `_test` DB; тесты не silently skip |

Для диагностики передавайте request_id и безопасный error.code, без initData/pass token/webhook secret/password.

## Contributing

Проект открыт для вклада участников команды. Новые изменения принимаются через Pull Request. Фактический вклад отражается через Git history и [CONTRIBUTIONS.md](CONTRIBUTIONS.md).

Начните с Issues и [CONTRIBUTING.md](CONTRIBUTING.md). Обычные contributors работают через fork/branch и review; доступы к repository и production отдельно не предоставляются автоматически. Ответственный reviewer — [CODEOWNERS](.github/CODEOWNERS). Сообщения об уязвимостях — по [SECURITY.md](SECURITY.md).

## Hackathon context and authorship

Проект команды **reset** подготовлен для хакатона MAX. Капитан и основной разработчик — **Афанасенков Тимофей Игоревич**, по сведениям капитана. Подтверждённые направления работы, помощь Codex и границы индивидуальной атрибуции описаны в CONTRIBUTIONS.md. Формальный состав команды учитывается отдельно от авторства существующей версии; вклад первоначальных и новых участников добавляется по конкретным результатам.

Закрытые материалы организаторов и конфигурация доступа в публичную поставку не входят. [Public scope](docs/PUBLICATION_SCOPE.md) перечисляет разрешённые и исключённые материалы.

Open-source лицензия для собственного кода проекта не выбрана. Сохранены отдельные уведомления о лицензиях сторонних материалов; они не являются лицензией проекта. Решение о лицензии принимает владелец отдельно.
