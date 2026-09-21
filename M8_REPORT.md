# MILESTONE REPORT — M8

## DONE

Реализован только M8: user pass, QR/short code и check-in.

- Direct booking и accept offer создают Pass в той же PostgreSQL transaction.
- Token:128 бит OS CSPRNG, hex32. Short code:10 случайных Crockford Base32 символов,
  50 бит; отображается XXXXX-XXXXX. QR содержит только token, без PII/URL.
- Owner screen: DEMO, событие, дата/время/площадка, CONFIRMED, QR/код, инструкции.
- Отмена отзывает пропуск; использованный/недействительный пропуск скрывает credentials.
- Coordinator API проверяет организацию, занятие, booking, срок/отзыв пропуска.
- CheckIn+audit атомарны; повтор возвращает «Пропуск уже использован» и прежние id/time.
- Подключён документированный MAX openCodeReader(false), manual fallback работает отдельно.
- Только минимальная форма одного занятия. M9 management/catalog не реализован.

## FILES

- Backend `checkin/{issuance,service,routes}.py`, `participation/{locking,service}.py`,
  `miniapp.py`, `main.py`.
- Tests `integration/test_checkin.py`, `test_checkin_api.py`, `test_miniapp.py`,
  `integration/concurrency/test_checkin_races.py`, `unit/test_pass_randomness.py`.
- Frontend `src/{Pass,CheckIn}.tsx`, tests, App/API/Bridge/CSS, package/lockfile.
- `backend/tests/local_checkin_smoke.py`, `frontend/smoke/local-checkin.mjs`, browser-tests.
- ARCHITECTURE, IMPLEMENTATION_PLAN, DOMAIN_API, MAX_INTEGRATION_MATRIX, README,
  `docs/M8_DESIGN.md`, `docs/m8-*.png` — синтетические DEMO-данные.

Schema не менялась: существующие UNIQUE booking/token/code и CheckIn.pass_id достаточны.
Новая migration не нужна; Alembic head0003_worker.

## VERIFICATION

Windows; Python3.12.0; PostgreSQL17.11; Node24.18.0/npm11.16.0; Microsoft Edge.
DB suites запускались последовательно на изолированной `mesto_m8_test`.

### Backend: реально выполненные команды

Рабочая директория `outputs/mesto-est/backend`:

```powershell
$env:TEST_DATABASE_URL=[IO.File]::ReadAllText((Resolve-Path '..\..\..\work\m8\db-url.txt'))
$env:DATABASE_URL=$env:TEST_DATABASE_URL
& .venv/Scripts/python.exe -m pytest tests/integration/test_checkin.py -q --tb=short
& .venv/Scripts/python.exe -m pytest tests/integration/test_checkin_api.py -q --tb=short
& .venv/Scripts/python.exe -m pytest tests/integration/test_checkin.py tests/integration/test_checkin_api.py tests/integration/concurrency/test_checkin_races.py tests/unit/test_pass_randomness.py -q --tb=short
& .venv/Scripts/python.exe -m pytest -q --tb=short
& .venv/Scripts/python.exe -m ruff check .
& .venv/Scripts/python.exe -m ruff format --check .
& .venv/Scripts/python.exe -m pip check
& .venv/Scripts/python.exe -m alembic current
& .venv/Scripts/python.exe -m alembic check
```

| Проверка | Фактический результат |
|---|---|
| Initial domain TDD | ожидаемый RED:11 FAIL до реализации; затем11 PASS |
| Initial HTTP TDD | ожидаемый RED:2 FAIL до API; затем core/API13 PASS |
| Расширенный M8 suite | **29 PASS /27.55s** |
| Полная регрессия M1–M8 | **311 PASS /223.95s** |
| Ruff check / format | **PASS**,95 файлов |
| pip check | **PASS**, no broken requirements |
| Alembic current/check | **PASS**,0003_worker; no new upgrade operations |

Проверены invalid pass, cancelled booking/session, DRAFT/ended/revoked, wrong org/session,
права на повторе, short-code normalization,1000 tokens/codes sanity, collision retry и
exhaustion, CSPRNG failure rollback, audit failure rollback. Статистический smoke не является
доказательством энтропии; источник случайности — Python secrets/OS CSPRNG.

### CONCURRENCY PROOFS

Отдельные PostgreSQL connections и `pg_blocking_pids` подтверждают реальные lock waits.
Проверяется итог БД. Всего9 cases:

