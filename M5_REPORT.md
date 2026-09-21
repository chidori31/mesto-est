# MILESTONE REPORT — M5

Дата: 2026-09-16. **DONE — MAX chatbot code integration.** Только M5.

## DONE

- Проверены актуальные официальные Bot API/webhook/messages/answers/Update/deeplink docs,
  включая раскрываемые callback schemas. Источники и ограничения: [MAX decisions](docs/M5_MAX_DECISIONS.md).
- Реализован `POST /integrations/max/webhook`: secret validation, bounded JSON parsing,
  minimal durable inbox, duplicate delivery, commit before200, safe errors.
- Добавлен isolated MaxBotClient за BotTransport interface: текущий host/Auth/header,
  inline callback keyboard, ответ/обновление сообщения, TLS verification, timeout,
  ограничение частоты в одном instance, безопасные API errors без автоматического resend.
- Thin handlers: start/deeplink, free-place booking, full-session join/leave, offer notification,
  accept/decline, cancel booking, `/status`/`/my`. Mutations вызывает существующий M4 service.
- Ответы строятся по заново прочитанному backend state; queue не выдаётся за booking.
  Карточки содержат дату/время/площадку; повторяющиеся занятия различимы.
- Проверены stale/duplicate/wrong-user/expired/cancelled/backend/API failure cases.
  Одноразовые команды process-inbox/deliver-notification завершают ручной M5 flow.
- Добавлены **54 M5 test cases**; итоговый suite **198 PASS** на PostgreSQL 17.11.
  M4 mutations/migrations не изменены. Mini-app и M6 worker не реализованы.

## FILES

Относительно корня проекта:

| Файл / группа | Изменение |
|---|---|
| `backend/src/mesto_est/integrations/max/{client,schemas,webhook}.py` | MAX protocol, безопасный ingress |
| `integrations/max/{ports,gateway,bot,callbacks,presentation}.py` в том же source root | Interfaces, thin routing, identity mapping, UX |
| `integrations/max/{once,cli}.py` в том же source root | Ручные single-record adapters |
| `backend/src/mesto_est/messaging/inbox.py` | Durable deduplicated insert |
| `backend/src/mesto_est/participation/views.py` | Owner-scoped read model, без mutations |
| `backend/src/mesto_est/{main,settings,logging}.py` | Router wiring, optional MAX config, safe event names |
| `backend/tests/max/{test_protocol,test_operations}.py` | 24 protocol/config/CLI/presentation tests |
| `backend/tests/integration/test_max_{webhook,bot}.py` | 30 real-PG/fake-MAX tests |
| `.env.example`, `backend/{pyproject.toml,requirements.lock}` | MAX config, runtime httpx/tzdata, versions/hashes |
| `ARCHITECTURE.md` §19, `IMPLEMENTATION_PLAN.md`, `MAX_INTEGRATION_MATRIX.md`, `README.md` | Фактические M5 решения и границы |
| `docs/M5_MAX_DECISIONS.md` | Official sources, deployment prerequisites и ручные команды |
| `docs/verification/m5-results.json` | Suite summary и сравнение с M4 file hashes |

Также добавлены package `__init__.py`. Existing files изменено10 из74 baseline;
ничего из baseline не удалено. Git repository остаётся без commits, исходные файлы untracked;
поэтому проверка неизменности выполнена по SHA256 snapshot, не по фиктивному git diff.

## VERIFICATION

PowerShell, cwd `outputs/mesto-est/backend`, если не указано иное. DB URL содержит локальные
test credentials и читается из scratch-файла без вывода значения. Выделенная DB `mesto_m5_test`,
PostgreSQL17.11, Python3.12.0. Suite выполнялся последовательно, без SQLite.

Фактически выполненная подготовка окружения:

```powershell
$env:TEST_DATABASE_URL=[IO.File]::ReadAllText((Resolve-Path '..\..\..\work\m5\db-url.txt'))
$env:DATABASE_URL=$env:TEST_DATABASE_URL
```

| Точная команда | Результат |
|---|---|
| `& '.venv\Scripts\python.exe' -m uv pip compile pyproject.toml --extra dev --generate-hashes --output-file requirements.lock --python-version 3.12 --universal --quiet` | PASS; обновлён lock с runtime httpx/tzdata |
| `& '.venv\Scripts\python.exe' -m pip install --require-hashes -r requirements.lock` | PASS; последняя установка записана в `work/m5/dependencies.log` |
| `& '.venv\Scripts\python.exe' -m pip install --no-deps --no-build-isolation -e .` | PASS; `work/m5/editable-install.log` |
| `& '.venv\Scripts\python.exe' -m pip check` | PASS; No broken requirements found |
| `& '.venv\Scripts\python.exe' -m pytest -q --tb=short --junitxml=../../../work/m5/full-suite.xml` | **PASS; 198 passed in64.73s**, exit0 |
| `& '.venv\Scripts\python.exe' -m ruff check .` | PASS; All checks passed |
| `& '.venv\Scripts\python.exe' -m ruff format --check .` | PASS; 69 files already formatted |
| `& '.venv\Scripts\python.exe' -m alembic current` | PASS; `0002_domain (head)` |
| `& '.venv\Scripts\python.exe' -m alembic check` | PASS; No new upgrade operations detected |
| `& '.venv\Scripts\python.exe' -m mesto_est.integrations.max.cli --help` | PASS; обе single-record команды доступны |

Install commands в последнем прогоне использовали redirects `*> ../../../work/m5/dependencies.log`
и `*> ../../../work/m5/editable-install.log`; exit codes проверены до следующего шага.

