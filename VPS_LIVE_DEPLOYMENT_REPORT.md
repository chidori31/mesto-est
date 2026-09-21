# MILESTONE REPORT — M16 FINAL VPS

> Public edition M17: machine home paths and live object/request IDs were redacted where present; original verification outcomes and timestamps are preserved. `PRIVATE-LIVE-REF-*` values are publication labels, not API inputs.

**20.09.2026 — mini-app подключили:** пользователь подтвердил подключение организаторами. Ожидание привязки снято; дальнейшая реальная проверка запуска B, signed initData/Bridge, pass/check-in и mobile/web — [текущий live report](M16_MAX_E2E_REPORT.md). Указания ниже об ожидании подключения отражают прежний этап; M16 целиком ещё не завершён.

## Официальный ответ организаторов — актуальное дополнение 19.09.2026

**MINI_APP_SUBMISSION_URL: https://147.45.216.95/miniapp/**. Внешняя проверка 18:24 UTC — PASS: trusted HTTPS, production HTML/JS/CSS, health/ready 200. Повторная проверка VPS/MAX 18:26 UTC — PASS: DB/backend healthy, worker работает, GET `/me`/`subscriptions` 200, одна корректная subscription. Текущая booking B CONFIRMED, Amnezia 300/UDP сохранена. [Команды и evidence](M16_ORGANIZER_UPDATE.md).

