# M16 — текущий запуск на компьютере

**Последующее направление:** пользователь поручил deployment на собственный VPS. Его отдельный аудит и текущий конфликт TCP 443 описаны в [VPS_LIVE_DEPLOYMENT_REPORT.md](VPS_LIVE_DEPLOYMENT_REPORT.md). Локальный runtime не является доказательством готовности VPS.

2026-09-18. По новой команде пользователя hosting выполняется локально; Railway не требуется для этого запуска. Product narrative M15 и application/domain code сохранены.

## Что работает сейчас

| Компонент | Адрес / состояние |
|---|---|
| API | `http://127.0.0.1:8088`; `/health` и `/ready` → 200 |
| Mini-app assets | `http://127.0.0.1:8088/miniapp/` → 200 |
| OpenAPI | `http://127.0.0.1:8088/openapi.json` → 200 |
| PostgreSQL | 17.11, только `127.0.0.1:55418`, отдельный persistent native data directory |
| Migrations | `0003_worker (head)` |
| Worker | Полный `python -m mesto_est.worker`; DB ticks идут |
| MAX bot identity | [t728_hakaton_max_bot](https://max.ru/t728_hakaton_max_bot), подтверждена настоящим GET `/me` → 200 |
| MAX subscriptions | Настоящий GET `/subscriptions` → 200, **0 подписок** на момент проверки |

`APP_ENV=production`, `DEV_AUTH_ENABLED=false`, `DEMO_MODE=false`. API без подписанного MAX initData возвращает 401. Открытая в обычном браузере mini-app требует запуска из MAX; arbitrary user_id или обхода авторизации нет.

**Bot response / webhook / MAX mini-app launch / mobile-web E2E: NOT VERIFIED.** Публичный HTTPS ingress пока не создан и подписка не зарегистрирована. Localhost доступен только этому компьютеру; MAX не может доставлять на него внешние события. Отдельно запрошено разрешение на временный публичный HTTPS-туннель. До ответа он не запускается.

## Почему запуск сейчас без Docker

Docker Desktop был выключен. При штатном запуске он завершился ошибкой `dockerInference` — недоступный старый AF_UNIX socket. Штатный `docker desktop stop --timeout 15` также не завершился вовремя. Автоматическая проверка отклонила попытку остановить процессы Docker и удалить этот socket (`blocked by policy`, подробности не предоставлены). Команда не выполнена, данные/тома Docker не удалены.

Вместо изменения состояния Docker использованы уже установленные локальные PostgreSQL и Python 3.12. Это те же backend, frontend build и worker. Native данные отделены от offline Docker-demo и от будущего Docker live volume. Они **не синхронизируются автоматически**. Не запускайте оба варианта на одном порту и не считайте переключение переносом БД.

## Private configuration и CA

Private directory находится вне repository: `../../work/m16-local/private` относительно корня проекта. Windows ACL разрешает доступ текущему пользователю; секреты не печатаются и не включаются в submission.

- `application.env`: настоящий bot token, webhook secret, private DB URL и обычные runtime settings.
- `postgres.env`: отдельные случайные DB credentials.
- `compose.env`: только пути к предыдущим файлам и локальный HTTP port.
- `pgdata/`: native PostgreSQL storage.
- `native-processes.json`: PID запускающих процессов и локальные порты, без secrets.
- `startup.log`, `backend.log`, `worker.log`, `postgres.log`: закрытые operational logs.

Не выполнять `docker compose config` без `--quiet`: полный вывод раскрывает env. Не печатать содержимое private env и не сохранять raw initData. Bot token, опубликованный ранее в чате, рекомендуется перевыпустить перед окончательной передачей; закрытая конфигурация позволяет заменить его без изменения code. Текущий token принят API на момент проверки.

Первый outbound TLS handshake не прошёл с default trust. Подключён [публичный официальный CA bundle](deploy/certs/README.md) через существующий `MAX_CA_BUNDLE`; TLS и hostname validation сохранены. После этого настоящий GET `/me` успешно выполнен. Системное хранилище доверия Windows не менялось.

## Команда native запуска

Из корня repository, при существующих private env и portable PostgreSQL:

```powershell
backend/.venv/Scripts/python.exe scripts/start_local_max.py --private-dir ../../work/m16-local/private --postgres-bin ../../work/m1/pg/pgsql/bin
```

Скрипт создаёт отдельный cluster при первом запуске, применяет migrations, проверяет heads, затем запускает API и full worker скрытыми background processes. Frontend `dist` уже построен ранее; если его нет, сначала `npm --prefix frontend ci`, затем `npm --prefix frontend run build`.

Скрипт намеренно отказывает при существующем `native-processes.json`, чтобы повтор команды не создал ещё один runtime. Перед повторным запуском необходимо сверить сохранённые PID с командными строками процессов, завершить **только этот** API/worker и остановить его PostgreSQL через `pg_ctl -D <этот-private-dir>/pgdata -m fast stop`. После подтверждённой остановки удалить только `native-processes.json` и повторить команду. Не удалять `pgdata/`, credentials или чужие processes. Автозапуск после перезагрузки Windows сейчас не настроен; сон/выключение компьютера остановит доступность решения.

## Подготовленный Docker-вариант

После отдельного восстановления Docker можно использовать ту же архитектуру с private env и **отдельным** Docker volume:

```powershell
docker compose -f compose.local-max.yaml --env-file ../../work/m16-local/private/compose.env config --quiet
docker compose -f compose.local-max.yaml --env-file ../../work/m16-local/private/compose.env up --build -d
docker compose -f compose.local-max.yaml --env-file ../../work/m16-local/private/compose.env ps
```

Сейчас выполнена только проверка Compose-конфигурации (`config --quiet`, PASS); Docker build/start этой конфигурации **NOT RUN — DOCKER ENGINE UNAVAILABLE**. Не переносить этот статус на работающий native runtime. Не выполнять `down -v`, если нужны сохранённые данные.

## Данные и следующие действия

Это новая отдельная БД без synthetic MAX user IDs. Offline `mesto_est.demo seed/reset` сюда не запускались. Для реального сценария ещё нужны DEMO organization/venue/session и подлинные роли A/B/Coordinator, полученные через настоящие bot/mini-app действия. Нельзя выдавать bot user_id за identity координатора.

После разрешения HTTPS ingress: создать адрес, проверить TLS/health, зарегистрировать webhook с уже сохранённым secret, проверить start/callback и ответ worker. Затем прикрепить mini-app к тому же боту; это может потребовать оператора, выдавшего token. Только после real initData/ролей пройти A cancel → B offer/accept → pass/check-in на mobile/web. Наличие token и успешного GET `/me` не доказывает эти этапы.

## Verification evidence

- [MAX identity/subscription probe](docs/submission/evidence/m16-local-max-probe.json).
- [CA provenance and TLS verification](docs/submission/evidence/m16-local-ca-verification.json).
- [Local runtime/security checks](docs/submission/evidence/m16-local-runtime.json).

Фактически запущенные команды также перечислены в дополнении к [LIVE_DEPLOYMENT_REPORT.md](LIVE_DEPLOYMENT_REPORT.md). Final submission freeze остаётся отложенным до live acceptance.
