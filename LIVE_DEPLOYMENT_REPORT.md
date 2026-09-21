# MILESTONE REPORT — M16

> Public edition M17: machine home paths and live object/request IDs were redacted where present; original verification outcomes and timestamps are preserved. `PRIVATE-LIVE-REF-*` values are publication labels, not API inputs.

**20.09.2026 — mini-app подключили:** пользователь подтвердил подключение организаторами. Ожидание привязки снято; дальнейшая реальная проверка запуска B, signed initData/Bridge, pass/check-in и mobile/web — [текущий live report](M16_MAX_E2E_REPORT.md). Указания ниже об ожидании подключения отражают прежний этап; M16 целиком ещё не завершён.

## Официальный ответ организаторов — текущий статус 19.09.2026

**BEFORE ORGANIZER CONNECTION: PASS.** Один проверенный извне URL для формы: **https://147.45.216.95/miniapp/**. Hosting — собственный VPS; стандартные MAX Bot API/Bridge. Railway access, organizer VPS и отдельный hackathon API **не ожидаются и не являются blockers**. DATA-API SCHEMA STATUS: **CONFIRMED FROM ORGANIZER REFERENCE**, [source](https://gitverse.ru/stasnorman/example-data-api), версия 1.0.

Пользователь отправляет URL через официальную форму, организаторы прикрепляют его к боту, затем реальные аккаунты выполняют MAX mini-app mobile/web E2E. **AFTER ORGANIZER CONNECTION: NOT VERIFIED**; final freeze pending. Полные фактические команды/результаты: [M16_ORGANIZER_UPDATE.md](M16_ORGANIZER_UPDATE.md). Ранние ограничения ниже — исторические.

## DATA-API 1.0 — 19.09.2026

Схема и validator получены по ссылке организаторов; **PASS offline** и **7 targeted PostgreSQL/OpenAPI tests PASS**, 14 checks + cleanup. [Команды и evidence](docs/submission/DATA_API_VERIFICATION.md). Отсутствие schema больше не открытый input. Live authenticated DATA-API scenario и полный mini-app E2E не заявляются выполненными. Runtime/business logic и текущая live booking B не изменялись.

## Актуальный VPS этап 2026-09-18/19

Собственный VPS: `https://147.45.216.95`; backend/PostgreSQL/full worker запущены. Production IP-сертификат Let's Encrypt проверен извне без insecure flags. MAX принял webhook IP URL (`200`, `success=true`), реальные сообщения и ответы подтверждены пользователем. Подключение mini-app требует владельца `t728_hakaton_max_bot`: у пользователя нет этого бота в кабинете MAX для бизнеса. Полный текущий статус — [VPS_LIVE_DEPLOYMENT_REPORT.md](VPS_LIVE_DEPLOYMENT_REPORT.md); ниже исторические local/Railway этапы.

## Дополнение 2026-09-18 — локальный hosting по новой команде