Hosting и отдельный hackathon API организаторами **не предоставляются**: own VPS + standard MAX Bot API/Bridge. Railway/organizer VPS/separate API исключены из remaining blockers. DATA-API SCHEMA STATUS: **CONFIRMED FROM ORGANIZER REFERENCE**, [source](https://gitverse.ru/stasnorman/example-data-api).

**BEFORE ORGANIZER CONNECTION: PASS. AFTER ORGANIZER CONNECTION: NOT VERIFIED.** Пользователь передаёт URL через официальную форму → организаторы привязывают к боту → реальные A/B/Coordinator проверяют mini-app, initData/Bridge, mobile/web и pass/check-in. Передача URL именно через форму ещё не подтверждена. Прежние указания о самостоятельном входе пользователя в настройки выданного бота заменены этим процессом. M16 DONE и final freeze не заявлены.

Дата: **2026-09-19 МСК** (операции 2026-09-18–19 UTC). **M16 BLOCKED: для продолжения проверки mini-app требуется действие владельца MAX-бота.** Это внешний доступ, не найденный дефект кода. VPS, trusted HTTPS, webhook и реальные ответы бота работают. **Ботовый A/B flow проверен: A отменил запись, B получил предложение и подтвердил место.** Mini-app/pass UI/check-in и final submission freeze ещё не выполнены.

## DONE / actual status

| Поле | Фактический результат |
|---|---|
| SERVER | `147.45.216.95`, Debian 12 bookworm x86_64, 2 vCPU, RAM 3915 MiB |
| SERVER AUDIT | **PASS** после разрешения конфликта 443; исходный конфликт и решение описаны ниже |
| DEPLOYMENT | **PASS** — nginx → FastAPI/static mini-app, PostgreSQL, отдельный full worker |
| PUBLIC URL | [https://147.45.216.95](https://147.45.216.95) |
| HEALTH | **PASS** — `/health` HTTP 200 |
| READY | **PASS** — `/ready` HTTP 200 с доступной PostgreSQL |
| POSTGRESQL | **PASS** — 17.9, internal network, persistent volume; restart сохранил запись и pass |
| MIGRATIONS | **PASS** — `0003_worker`, migration container exit 0 перед API/worker |
| WORKER | **PASS** — full worker, реальные webhook inbox DONE и outbox SENT |
| MINI-APP HTTP | **PASS** — `/miniapp/`, JS/CSS HTTP 200; это не запуск внутри MAX |
| MAX TOKEN | **VALID** — authenticated `GET /me` HTTP 200; значение закрыто |
| MAX API HOST | `https://platform-api2.max.ru`, проверенная TLS-связь из контейнера |
| MAX WEBHOOK | **PASS** — регистрация HTTP 200 и реальные входящие события |
| MAX IP URL COMPATIBILITY | **PASS для webhook**; mini-app settings **NOT VERIFIED** |
| MAX BOT REAL | **PASS** — start/status responses, callback записи, сохранённая booking |
| MAX MINI-APP URL | **BLOCKED — BOT OWNER ACTION REQUIRED**: реальный startapp возвращает «Нет мини-приложения для запуска»; значение URL в кабинете владельца недоступно |
| INIT DATA | **NOT VERIFIED** с реальным MAX payload; malformed header на live API отклонён 401 |
| USER A | **CANCELLED** в текущей session, pass отозван; первоначальная запись из предыдущей session сохранена отдельно |
| USER B | **CONFIRMED**, ровно одна booking и один неотозванный pass; offer ACCEPTED, waitlist FULFILLED, проверено 19.09 09:37:07 UTC |
| B /status + detail UI | **PASS** — пользователь предоставил два скриншота; текст подтверждённой записи, дата/площадка и detail согласуются с повторным DB snapshot 12:07:56 UTC |
| COORDINATOR | A имеет COORDINATOR membership только DEMO-организации; UI-проверка роли **NOT VERIFIED** |
| LIVE E2E | **PARTIAL** — real bot A cancel → B offer/accept **PASS**; mini-app → pass UI → check-in **NOT VERIFIED** |
| MOBILE | **NOT VERIFIED отдельно** — платформа подтверждённого пользователем bot smoke не зафиксирована |
| WEB | **Bot /status и callback/detail PASS** по пошаговой проверке B в MAX Web и подтверждению пользователя; mini-app, pass UI и check-in **NOT VERIFIED** |
| QR | **NOT VERIFIED LIVE** |
| SHORT CODE | **NOT VERIFIED LIVE**; локальные M14 результаты не подменяют live проверку |
| DEMO RUN 1 / RUN 2 | **NOT RUN**, время не измерено |
| FINAL ARCHIVE / SHA256 | **NOT CREATED** — требуется завершение live acceptance |

## SERVER AUDIT / сохранение Amnezia

Read-only audit: `2026-09-18T20:36:38Z`. Исходно: Docker `20.10.24+dfsg1`, без Compose; Xray занимал TCP 443, панель x-ui — TCP 20530 (также существовал 2096), `amnezia-awg2` — UDP 300; свободно 51 GiB. Каталоги `/opt/olcrtc`, `/opt/amnezia`, firewall и SSH оставлены на месте.

После явного разрешения владельца временно отключён только ранее занимавший TCP 443 inbound. Перед изменением сохранена закрытая резервная копия конфигурации; существующие VPN и панель продолжили работу. Точные настройки и инструкция отката находятся у владельца в закрытом операторском runbook и исключены из публичного repository.

После deployment и restart проекта проверены `ss -tulpen` и Docker inspect:

- **300/UDP сохранён**, Docker proxy PID 807/813, `amnezia-awg2` running, started `2026-09-15T21:21:36.394087247Z`, restart count **0**.
- **20530/TCP сохранён**, x-ui PID **8196**, как до изменений.
- 443 обслуживает nginx; backend доступен только на `127.0.0.1:8088`; 5432 не опубликован.
- Docker daemon не перезапускался, SSH policy/port/firewall не менялись; volumes и существующие данные не удалялись.

## TLS / renewal

| Поле | Результат |
|---|---|
| Certificate issuer | **Let's Encrypt YE2** |
| IP SAN | **147.45.216.95** |
| Trusted verification | **PASS**, внешний Python default trust и OpenSSL с `-verify_ip` / `-verify_return_error`, без insecure bypass |
| TLS / chain | TLS 1.3; сервер отдаёт chain из 4 сертификатов |
| Initial validity | `2026-09-18 19:56:10 UTC` → **`2026-09-25 11:56:09 UTC`**; renewal изменит даты |
| Staging issuance | **PASS**, отдельный staging config/work/log directory |
| Production issuance | **PASS**, Certbot **5.8.0**, webroot, `--ip-address`, `--required-profile shortlived` |
| Renewal dry-run | **PASS**, `--dry-run --run-deploy-hooks`, simulated renewal succeeded |
| Automated timer | **PASS**, enabled/active, каждые 4 часа + random delay ≤10 min, Persistent=true |
| Deploy hook | **PASS**, `nginx -t` → `systemctl reload nginx`; ручной systemd run Result=success, ExecMainStatus=0 |

Короткий срок IP-сертификата требует работающего timer и доступного HTTP-01 на 80. Dry-run проверяет renewal сейчас, но не доказывает будущую непрерывную доступность VPS. Account зарегистрирован без email; внешние expiry alerts не настроены.

Основание: [Let's Encrypt IP certificates GA, 160 часов](https://letsencrypt.org/2026/01/15/6day-and-ip-general-availability), [Certbot IP/webroot support](https://letsencrypt.org/2026/03/11/shorter-certs-certbot), [Certbot flags](https://eff-certbot.readthedocs.io/en/stable/man/certbot.html), [renewal/deploy hooks](https://eff-certbot.readthedocs.io/en/stable/using.html#renewing-certificates). Фактические даты/chain: [HTTPS evidence](docs/submission/evidence/m16-vps-https.json).

## MAX: точное доказательство принятия IP webhook

Authenticated `GET /me`: HTTP **200**, ожидаемый bot username. `GET /subscriptions` до изменения: `[]`. Выполнен официальный POST (токены исключены):

```http
POST https://platform-api2.max.ru/subscriptions
Content-Type: application/json

{
  "url": "https://147.45.216.95/integrations/max/webhook",
  "update_types": ["bot_started", "bot_stopped", "message_created", "message_callback"],
  "secret": "[REDACTED]"
}
```

HTTP **200**, response **`{"success":true}`**. Повторный GET подтвердил URL и набор типов. Иные subscriptions не удалялись, Long Polling не включался. [Registration evidence](docs/submission/evidence/m16-vps-max-webhook.json) фиксирует момент регистрации до human smoke; [subsequent live state](docs/submission/evidence/m16-vps-live-state.json) подтверждает реальные события после него.

Пользователь подтвердил ответы [бота](https://max.ru/t728_hakaton_max_bot): на «Старт» — инструкция отправить `/status`, на `/status` — «У вас пока нет записей или очередей. Откройте ссылку конкретного занятия». После открытия подготовленного deeplink и callback записи в БД **одна CONFIRMED booking и один pass**. На `2026-09-18T21:12:48Z`: inbox `bot_started DONE=1`, `message_created DONE=2`, `message_callback DONE=1`; outbox `SENT=5`; пользователей 1; check-in 0; waitlist/offer отсутствуют.

Требования HTTPS:443, certificate chain, webhook security сверены с [официальным POST /subscriptions](https://dev.max.ru/docs-api/methods/POST/subscriptions). URL mini-app прикрепляется через настройки бота в MAX для бизнеса по [официальной инструкции](https://dev.max.ru/docs/webapps/introduction). Пользователь сообщил, что бот принадлежит разработчикам MAX и отсутствует в его кабинете. **Ошибки отклонения IPv4 mini-app URL не наблюдалось; hostname-required не заявляется.**

## DEMO state и оставшаяся проверка

- Organization `PRIVATE-LIVE-SETUP-REF-001`: **Парки Казани — DEMO**, `is_demo=true`.
- Venue `PRIVATE-LIVE-SETUP-REF-002`: **Творческий павильон — DEMO**, synthetic demo location.
- Первоначальная session `PRIVATE-LIVE-REF-015`: **Гончарный мастер-класс**, capacity=1, status FULL после записи A; начало **19.09.2026 12:01 МСК**. В момент возобновления проверки время начала уже прошло; существующий time guard корректно закрывает join. Старая booking/pass сохранены.
- В `2026-09-19T09:13:45Z` перед новым live flow создана и опубликована новая DEMO session **`PRIVATE-LIVE-REF-002`**, capacity=1, начало **22.09.2026 12:30 МСК**. После подготовки: OPEN, confirmed=0, waitlist=0; запись A должен выполнить сам пользователь в боте.
- [Текущий deeplink занятия](https://max.ru/t728_hakaton_max_bot). [Evidence подготовки](docs/submission/evidence/m16-vps-future-session.json).
- **A записался через реальный бот.** Проверка `2026-09-19T09:30:20Z`: текущая session FULL, capacity=1, ровно одна CONFIRMED booking принадлежащая тому же A, один pass, check-in=0, waitlist/offer пусты. Пользователь подтвердил действие; PostgreSQL read-only snapshot подтверждает результат. [Evidence A booking](docs/submission/evidence/m16-vps-live-a-booked.json).
- **B вступил в очередь через реальный бот.** Проверка `2026-09-19T09:32:39Z`: A CONFIRMED=1, B WAITING=1, offers=0, session FULL/capacity=1. Очередь принадлежит другому участнику и текущей будущей session. [Evidence B join](docs/submission/evidence/m16-vps-live-b-waiting.json).
- **A отменил запись; B получил предложение.** Проверка `09:35:32Z`: A CANCELLED, B OFFERED, ровно один ACTIVE offer; пользователь сообщил о полученном сообщении. Deadline предложения `09:54:41Z` (12:54 МСК). [Evidence offer](docs/submission/evidence/m16-vps-live-b-offered.json).
- **B нажал «Подтверждаю».** Пользователь подтвердил действие; read-only snapshot `09:37:07Z`: A CANCELLED/pass revoked, B CONFIRMED с одним новым неотозванным pass, offer ACCEPTED, waitlist FULFILLED, current confirmed count=1 при capacity=1. Четыре domain outbox события (A booking, cancellation, offer, B booking) имеют SENT, attempts=1, сохранён external message ID. [Evidence принятия](docs/submission/evidence/m16-vps-live-b-accepted.json). UI пропуска/check-in этим не подтверждаются.
- **B `/status` и карточка занятия:** на двух пользовательских скриншотах — одна запись, «Вы записаны. Участие подтверждено», 22.09.2026 12:30 Europe/Moscow, DEMO venue. В detail кнопки «Не смогу прийти» и «Статус». Повторный read-only snapshot `12:07:56Z` подтверждает прежний корректный final bot state без дополнительных bookings. [Evidence со SHA256 скриншотов](docs/submission/evidence/m16-vps-b-status-screenshots.json); сами изображения остаются вложениями пользователя, не копировались в repository. OS/client version не определялись по внешнему виду.
- **Отдельный MAX Web smoke:** по инструкции пользователь открыл B в web.max.ru и отправил `/status`, подтвердил «Отображается занятие, всё окей». Затем нажал кнопку занятия и подтвердил ожидаемую карточку: «Открылась всё прям так как ты сказал» — участие подтверждено, кнопки «Не смогу прийти» и «Статус». **PASS для web /status и read-only callback/detail**. Browser version не записана; web mini-app/check-in E2E не заявляется. [Manual evidence](docs/submission/evidence/m16-vps-web-status.json).
- До user flow проведён закрытый operator bootstrap organization/venue/membership, создана и опубликована session через существующие coordinator handlers. Это не доказательство HTTP auth/initData. Перед fixture — приватный pg_dump. Fake MAX identities и DEV auth не использовались.
- Реальная запись A сделана callback бота, не прямой подменой business state.

Прямой запуск mini-app из реального MAX аккаунта B проверен: пользователь получил **«Нет мини-приложения для запуска»**. Это клиентская ошибка запуска; HTTP status не захватывался. [Exact evidence](docs/submission/evidence/m16-vps-miniapp-launch-blocked.json). Поле URL в кабинете владельца не проверялось, поэтому отказ принимать IPv4/требование hostname **не доказаны**. `presentation.py` создаёт только inline callback buttons: отсутствие inline «Пропуск» само по себе не дефект. Штатная кнопка запуска mini-app задаётся в настройках владельца бота; формат startapp и эти настройки повторно сверены 19.09 с [MAX introduction](https://dev.max.ru/docs/webapps/introduction).

Следующий шаг — владелец бота подключает mini-app и подтверждает сохранение либо сообщает точную ошибку: [готовый запрос владельцу](docs/MAX_BOT_OWNER_ACTION.md). Затем B повторно открывает mini-app/pass → Coordinator проводит check-in/manual fallback и повтор → проверка final DB state. DEV auth, внешний login или domain purchase для обхода этого шага не добавлялись.

Затем безопасно подготовить DEMO fixture и провести две репетиции 60–90 секунд. Не запускать offline `reset_demo` с production credentials и не обходить его guard. Live reset/rehearsal пока **NOT RUN**. Подготовка новой session использовала те же coordinator handlers и существующую membership, без изменения старых business rows, времени сервера, identities или application code; сами booking/join/cancel/accept выполняли реальные пользователи через MAX.

Readiness повторно HTTP 200 19.09; контейнеры healthy/running после 12 часов работы, Amnezia 300/UDP и x-ui 20530 сохранены. В агрегатах БД 09:11 UTC уже 2 реальных пользователя, inbox bot_started DONE=2, callbacks DONE=4, message_created DONE=4, outbox SENT=11; ни одной waitlist/offer. Эти дополнительные события не объявляются выполненным A/B flow.

Failure paths, требующие реальных ролей/UI (expired/stale callback, duplicate accept/check-in, invalid pass, unauthorized coordinator), **NOT VERIFIED LIVE**. Пользователю предложено повторить accept; он сообщил, что кнопка «Подтверждаю» исчезла из исходного сообщения после принятия. Повторный live request **NOT RUN — BUTTON NO LONGER AVAILABLE**, это наблюдение UI, а не доказательство выполненного duplicate accept. [User-report evidence](docs/submission/evidence/m16-vps-repeat-accept-ui.json). Отмена A и отзыв его pass подтверждены в текущем реальном flow. Malformed auth 401, anonymous bookings 401 и webhook без secret 403 проверены на live API. Проверки M14 не повторялись с нуля: application source не менялся.

## Deployment / security / resources

Source `/opt/mesto-est/source`; project `mesto-est-vps`; local image `mesto-est-vps:m16` (`1f32f122b95e`). PostgreSQL pinned baseline digest, volume `mesto-est-vps_postgres-data`; database network internal. Secrets: `/etc/mesto-est/{application,postgres}.env`, mode **600**, parent **700**, вне repository. MAX TLS CA bundle смонтирован read-only; TLS verification включён.

Compose **2.39.4**, официальный binary с проверенным SHA256, поверх сохранённого Docker Engine. nginx **1.22.1-9+deb12u10**. Production guards: `APP_ENV=production`, `DEV_AUTH_ENABLED=false`, `DEMO_MODE=false`. Backend/worker read-only FS, tmpfs, no-new-privileges, cap_drop ALL, bounded memory/log rotation. Browser получает только static build, same-origin API, без bot token. Secret values не найдены в application logs и frontend assets.

Restart PostgreSQL + backend + worker: **PASS**, booking/pass/migration snapshot идентичен до/после (`0ad83122601d0d6fc8504092338a6efdcc3ae30922169f077195269ec480e6c2`), readiness восстановлена. Это persistence smoke, не восстановление после потери volume. [Evidence](docs/submission/evidence/m16-vps-persistence.json).

Срез ресурсов `21:12:48 UTC`: RAM host **949 MiB used / 2965 MiB available**, swap 0; root disk **11 GiB used / 50 GiB available**. Worker **51.2 MiB / CPU 0.81%**, backend **61.36 MiB / 0.22%**, PostgreSQL **29.3 MiB / 0.21%**. Это краткий idle/smoke snapshot; **не peak во время полного E2E и не нагрузочный тест**. Для выполненного smoke ресурсы достаточны, заявлений о production scale нет.

## VERIFICATION — реально выполненные команды

На VPS, cwd `/opt/mesto-est/source`, если не указано иное:

```sh
docker compose -f compose.vps.yaml config --quiet
DOCKER_BUILDKIT=0 docker build --file backend/Dockerfile --tag mesto-est-vps:m16 .
docker compose -f compose.vps.yaml up -d --no-build
docker compose -f compose.vps.yaml ps --all
curl --fail --silent --show-error http://127.0.0.1:8088/health
curl --fail --silent --show-error http://127.0.0.1:8088/ready
nginx -t
/opt/mesto-est-certbot/bin/certbot renew --cert-name mesto-est-ip --dry-run --run-deploy-hooks --no-random-sleep-on-renew
systemctl start mesto-est-cert-renew.service
systemctl show mesto-est-cert-renew.service -p Result -p ExecMainStatus
systemctl is-enabled mesto-est-cert-renew.timer
systemctl is-active mesto-est-cert-renew.timer
ss -tulpen '( sport = :443 or sport = :300 or sport = :20530 or sport = :5432 or sport = :8088 )'
docker inspect --format '{{.State.Running}} {{.State.StartedAt}} {{.RestartCount}}' amnezia-awg2
```

**PASS**, exit 0. Clean image build **159 секунд**, включая initial image/dependency downloads; PostgreSQL pull и TLS setup не включены. Migrate выполнен Compose gate; frontend production build выполнен Dockerfile. Renewal выводит `nginx -t` success в stderr hook — это не ошибка renewal.

Из Windows task directory через credential-safe scratch runner (private logs вне repository):

```powershell
$env:PYTHONIOENCODING='utf-8'
& work/m16-vps/ssh-venv/Scripts/python.exe work/m16-vps/remote.py work/m16-vps/status.sh --timeout 35 --save-private
& work/m16-vps/ssh-venv/Scripts/python.exe work/m16-vps/publish-evidence.py
& work/m16-vps/ssh-venv/Scripts/python.exe work/m16-vps/remote.py work/m16-vps/prepare-future-session.sh --timeout 50 --save-private
& work/m16-vps/ssh-venv/Scripts/python.exe work/m16-vps/remote.py work/m16-vps/active-demo-state.sh --timeout 35 --save-private
```

Все проверки завершились **PASS**. Scratch `security-check.sh` проверил permissions/settings/logs/assets; `persistence.sh` сравнил снимки до/после команд Compose `stop worker backend`, `restart postgres`, `up -d --no-build`. SSH host key pinned TOFU; fingerprint `SHA256:FYH3fEvwdHRfzedBUs+fcT8iez4gvALDtqKnZWxWXtU`. Out-of-band provider comparison не заявляется. Первые попытки SSH без подходящего auth, scratch quoting/encoding и слишком строгий audit allowlist завершались FAIL; исправлен только verification harness. Итоговый source audit учитывает уже существовавший M16 local launcher отдельно от неизменённого M14 application code.

Из repository:

```powershell
docker compose -f compose.vps.yaml config --no-env-resolution --quiet
& backend/.venv/Scripts/python.exe scripts/verify_submission.py
```

**Исторический PASS до адаптации DATA-API 1.0**: Compose schema; OpenAPI standard/parity (23 operations), 14 DATA-API check structures, required files/11 pitch slides. Это **не** 14 live role-dependent checks и не официальный organizer validator. Свежие результаты новой редакции 1.0 отдельно приведены в дополнении ниже и [DATA-API verification](docs/submission/DATA_API_VERIFICATION.md).

## FILES / DATA-API / freeze

- Runtime configs: [compose.vps.yaml](compose.vps.yaml), [deploy/vps](deploy/vps/README.md) (nginx, renewal units/hook, rollback).
- Updated public status: README, DEMO, LIVE_DEPLOYMENT_PLAN/REPORT, docs/LIVE_MAX_VERIFICATION, FINAL_TECHNICAL_REPORT, FINAL_REQUIREMENTS_MATRIX, SUBMISSION_CHECKLIST, PITCH.md и DATA-API.yaml.
- DATA-API `api.baseUrl` — реальный HTTPS IP; **schemaVersion: 1.0 — organizer reference received 19.09.2026**. OpenAPI live matches source по ранее выполненной проверке. Полный ролевой HTTP-сценарий ждёт real initData и отдельной подготовленной тестовой session; текущая live booking B сохраняется.
- [Source audit до DATA-API 1.0](docs/submission/evidence/m16-vps-source-audit.json): исторические **146** protected files совпадали с M16 baseline; более ранний `scripts/start_local_max.py` совпадал с uploaded manifest. Для новой редакции [проверены 96 runtime/product файлов](docs/submission/DATA_API_VERIFICATION.md): backend source/migrations/locks, frontend, OpenAPI и PRODUCT неизменны. Submission tooling/tests/docs обновлены, local launcher получил lint/format correction без изменения поведения. Exact-value scan известных secrets — NO MATCHES; это не универсальный secret detector.
- `PITCH.pdf` и прежние M14/M15 archives — исторические, **не final M16 submission**. Deployment transport archive не объявляется финальным submission.
- Полного local regression rerun нет: deployment не менял application code. Remote CI / git push не выполнялись.

## DATA-API 1.0 — дополнение 19.09.2026

Организаторы предоставили [example-data-api](https://gitverse.ru/stasnorman/example-data-api); зафиксирован commit `8504a6d9b39e6f652bce689d96e88538d7541c6b`. Подтверждены `schemaVersion: "1.0"`, camelCase-поля, JSON Schema и эталонный validator. Их копии находятся в `docs/submission/data-api-reference/`; [runbook](docs/submission/DATA_API_RUNBOOK.md) содержит offline-команду и безопасные prerequisites HTTP-сценария.

14 основных шагов сохранены; cleanup использует существующий `POST /api/admin/sessions/{session_id}/cancel` только для отдельной согласованной тестовой session. Физическое удаление session не предусмотрено: audit/history остаются. Текущая live booking B и завершённый бот-сценарий не сбрасываются. Auth по-прежнему требует fresh signed MAX initData; новая схема не создаёт обхода авторизации.

**Verification новой редакции — PASS локально, 19.09.2026.** Эталонный upstream validator завершился exit 0 с 12 предупреждениями о внешних inputs; project verifier `--strict` подтвердил schema/semantics/OpenAPI parity: 23 operations, 14 checks + 1 cleanup. На отдельной локальной PostgreSQL 17.11 выполнены **7 targeted tests, 7 PASS за 2.94 с**, включая все 14 HTTP checks и cleanup через HTTPX ASGI + PostgreSQL; auth синтетическая. Команды и границы — [отчёт](docs/submission/DATA_API_VERIFICATION.md), [машинное evidence](docs/submission/evidence/m16-data-api-1.0.json). **Live authenticated DATA-API scenario: NOT VERIFIED**; эти результаты не подтверждают MAX mini-app/pass UI/check-in. Исторические M13/M14 `UNCONFIRMED`, архив и manifest сохранены; blocker неизвестной схемы закрыт.

## ORGANIZER INPUT STILL REQUIRED

1. **Владелец `t728_hakaton_max_bot`**: прикрепить mini-app URL и сообщить результат сохранения (точный validation error, если есть). Реальный пользователь уже получил «Нет мини-приложения для запуска». [Текст запроса](docs/MAX_BOT_OWNER_ACTION.md).

Запрос DATA-API template/schema/version/validator закрыт: предоставлен pinned source 1.0, см. дополнение выше. Открытым действием организатора остаётся привязка mini-app владельцем бота.

Организаторские Railway/VPS/API не нужны для работающего собственного VPS. Второй тестовый аккаунт может предоставить пользователь/команда — это не обязанность организаторов.

## NEXT / минимальные ручные действия

Передать владельцу бота следующий текст (самостоятельно сообщение не отправлялось):

> Для бота t728_hakaton_max_bot настройте URL мини-приложения: https://147.45.216.95/miniapp/ . MAX для бизнеса → Чат-боты → этот бот → ⋮ → Настройки → URL мини-приложения → кнопка «Открыть» → Сохранить. Подтвердите сохранение либо пришлите точный текст ошибки. Webhook уже работает на нашем VPS; менять его не требуется. Токен в ответ не присылайте.

После сохранения пользователь открывает mini-app **из MAX**, сообщает результат; дальше проверяется signed initData без его публикации. Второй реальный MAX-аккаунт B теперь доступен; A может оставаться координатором DEMO organization. Подготовить MAX mobile и web для отдельных проверок. Действия в live flow выдаются по одному.

Перед final submission рекомендуется перевыпустить токен у владельца: текущий передавался в чате. Новый токен — только в закрытую server configuration; затем restart/smoke и проверка invalid old token. Rotation **NOT RUN**, токен не выводится.

## RISKS / DECISIONS / REASONING / final verdict

Bare-IP HTTPS выбран без покупки domain и **фактически принят webhook API**. Решение о hostname для mini-app возможно только после реальной ошибки MAX settings; сейчас такой ошибки нет. VLESS inbound временно выключен с разрешения, Amnezia сохранена. Архитектура modular monolith и позиционирование M15 не менялись; новые product features не создавались.

**M16 BLOCKED — BOT OWNER ACTION REQUIRED.** Доступная техническая часть VPS и основной бот-сценарий перераспределения завершены. Блокирующее действие — привязка mini-app владельцем бота; оставшиеся проверки полного acceptance — real initData/pass UI/check-in, failure paths, mobile/web и реальные повторные demo runs. До этих проверок нет final archive/hash и заявления READY FOR SUBMISSION. M17 не начат.