| Начальное состояние / операции | Ожидаемый и фактический итог | Тест | Результат |
|---|---|---|---|
| Valid pass; QR и short code одновременно | одна CheckIn/audit; второй тот же id/time | test_two_checkins_token_and_code_one_physical_admission | PASS |
| Check-in vs owner cancel, оба порядка | check-in первым запрещает cancel; cancel первым запрещает admission | test_checkin_against_cancellation, booking cases | 2 PASS |
| Check-in vs session cancel, оба порядка | отмена первой запрещает admission; прежний check-in остаётся историей | test_checkin_against_cancellation, session cases | 2 PASS |
| Legacy confirmed без Pass; два owner issuance | один Pass | test_two_owner_issuance_requests_return_one_pass | PASS |
| ends_at проходит при session lock wait | отказ,0 CheckIn | test_expiry_during_lock_wait_rechecks_decision_time[event_session] | PASS |
| ends_at проходит при membership lock wait | отказ,0 CheckIn | test_expiry_during_lock_wait_rechecks_decision_time[organizer_membership] | PASS |
| Membership revoke держит lock, check-in ждёт | после commit revoke:403,0 CheckIn | test_membership_revocation_commits_before_waiting_admission | PASS |

### Frontend

Рабочая директория `outputs/mesto-est/frontend`:

```powershell
npm ci
npm run typecheck
npm run lint
npm test -- --reporter=dot
npm run build
npx playwright test
```

- npm ci **PASS**,222 packages, audit0 vulnerabilities на момент запуска.
- TypeScript/ESLint **PASS**.
- Component tests **14 PASS**: независимый jsQR decoder, used credential hiding,
  manual fallback, denied/hanging scanner, confirmation до network call, ошибки и M7 states.
- Production build **PASS**,48 modules, JS261.23kB /83.25kB gzip.
- Playwright **5 PASS /13.0s**,360/1280px, pass navigation, manual/no-scanner,
  camera denial→manual→repeat, outside-MAX gate. Screenshots просмотрены.
- Hanging-scanner regression сначала FAIL, затем PASS: ручной отказ от ожидания,
  15s deadline и отбрасывание запоздалого результата.

### Local real-backend smoke

Backend fixture:

```powershell
& .venv/Scripts/python.exe tests/local_checkin_smoke.py ../../../work/m8/smoke-auth.json
```

Backend запущен скрытым Start-Process с `.venv/Scripts/python.exe -m mesto_est`, локальной
тестовой DATABASE_URL и случайным синтетическим MAX_BOT_TOKEN из fixture. Worker не запускался.
Frontend command:

```powershell
node smoke/local-checkin.mjs ../../../work/m8/smoke-auth.json
```

**PASS:** production bundle + реальная signature verification + PostgreSQL. Отрендеренный
SVG растеризован в браузере и декодирован в точный opaque token. Ручной check-in→201;
повтор→200 с тем же CheckIn; owner refresh скрывает QR. Console errors отсутствуют.
Проверка файлов логов на token/code/bot token/initData — PASS, значений нет.
Первый smoke harness FAIL на btoa с русским aria-label SVG; исправлено кодирование тестового
SVG data URL, повторный полный smoke PASS. QR payload не менялся.

**REAL MAX CAMERA / MINI-APP SMOKE: NOT RUN.** Bridge заменён fixture; реальный клиент,
камера и provider-generated initData не проверены. Backend HMAC проверяется корректными
синтетическими подписями. Local smoke не доказывает совместимость реального MAX-клиента.

Независимый review backend/frontend не выявил оставшихся важных дефектов. Предложенные
backend fault/race tests добавлены и прошли. Необязательный отдельный UI-test позднего
scanner resolve после смены занятия пока отсутствует; fence проверен review.

## RISKS

- Live MAX camera/embedding требуют проверки на реальных mobile/web клиентах.
- Limiter30/minute работает на один API process по M0; перед масштабированием нужен shared enforcement.
- Переданный QR — bearer-пропуск. Права координатора проверяются, физическая личность вне MVP.
- Pass UI обновляется15s/при возврате вкладки; допуск всегда решает backend.
- Полный coordinator flow M9 отсутствует; M8 работает с конкретным занятием.

## DECISIONS

- [MAX Bridge](https://dev.max.ru/docs/webapps/bridge) повторно проверен2026-09-16:
  openCodeReader(fileSelect) подтверждён. false — camera; true также gallery/file.
  Нет предположения о поддержке всеми клиентами или undocumented close API.
- Переиспользован M4 session lock; membership FOR SHARE, затем свежий DB clock.
- Token и code ведут к immutable Pass; повтор не требует отдельного Idempotency-Key.
- Ранний check-in с публикации до ends_at — сохранённая M0 policy.
- Вместо bulk backfill — явное owner-scoped восстановление отсутствующего legacy Pass.
  Отозванный/использованный Pass не заменяется. Причина зафиксирована в architecture.
- QR генерируется локально qrcode1.5.4; внешний QR-сервис не получает credentials.
- USED определяется CheckIn; отмена события не удаляет историю. Без Redis/Celery/new migrations.

## BLOCKERS

Для M8 code scope — нет. Для real MAX smoke нужны зарегистрированная HTTPS mini-app,
бот/тестовые MAX-пользователи и реальные клиенты с доступом к камере.

## NEXT

Остановился. M9 не начат. Жду **«Продолжай M9»**.

## REASONING

Для M9 рекомендую **High**: coordinator permissions, tenant isolation и session mutations.