**LOCAL RUNTIME RUNNING; LIVE MAX E2E STILL NOT VERIFIED.** API/mini-app: `http://127.0.0.1:8088`; PostgreSQL17.11 на localhost55418; полный worker запущен. Настоящие GET `/me` и GET `/subscriptions` → **200**: бот [t728_hakaton_max_bot](https://max.ru/t728_hakaton_max_bot), subscriptions=0. Подключён официальный дополнительный CA с сохранением TLS verification. Token находится только в закрытой конфигурации вне repository.

Native запуск использует существующие Python/PostgreSQL на компьютере: Docker Desktop не стартует из-за служебного `dockerInference` socket. Автоматическая проверка отклонила команду остановки Docker и удаления socket с причиной `blocked by policy`; подробная причина не указана. Команда не выполнена. Через native runtime задача локального запуска выполнена без изменения данных Docker.

| Выполненная команда / проверка | Результат |
|---|---|
| `outputs/mesto-est/backend/.venv/Scripts/python.exe work/m16-local/probe_max.py` из task root | PASS: настоящий `/me` и `/subscriptions`, 200; только read-only API calls |
| `outputs/mesto-est/backend/.venv/Scripts/python.exe outputs/mesto-est/scripts/start_local_max.py --private-dir work/m16-local/private --postgres-bin work/m1/pg/pgsql/bin` | PASS: отдельный native cluster, migration `0003_worker`, API и full worker |
| HTTP `/health`, `/ready`, `/openapi.json`, `/miniapp/`, unauthenticated `/api/me/bookings` | PASS: 200 / 200 / 200 / 200 / 401 |
| `docker compose -f compose.local-max.yaml --env-file ../../work/m16-local/private/compose.env config --quiet` из repository | PASS: конфигурация валидна, secrets не выводились |
| Docker build/start | NOT RUN: Docker engine unavailable; исходные тома не затронуты |
| `backend/.venv/Scripts/python.exe -m ruff check scripts/start_local_max.py` из repository | PASS после исправления import ordering/explicit check/error handling |
| `backend/.venv/Scripts/python.exe -m ruff format --check scripts/start_local_max.py` | PASS после форматирования |
| `outputs/mesto-est/backend/.venv/Scripts/python.exe work/m16-local/verify_local.py` из task root | PASS: API/assets, schema, worker heartbeat; новая БД без users/inbox/outbox; 155 baseline files неизменны; configured secrets отсутствуют в source/dist/logs |

Первый запуск временного verification harness завершился FAIL из-за ошибочного имени таблицы `incoming_update` в самом harness. Имя сверено с model (`webhook_inbox`), исправлен только scratch script; повторная проверка PASS. Runtime/application schema не менялась.

Команды native smoke/security и точные результаты — [m16-local-runtime.json](docs/submission/evidence/m16-local-runtime.json); инструкция — [LOCAL_DEPLOYMENT.md](LOCAL_DEPLOYMENT.md). Обновления ограничены deployment script/config, CA и документацией; domain code, migrations, frontend source и продуктовое позиционирование не изменены.

**Pending:** разрешение на временный публичный HTTPS ingress; webhook registration/real events; mini-app attachment оператором; роли A/B/Coordinator и mobile/web E2E. Туннель не запущен, subscription не менялась, исходящих сообщений людям не отправлялось. Final freeze не выполнен. Ниже сохранён исторический отчёт подготовки 2026-09-16.

---

Дата: 2026-09-16.

## STATUS

**BLOCKED — LIVE MAX NOT FULLY VERIFIED.** Разрешённая подготовка без внешнего доступа завершена. Пользователь подтвердил отсутствие Railway/MAX-контура, реальных ролей и mobile/web test access. Это внешние prerequisites, не найденные дефекты кода.

Ни одного live PASS не заявлено. Final submission freeze не выполнен: нет фактических HTTPS/bot URL, live E2E и измеренного demo. Исторические M14 evidence/архив сохранены. Код приложения после M14/M15 не менялся; позиционирование M15 сохранено.

## DONE / FILES

- [LIVE_DEPLOYMENT_PLAN.md](LIVE_DEPLOYMENT_PLAN.md): topology, service settings, variables/secrets, migrations, worker, URL registry, provisioning, rollback, проверка и freeze sequence.
- [.railway/railway.ts](.railway/railway.ts), package/lock, tsconfig и README: текущий Railway IaC, backend + full worker + PostgreSQL; типы и offline evaluation проверены.
- [docs/MAX_LIVE_SETUP.md](docs/MAX_LIVE_SETUP.md): создание/получение бота, mini-app, актуальные четыре webhook events, TLS, роли и mobile/web checklist с официальными источниками.
- [docs/LIVE_MAX_VERIFICATION.md](docs/LIVE_MAX_VERIFICATION.md): текущий статус M16 и уточнение demo marker площадки.
- [m16-runtime-verification.json](docs/submission/evidence/m16-runtime-verification.json): реальные команды, exit codes и результаты локального deployment smoke.
- [m16-railway-intent.json](docs/submission/evidence/m16-railway-intent.json): локально вычисленный resource intent, **не результат Railway plan/apply**.
- [m16-source-audit.json](docs/submission/evidence/m16-source-audit.json): SHA256-сравнение с началом M16 и совпадение runtime image source с repository.

## DEPLOYMENT

| Item | Actual status |
|---|---|
| Provider | Railway, конфигурация подготовлена; account/project не предоставлены |
| Backend URL | NOT PROVIDED |
| Mini-app URL | NOT PROVIDED |
| Bot URL | NOT PROVIDED |
| Provider plan/apply/build/deploy | NOT RUN — EXTERNAL INPUT REQUIRED |
| Платные операции / cloud resources | Не выполнялись |

Секреты и URL не выдумывались. Production URL не подменён localhost. Railway CLI не установлен/не авторизован; установлен только отдельный SDK для локальной проверки конфигурации. Git remote/commit отсутствует; commit/push не выполнялись.

## LIVE RESULTS

Все `NOT VERIFIED` ниже означают **LIVE ENVIRONMENT REQUIRED**, а не FAIL кода.

| Проверка | Result | Что мешает проверке |
|---|---|---|
| HTTPS | NOT VERIFIED | Нет public domain/deployment и конечной TLS chain |
| DATABASE | NOT VERIFIED | Нет Railway PostgreSQL, persistence/backup/actual private connectivity |
| WORKER | NOT VERIFIED | Нет deployment и реального MAX token; outbox delivery live не запускалась |
| MAX WEBHOOK | NOT VERIFIED | Нет bot/secret/subscription/public ingress |
| MAX BOT | NOT VERIFIED | Нет bot/operator/test accounts |
| MINI-APP | NOT VERIFIED | Нет прикреплённого URL и настоящего запуска из MAX |
| AUTH | NOT VERIFIED | Нет реального signed initData этого бота |
| LIVE MAIN E2E | NOT VERIFIED | Не подготовлены контур и роли A/B/Coordinator |
| MOBILE | NOT VERIFIED | Нет доступного согласованного mobile MAX клиента |
| WEB | NOT VERIFIED | Нет доступного согласованного web MAX клиента |
| QR | NOT VERIFIED | Нет реального camera/capability/permission smoke |
| SHORT CODE FALLBACK | NOT VERIFIED | Нет live pass и coordinator role |
| DEMO | NOT RUN | Фактическое live время не измерено |
| REPEATABILITY | NOT RUN | Нет первого и повторного live прогонов |
| SECURITY | NOT VERIFIED live | Локальные guard tests и secret scan отдельно ниже |

## LOCAL READINESS VERIFICATION

Только проверки, относящиеся к M16. Полный domain/concurrency suite M14 заново не запускался. Docker smoke использовал существующий image `mesto-est-local:m11` (image ID `7353f6dc56ea`); его backend Python/migrations/runtime lock/ini сопоставлены с текущими файлами по SHA256. Новая deployment-конфигурация не входит в application image и не меняет business logic.

| COMMAND / ACTION | STATUS | ACTUAL RESULT |
|---|---|---|
| Из `backend`: `.venv/Scripts/python.exe -m pytest -q tests/test_settings.py tests/test_demo_settings.py tests/test_http.py tests/security/test_init_data.py tests/test_logging.py` | PASS | **54 passed in 6.11s**, exit 0; production/DEV/demo guards, HMAC/freshness/tampering, безопасные ошибки и logs |
| Из `.railway`: `npm.cmd install --package-lock-only --ignore-scripts --no-audit --no-fund` | PASS | Lock создан, exit 0 |
| Из `.railway`: `npm.cmd ci --ignore-scripts --no-audit --no-fund` | PASS | 9 packages, exit 0; SDK 3.11.0, TypeScript 6.0.3 |
| Из `.railway`: `npm.cmd run check` | PASS | `tsc --noEmit`, exit 0; повторено после PG17 pin |
| Node 24.18.0 offline evaluation `railway.ts` с `createRailwayContext({environment:"production"})` | PASS | Ровно 3 resources, правильные start/predeploy/build/root/flags; secret/database references, без credential values/API call |
| `docker buildx imagetools inspect ghcr.io/railwayapp-templates/postgres-ssl:17` | PASS | Проверен registry digest `f79fd6806f02297f206ce01258f287e4f93faea2a6a2aaaffc24fe684417f0fb` |
| `docker pull ghcr.io/railwayapp-templates/postgres-ssl:17@sha256:f79fd6806f02297f206ce01258f287e4f93faea2a6a2aaaffc24fe684417f0fb` | PASS | Образ получен по digest |
| Local isolated Docker PostgreSQL: `SHOW server_version;` | PASS | `17.11 (Debian 17.11-1.pgdg13+2)`; major совпадает с baseline17, patch отличается от локального M14 17.9 |
| В чистой local DB: `python -m alembic current --check-heads` | PASS — negative case | Exit **255**, `Database is not on all head revisions`; gate запрещает worker до миграций |
| API до migration: GET `/health`, GET `/ready` | PASS | **200 / 503** соответственно |
| `python -m alembic upgrade head` | PASS | Exit 0, миграции существующего code применились к выбранному PG image |
| После migration: `python -m alembic current --check-heads` | PASS | Exit 0, **0003_worker (head)** |
| API после migration: GET `/ready`, `/openapi.json`, `/miniapp/` из отдельного контейнера | PASS | **200 / 200 / 200**; webhook route в OpenAPI, asset prefix `/miniapp/assets/`; bind доступен по Docker network |
| GET `/api/me/bookings` без авторизации | PASS — negative case | **401** |
| OPTIONS `/api/me/bookings` с чужим Origin и preflight headers | PASS — negative case | **405**, нет `Access-Control-Allow-Origin`; не открыт wildcard CORS |
| POST `/integrations/max/webhook` без configured secret | PASS — negative case | **503**, fail-closed; не является проверкой реальной подписки |
| Full `python -m mesto_est.worker` без MAX token | PASS — negative case | Exit **1**, `configuration_invalid`; полный worker без token не запущен |
| SQL migration state/table count/business counts | PASS | `0003_worker`, 16 public tables, booking=0, outbox=0; business сценарий не создавался |
| Cleanup isolated smoke containers/network | PASS | Удалены только `m16-readiness-*`, temporary env files удалены; существующая demo DB не затронута |
| Gitleaks 8.30.1 current-tree scan с `.gitleaks.toml`, `--redact` | PASS | Exit 0, **no leaks found**; generated dependencies/caches исключены, source/tests сканируются |
| `& '<USER_HOME>/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe' work/m16/audit.py` из task root | PASS | 150 прежних technical files неизменны; 67 runtime image files совпадают с repository; M15 narrative/PDF и M14 archive/manifest сохранены; 20 локальных Markdown links проверены |
| Review текущего PDF и официальных MAX/Railway источников | COMPLETE | Требования и актуальные protocol/setup согласованы; это документационная проверка, не live smoke |

### Точные команды локального smoke

Из корня текущей задачи запущен временный verification harness:

```powershell
& '<USER_HOME>/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe' work/m16/verify_runtime.py
```

Его **полные фактически исполненные Docker command arrays**, expected/actual exit codes, HTTP/SQL outputs сохранены в `docs/submission/evidence/m16-runtime-verification.json`. Harness создавал случайные disposable local DB credentials в `work/m16/*.env`, не выводил значения и удалил эти файлы после проверки. Эти credentials не являются Railway/MAX inputs. `--internal` network не предоставлял выход наружу; никакие сообщения в MAX не отправлялись. Путь к временному env в evidence — запись факта исполнения, не готовый secret для повторного использования.

SDK evaluation из `.railway`:

```sh
node --experimental-strip-types --input-type=module -e 'import spec from "./railway.ts"; import {createRailwayContext,project} from "railway/iac"; import {writeFileSync} from "node:fs"; const value=await spec(createRailwayContext({environment:"production"}),project); if(value.resources.length!==3)throw Error("resource count"); writeFileSync("../docs/submission/evidence/m16-railway-intent.json",JSON.stringify(value,null,2)+"\n"); console.log("PASS: offline SDK evaluation; 3 resources; reference-only secrets; no provider API call");'
```

Gitleaks из task root (PowerShell):

```powershell
$scanRoot = (Resolve-Path 'outputs/mesto-est').Path
docker run --rm --mount "type=bind,source=$scanRoot,target=/repo,readonly" ghcr.io/gitleaks/gitleaks:v8.30.1 dir /repo --config /repo/.gitleaks.toml --redact --no-banner
```

Ожидаемые ненулевые exit/HTTP codes — успешно проверенные защитные отказы. Их нельзя выдавать за неудачную реализацию. Firecrawl CLI отсутствует, connector credits исчерпаны: использована разрешённая альтернатива — свежие официальные страницы через web/read-only HTTP; official IaC Markdown reference дополнительно прочитан напрямую. Это ограничение инструмента получения документации.

## DECISIONS / REASONING

1. Новый Railway IaC вместо legacy `railway.json`: текущая документация не допускает legacy для новых services. Только deployment tooling, frontend/runtime зависимости прежние.
2. Не обновлять PostgreSQL major из-за default SDK: явный официальный PG17 digest, фактический runtime 17.11 проверен локально. Provider provisioning volume/env/backup ещё требует live проверки.
3. Один public backend с включённой mini-app, один private full worker, private PostgreSQL. Нет отдельного frontend host, новых CORS origins, Redis или orchestrator.
4. Единственный migration writer — backend; worker predeploy только проверяет heads. Самостоятельного межсервисного ordering Railway не предполагается: DB → backend ready → worker.
5. Live DEMO данные создаются через bounded operator provisioning и существующие coordinator/bot actions; offline reset запрещён production guards. Повтор — новая DEMO session с сохранением истории.
6. Product narrative, app code, migrations и M14 baseline не переписывались. Final freeze отложен до выполнения live acceptance, старый архив не выдаётся за M16.

## DATA-API

- Base URL: **NOT PROVIDED**, существующий placeholder не заменён фиктивным HTTPS.
- Schema version: **UNCONFIRMED — WAITING FOR ORGANIZER**.
- Official schema/template/validator: **ORGANIZER INPUT REQUIRED**. Это отдельная неопределённость; не считать собственную проверку YAML официальной валидацией.

## REMAINING RISKS

- Target cloud execution ещё не проверено: IaC plan/apply, PostgreSQL private connectivity/persistence/backup, provider build, public domain и availability window.
- Outbound MAX TLS требует проверить реальную trust chain из конечного container. Если понадобится `MAX_CA_BUNDLE`, нужен доступный PEM, а не только переменная пути. TLS verification отключать нельзя.
- Eligibility/moderation/operator access реального MAX-бота может потребовать участия владельца/организатора. Самостоятельный startapp не доказывает, что пользователь начал диалог с ботом.
- Реальное initData, callback delivery, mobile/web Bridge и scanner/permission поведение не наблюдались; manual fallback также требует live проверки.
- Сохраняются ограничения M14: at-least-once внешняя доставка, bearer initData внутри freshness window, check-in rate limiter в одном API-процессе. Конфигурация использует одну API replica; live observability/restart ещё не доказаны.

## SUBMISSION BLOCKERS / NEXT

**EXTERNAL DEPLOYMENT / LIVE MAX VERIFICATION REQUIRED.** Не выполнены обязательные live acceptance из инструкции M16; нельзя заявлять готовность к сдаче. Нужны:

1. Доступ к отдельному Railway project/environment и согласованный тариф/бюджет (явное подтверждение, если требуется платная операция).
2. Реальный одобренный MAX bot URL/username, operator access к mini-app/subscriptions и закрытое место для `MAX_BOT_TOKEN`. Если стандартное создание недоступно — бот/оператор от организатора.
3. Размещение секретов в Railway/private config: `MAX_BOT_TOKEN`, `MAX_WEBHOOK_SECRET`; `DATABASE_URL` выдаёт provider. Значения не отправлять в чат. Фактический HTTPS origin появляется после deployment, его нужно будет сообщить/зафиксировать; CA — при необходимости.
4. Три согласованных аккаунта User A / User B / Coordinator, доступ к MAX mobile и web и время для реального интерактивного прогона. После появления доступа можно завершить deploy/provisioning/webhook/E2E, два и более timed repeat runs и новый submission freeze.

Инструкции для оператора полностью подготовлены; дополнительные product features не требуются. До появления этих inputs зависимая live-часть остановлена.

**M16 BLOCKED — LIVE MAX NOT FULLY VERIFIED.**
