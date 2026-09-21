# MILESTONE REPORT — M16: официальный ответ организаторов

**20.09.2026 — mini-app подключили:** пользователь подтвердил подключение организаторами. Ожидание привязки снято; дальнейшая реальная проверка запуска B, signed initData/Bridge, pass/check-in и mobile/web — [текущий live report](M16_MAX_E2E_REPORT.md). Указания ниже об ожидании подключения отражают прежний этап; M16 целиком ещё не завершён.

Дата: **19.09.2026, 21:24–21:27 МСК**. **BEFORE ORGANIZER CONNECTION: PASS. AFTER ORGANIZER CONNECTION: NOT VERIFIED.** M16 целиком и final submission freeze ещё не завершены.

## MINI_APP_SUBMISSION_URL

**https://147.45.216.95/miniapp/**

Это один URL размещённого mini-app для официальной формы. Его проверили с компьютера пользователя через внешнюю сеть, не из VPS и не через localhost. HTTP 200, trusted TLS 1.3, IP SAN, production HTML/JS/CSS; SHA256 полученных файлов совпадают со сборкой работающего контейнера. [Внешняя проверка](docs/submission/evidence/m16-vps-submission-url.json).

## DONE

- **DATA-API SCHEMA STATUS: CONFIRMED FROM ORGANIZER REFERENCE.** Source: [https://gitverse.ru/stasnorman/example-data-api](https://gitverse.ru/stasnorman/example-data-api). Fresh fetch подтверждает прежний commit `8504a6d9b39e6f652bce689d96e88538d7541c6b`; `schemaVersion: "1.0"`. Полностью рассмотрены README, template/example/schema, example OpenAPI, validator, requirements/security/licence и inventory. Отдельного файла test dataset в reference нет; illustrative request bodies не скопированы в наше API.
- Наш DATA-API соответствует собственному OpenAPI: 14 проверок и cleanup используют существующие endpoints, реальные HTTP-коды и `X-Max-Init-Data`. Эталонный validator и strict project verifier **PASS**. 12 предупреждений про внешние inputs документированы; credentials не публикуются. [DATA-API verification](docs/submission/DATA_API_VERIFICATION.md).
- Подтверждён действующий собственный VPS **147.45.216.95 / 2 vCPU / 4 GB**: FastAPI, PostgreSQL, full worker, React production build, nginx HTTPS. Повторный deployment/rebuild не нужен: компоненты уже работают. DB/backend healthy, migrate exit 0, head `0003_worker`, worker heartbeat без `worker_failed` в проверенном интервале.
- Стандартный MAX Bot API работает: authenticated `GET /me` **200**, нужный bot username; `GET /subscriptions` **200**, ровно одна существующая subscription с нужными URL/update types. Повторная регистрация не выполнялась. Ранее доказанный real inbound/outbound flow подтверждается сохранёнными 35 inbox DONE / 40 outbox SENT.
- Production/DEV guards включены корректно; проверенные bot/webhook/DB secrets не найдены в production frontend. Amnezia **300/UDP**, x-ui **20530/TCP** сохранены. Запись B — CONFIRMED, подтверждённое место одно, check-in ещё 0.
- Новый официальный ответ принят как source of truth: hosting организаторы **не предоставляют**; отдельный hackathon API **не предоставляют**; user-hosted HTTPS URL передаёт пользователь **через официальную форму**, затем организаторы привязывают mini-app к выданному боту. Ссылку на форму не выдумываем и самостоятельно её не отправляем.

## FILES

- DATA-API.yaml: точная подтверждённая маркировка; формат 1.0 уже адаптирован, не заменён механически примером.
- README, SUBMISSION_CHECKLIST, LIVE_DEPLOYMENT_PLAN/REPORT, VPS_LIVE_DEPLOYMENT_REPORT и этот report: актуальное распределение ответственности и статусы.
- docs/MAX_BOT_OWNER_ACTION.md, docs/LIVE_MAX_VERIFICATION.md, docs/MAX_LIVE_SETUP.md, deploy/vps/README.md: URL/form handoff и BEFORE/AFTER checklist.
- Новые evidence: `m16-vps-submission-url.json`, `m16-vps-before-connection.json`.
- Application/domain/frontend source, migrations и OpenAPI не менялись. Новых product features нет.

## VERIFICATION

| BEFORE ORGANIZER CONNECTION | Результат |
|---|---|
| Public mini-app HTTPS / production bundle | **PASS**: внешний HTTP 200, trusted IP TLS, HTML/JS/CSS совпадают со сборкой контейнера |
| Backend `/health`, `/ready` | **PASS**: HTTP 200, PostgreSQL доступен |
| Runtime/OpenAPI parity | **PASS**, 23 operations |
| Webhook security | **PASS**: запрос без secret отвергнут 403 |
| User API security | **PASS**: anonymous `/api/me/bookings` отвергнут 401 |
| MAX token / standard API / webhook subscription | **PASS**, GET `/me` и `/subscriptions` 200; существующая корректная subscription |
| Real inbound/outbound bot interaction | **PASS ранее в этом M16**: реальные A/B действия, DB state и пользовательские подтверждения; сейчас read-only проверены persisted DONE/SENT. Новые сообщения/поддельные callbacks не отправлялись |
| Schema/validator и DATA-API/OpenAPI | **PASS**, версия 1.0, 14 checks + cleanup; это offline verification |

| AFTER ORGANIZER CONNECTION | Результат |
|---|---|
| Отправка URL через специальную форму | **NOT CONFIRMED — USER ACTION REQUIRED**. Ранее пользователь сообщал о передаче ссылки; отправка именно через форму не подтверждена |
| Привязка URL организаторами к боту | **NOT VERIFIED — ORGANIZER ACTION REQUIRED** |
| Mini-app launch из MAX | **NOT VERIFIED** после привязки; последний зафиксированный ответ до неё: «Нет мини-приложения для запуска» |
| Real signed initData / MAX Bridge | **NOT VERIFIED** |
| Полный mini-app mobile/web E2E | **NOT VERIFIED**; прежний MAX Web bot smoke не подменяет mini-app E2E |
| Pass UI / QR / manual short code / repeated check-in | **NOT VERIFIED LIVE** |
| Две полные репетиции / final submission freeze | **PENDING** |

### Реально выполненные команды

Из workspace задачи (служебные проверочные scripts находятся вне submission repository):

```powershell
& outputs/mesto-est/backend/.venv/Scripts/python.exe work/m16-vps/verify_submission_url.py
& work/m16-vps/ssh-venv/Scripts/python.exe work/m16-vps/remote.py work/m16-vps/diagnose-status.sh --timeout 45 --save-private
& work/m16-vps/ssh-venv/Scripts/python.exe work/m16-vps/remote.py work/m16-vps/before-connection.sh --timeout 50 --save-private
& outputs/mesto-est/backend/.venv/Scripts/python.exe work/m16-vps/publish_before_connection.py
```

Все финальные вызовы — **PASS, exit 0**. Fresh static validators из repository:

```powershell
& backend/.venv/Scripts/python.exe docs/submission/data-api-reference/validate_data_api.py DATA-API.yaml --schema docs/submission/data-api-reference/DATA-API.schema.json --openapi openapi.json
& backend/.venv/Scripts/python.exe scripts/verify_submission.py --strict
```

Оба — **PASS**. Reference fetch: `git -c credential.helper= fetch --depth=1 origin`; HEAD=FETCH_HEAD. Reference example также прошёл validator без warnings. Полная локальная business regression M14 повторно не запускалась: новых runtime изменений нет. Remote CI — NOT RUN.

Первый `before-connection.sh` завершился **FAIL** из-за единичного timeout Compose ps (25s). Повторная диагностика: тот же вызов 1.087s, daemon ping OK, load 0.39, available RAM 2834 MiB; причина не воспроизведена, сервисы не перезапускались. Две последующие ошибки scratch helper исправлены только в helper: доступ к SecretStr и SQL-связь CheckIn → Pass → Booking. Итоговый полный вызов PASS. Подробные безопасные данные: [before-connection evidence](docs/submission/evidence/m16-vps-before-connection.json).

## RISKS

- HTTPS проверен на момент запроса. Сертификат действителен до **25.09.2026 11:56 UTC**; renewal timer active, прежний dry-run PASS. Будущая доступность зависит от работающего VPS/renewal.
- Реальные MAX platform/Bridge/QR ограничения проверяем после attachment. Неподключённый mini-app не доказывает отказ MAX от IP URL.
- Live DATA-API потребует приватных свежих initData и отдельной тестовой session; текущая booking B не сбрасывается. Формат подтверждён, live исполнение ещё нет.

## DECISIONS

Собственный VPS — действующий hosting. Railway access, organizer VPS и separate hackathon API исключены из remaining blockers: их не ожидаем. Используются стандартные MAX Bot API и MAX Bridge; own backend остаётся тем же modular monolith. Секреты не выводятся, DEV auth не включается.

## BLOCKERS / NEXT

Реальные внешние действия:

1. Пользователь вставляет **MINI_APP_SUBMISSION_URL** выше в официальную форму хакатона.
2. Организаторы подключают URL к **t728_hakaton_max_bot**.
3. Реальные аккаунты A/B/Coordinator выполняют mobile/web E2E по [checklist](docs/LIVE_MAX_VERIFICATION.md).

После этого: real initData/Bridge, pass/check-in, контроль повторов, репетиции и final freeze. До прохождения этих проверок не заявляем M16 DONE / READY FOR SUBMISSION.

## REASONING

Рабочий HTTPS URL — deliverable участника, attachment — действие организаторов через форму. Эти этапы теперь явно разделены; отсутствие organizer infrastructure не является blocker. Внешняя HTTPS и read-only MAX/VPS проверки доказывают готовность URL к передаче, сохраняя реальные ограничения ещё не выполненного MAX mini-app E2E.