Из корня workspace также выполнены:

```powershell
& 'outputs/mesto-est/backend/.venv/Scripts/python.exe' work/m5/verify_files.py
& 'work\m1\pg\pgsql\bin\pg_ctl.exe' -D work\m1\pgdata -m fast -w stop
```

Обе PASS: protected M4 participation/migrations hashes unchanged; локальный test PostgreSQL
остановлен после проверок. Проверочный script/локальные URL остаются scratch, не deliverables.

### TDD / найденные и исправленные failures

| Проверка | RED, фактически наблюдавшийся | GREEN |
|---|---|---|
| `python -m pytest tests/integration/test_max_bot.py -q --tb=short` | После выхода из очереди refresh не давал новый join: 1 failed/15 passed | Исправлен active-only session read; полный suite PASS |
| `python -m pytest tests/max/test_operations.py -q --tb=short` | CLI отсутствовал; null/blank callback_id принимался: 4 failed/2 passed | CLI/parser добавлены; полный suite PASS |
| `python -m pytest tests/integration/test_max_bot.py -q --tb=short` | Due offer status не давал повторный join: 1 failed/18 passed | Reader предлагает action, mutation нормализует старый offer; PASS |
| `python -m pytest tests/max/test_operations.py tests/integration/test_max_bot.py -q --tb=short` | Reordered stop подавлял актуальное уведомление; list renderer с датами отсутствовал: 2 failed/25 passed | Regression tests PASS в финальных198 |
| Offer presentation на Windows | ZoneInfoNotFoundError: отсутствовала timezone DB | runtime tzdata в lock; полный flow PASS |

Все pytest-команды в таблице RED запускались через `& '.venv\Scripts\python.exe' -m ...`.
Первичный Ruff выявил style errors; исправлены formatter/import fixes, финальные checks PASS.
CLI test также исправлен, чтобы logging setup не оставлял handler на закрытый pytest capture stream.
Неуспешные промежуточные прогоны не представлены как успешные.

### Что именно проверено

- Mock HTTP проверяет host, raw Authorization token, query user_id/callback_id,
  inline keyboard payload, nullable callback message, success=false, 401/429/503,
  malformed success, timeout без слепого повторного POST.
- Real-PG webhook tests проверяют durable visibility с другого connection, dedupe,
  отсутствие raw профиля/вложений, secret, malformed/oversized JSON и outage503.
- Real-PG bot tests проверяют persisted booking/offer/waitlist/receipt/outbox, owner и
  актуальность повторного accept после cancellation. Failure after business commit
  оставляет inbox PENDING; retry даёт одну booking/receipt.
- Full flow: A book → B full/join → A cancel → offer notification B → B accept.
  Queue текст явно «Это пока НЕ запись», offer содержит deadline и обе кнопки.
- Проверка independent `FOR UPDATE NOWAIT` во время fake send подтверждает отсутствие
  удерживаемого session lock на сетевой границе.
- Независимый read-only review обнаружил два P2; оба воспроизведены тестами, исправлены
  и повторно просмотрены reviewer. Новых unresolved findings не осталось.

**REAL MAX SMOKE TEST: NOT RUN.** MAX token отсутствует. Не отправлено ни одного live
сообщения, не создана subscription, не опубликован ingress. Отдельно не проверены
live TLS/CA, права бота и отображение в приложениях MAX. По прямой инструкции пользователя
это не blocker для M5 code integration.

## RISKS

- Постоянной обработки inbox/outbox пока нет. До M6 ручной один caller обязан запускать
  single-record команды; concurrent delivery этой утилитой не поддерживается.
- Unknown MAX send outcome допускает повтор сообщения. Callback answer плюс outbox могут
  повторить status. Domain effects защищены receipts, exactly-once messaging не заявляется.
- Domain commit и inbox DONE в M5 разделены; M6 должен согласовать unit of work/claim fencing
  с исходным требованием atomic completion. Решение явно отражено в ARCHITECTURE §19.
- Rate limiting ограничен одним client instance. Общий budget нескольких processes — M6.
- Source-order bot lifecycle не восстанавливается: delivery_state — hint, который не
  подавляет уведомление. Actual API failures требуют manual retry/M6 policy.
- Live MAX/TLS/public webhook требуют token и доступа к инфраструктуре.

## DECISIONS

- Domain writes M4 сохранены побайтово; нет business rules в controller.
- Webhook делает только durable ingress. Никаких in-process BackgroundTasks, scheduler
  или network calls в domain transaction.
- Identity исключительно из verified-channel documented actor fields; command key из
  кнопки устойчив к duplicate click. callback_id не используется как business identity.
- Исторический resource replay показывает его текущее состояние; fresh session status
  выдаёт новые actions. Due ACTIVE учитывается ровно как в M4 capacity query.
- SUPPRESSED только для устаревшего domain offer, а не last-observed UNREACHABLE hint.
- Fake transport / real PostgreSQL evidence отделены от NOT RUN live MAX smoke.
- Firecrawl недоступен из-за исчерпанных credits; official docs прочитаны напрямую,
  interactive schemas раскрыты в браузере. Это не блокировало документальную проверку.

## BLOCKERS

Для завершения M5 code integration — **нет**. Token отсутствует только для live smoke.

## NEXT

M6: долговечная inbox/outbox обработка, expiration/reminders, bounded retries/backoff,
claim/lease/fencing/recovery и соответствующие failure tests. **Не начат.**
Продолжение только после команды **«Продолжай M6»**.

## REASONING

**Рекомендую High** — M6 требует аккуратно связать transaction boundaries, leases и
восстановление после неизвестного результата внешнего send.
