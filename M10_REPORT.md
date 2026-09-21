# MILESTONE REPORT — M10

## DONE

Выполнен только M10: test hardening, error-path hardening и adversarial verification
существующего MVP. Новые product features, M11 и production deployment не добавлялись.

До изменений составлен `docs/M10_TEST_GAP_ANALYSIS.md`: I01–I17 из ARCHITECTURE,
IMPLEMENTATION_PLAN, фактический code и test inventory сопоставлены по всем категориям
последней команды пользователя. Применимого AGENTS.md в проекте и предках нет.

Добавлены9 backend test cases и6 frontend cases. Полная финальная регрессия:
**340 backend PASS**, **23 component PASS**, **7 browser PASS**.

## FOUND ISSUES

| ID / приоритет | Воспроизведённая ошибка | Почему существующие tests пропустили |
|---|---|---|
| F1 HIGH | Ответ start/deeplink/status сохранял reference.type=`session`, worker ожидал `SESSION`; доставка становилась FAILED/INVALID_NOTIFICATION без MAX request | Bot tests часто проверяли прямой handler, worker tests — mutation replies; не было цельной цепочки старт→inbox→outbox→реальный MaxBotClient |
| F2 MEDIUM | Реальное authenticated API обращение при отказе подключения PostgreSQL давало500 вместо временного503 | Readiness покрыт отдельно; injected SQLAlchemyError не воспроизводил OSError/TimeoutError от драйвера |
| F3 MEDIUM | Поздняя ошибка POST выдачи pass после перехода назад заменяла текущую страницу чужой ошибкой | Проверялась видимость кнопки, но не завершение запроса после навигации |
| F4 MEDIUM | Ошибка загрузки venues организации B оставляла форму с venues организации A | Не было cross-org failure-state component test; backend при отправке правильно отвечал403 |

F1 обнаружен новым интегрированным сценарием. F3/F4 найдены независимым read-only review,
затем воспроизведены тестами. Для всех четырёх ошибок зафиксирован RED до исправления.

## FIXED ISSUES

- **F1:** writer сохраняет ResourceType.SESSION.value; worker понимает также точное legacy
  значение `session` в уже сохранённых pending rows. Неизвестные типы по-прежнему отвергаются.
- **F2:** OSError/TimeoutError возвращают безопасный503 BACKEND_UNAVAILABLE с request_id.
  SQLAlchemyError сохраняет503 DATABASE_OPERATION_FAILED; programming errors остаются500.
  Exception/SQL/secrets не возвращаются и не логируются.
- **F3:** выдача pass использует отслеживаемый AbortController; при смене route/auth запрос
  отменяется, запоздалое завершение игнорируется. Это не отменяет уже committed DB effect.
- **F4:** scoped venue data очищаются при reload; форма появляется только после успешной
  загрузки текущего scope. Повторное использование чужих options исключено.

Повторный независимый review не нашёл новых конкретных blockers. Reviewer не запускал тесты;
результаты ниже получены основным исполнителем.

## FILES

Production corrections:

- `backend/src/mesto_est/main.py`
- `backend/src/mesto_est/messaging/processor.py`, `messaging/worker.py`
- `frontend/src/App.tsx`, `Coordinator.tsx`

Tests:

- `backend/tests/integration/test_end_to_end_flow.py`
- `backend/tests/integration/test_delivery_references.py`
- `backend/tests/test_http.py`
- `frontend/src/App.test.tsx`, `Coordinator.test.tsx`, `Pass.test.tsx`

Docs: `docs/M10_TEST_GAP_ANALYSIS.md`, `ARCHITECTURE.md`, `IMPLEMENTATION_PLAN.md`,
`DOMAIN_API.md`, `README.md`, этот отчёт. Existing browser tests обновили свои synthetic
M7–M9 screenshots. Схема и зависимости не менялись, новые migrations не требуются.
Git остаётся unborn/untracked, как до M10; commit/deploy не заявляются.

## VERIFICATION

### Environment

Windows, Python3.12.0, PostgreSQL17.11, Node24.18.0/npm11.16.0, Microsoft Edge.
Новая изолированная БД `mesto_m10_test`; credentials только в private work/m10/db-url.txt.
Никакого SQLite. DB suites одной базы выполнялись последовательно.

### Реальные backend команды

Рабочая директория `outputs/mesto-est/backend`:

```powershell
& .venv/Scripts/python.exe -m pytest tests/test_http.py -q --tb=short
$env:TEST_DATABASE_URL=[IO.File]::ReadAllText((Resolve-Path '..\..\..\work\m10\db-url.txt'))
$env:DATABASE_URL=$env:TEST_DATABASE_URL
& .venv/Scripts/python.exe -m pytest tests/integration/test_end_to_end_flow.py -q -x --tb=short
& .venv/Scripts/python.exe -m pytest tests/integration/test_end_to_end_flow.py tests/integration/test_delivery_references.py -q --tb=short
& .venv/Scripts/python.exe -m pytest -q --tb=short
& .venv/Scripts/python.exe -m alembic current
& .venv/Scripts/python.exe -m alembic check
& .venv/Scripts/python.exe -m ruff check .
& .venv/Scripts/python.exe -m ruff format --check .
& .venv/Scripts/python.exe -m pip check
```

| Проверка | Реальный результат |
|---|---|
| API outage RED |3 FAIL /4 PASS, actual refusal и injected timeout/OSError возвращали500 |
| API outage после fix |**7 PASS /4.51s** |
| Integrated chain RED |FAIL на первом start: no send, затем явное подтверждение INVALID_NOTIFICATION |
| Integrated chain после fix |**4 PASS /9.61s** |
| Messages + answers + canonical/legacy regression |**6 PASS /11.04s** |
| Полная финальная регрессия M1–M10 |**340 PASS /225.93s**, без skipped/xfail |
| Alembic current/check |**PASS**,0003_worker(head), no new upgrade operations |
| Ruff check / format |**PASS**,101 файлов |
| pip check |**PASS**, no broken requirements |

Ранние ошибки форматирования новых тестов исправлены до финального запуска. Это не
скрытые product failures: Ruff final и все тесты на окончательном коде прошли.

### Что доказывает новый сквозной тест

`test_full_http_bot_waitlist_pass_checkin_with_max_failure` выполняется4 раза:
MAX timeout,503,429,permanent400.

Real FastAPI + PostgreSQL + signed synthetic initData (без get_actor override) + inbox/domain/
outbox/Worker + настоящий MaxBotClient. Только внешний HTTP socket заменён MockTransport.
Проверяются настоящие пути `/messages` и `/answers`, bodies/recipients и persisted outcomes.

1. Start A → callback booking; start B видит FULL → duplicate join оставляет одну entry.
2. Дважды отменить A через signed REST с тем же ключом → одна offer для B.
3. Wrong-owner callback не принимает offer; B принимает и повторяет → одна confirmed booking,
   offer ACCEPTED, waitlist FULFILLED, один acceptance audit.
4. MAX failure после commit не меняет booking. Timeout/503/429 сохраняют retry; новый worker
   доставляет успешно.400 становится FAILED и не отправляется повторно автоматически.
5. Signed mini-app возвращает только свою booking/pass; чужой pass404; ordinary check-in403.
6. Manual code201, QR-token replay200 с теми же check-in id/time; одна CheckIn row.
7. USED pass скрывает credentials; coordinator statistics отражают confirmed1/check-in1;
   pass отменённой A booking отозван. Capacity/связность проверяются после этапов и в финале.

Это автоматический интегрированный тест, **не REAL MAX E2E** и не тест production reset.

### Обязательные категории: фактическое покрытие

| Категория | Relevant evidence в полном340-test suite |
|---|---|
| DOMAIN join/duplicate/FIFO/cancel/create/expire/accept/decline/double/wrong owner/capacity | test_participation, test_session_lifecycle, test_constraints, unit states/deadlines; новая полная цепочка |
| Simultaneous accept | test_simultaneous_same_offer_accept_creates_one_booking, distinct_offers/capacity_two |
| Cancel vs accept | test_cancel_booking_vs_accept_offer; test_cancel_session_vs_accept, оба порядка |
| Expiration vs accept | test_expiration_vs_accept; test_worker_expiration_races_accept_on_real_session_lock |
| Simultaneous check-in | test_two_checkins_token_and_code_one_physical_admission |
| Concurrent worker claims | test_two_workers_claim_different_rows_and_skip_locked; inflight excludes second worker |
| IDEMPOTENCY | duplicate callbacks/inbox; REST keys; network-loss-after-commit; repeated cancel/check-in; сквозные replays |
| OUTBOX | actual client timeout/503/429/400; existing arbitrary4xx; persisted retries/claim fences |
| Worker restart | killed separate process after-claim и after-send; recovered lease, no duplicate business effect |
| AUTH/SECURITY | invalid/tampered/expired/duplicate initData; fail-closed DEV; role/tenant/revocation; real signed actor in new chain |
| ERROR UX | existing expired/declined/cancelled bot states; safe DB503; MAX delivery failure; frontend stale/expired/recovery states |
| API | exact critical response keys/statuses, error request correlation, auth/no-store, malformed UUID/headers/body and webhook validation |

Concurrency tests используют независимые PostgreSQL connections и `pg_blocking_pids` для
реального ожидания locks. Они проверяют final DB state, а не только HTTP status.
Coverage percentage не использовался: приоритет — I01–I17, failure modes и основной сценарий.

### Frontend: реальные команды

Рабочая директория `outputs/mesto-est/frontend`:

```powershell
npm test -- src/App.test.tsx
npm test -- src/App.test.tsx src/Coordinator.test.tsx
npm run typecheck
npm run lint
npm test
npm run build
npx playwright test
```

| Проверка | Реальный результат |
|---|---|
| F3/F4 RED |2 FAIL /10 PASS, обе ошибки воспроизведены |
| Targeted после fixes |**12 PASS /3.20s** |
| TypeScript/ESLint final |**PASS** |
| Vitest final |**23 PASS /4.29s** |
| Production build |**PASS**,49 modules, JS273.29kB /gzip86.23kB |
| Playwright Edge |**7 PASS /12.0s**,360/1280px, owner/pass/coordinator/manual/denied-camera |

Дополнительно: expired auth убирает уже отображённый QR/code; REVOKED/CLOSED не показывают
даже ошибочно сохранённые credential fields;503→retry возвращает данные только после
успешного backend response. Loading/empty/success/cancelled/error и scanner fallback покрыты.
При подготовке теста F3 исправлен неверный порядок mock-ответов; TypeScript замечание
unsupported testing-library `exact` option также устранено до final verification.

## KNOWN RISKS

- **REAL MAX / mobile-web embedding / camera smoke: NOT RUN.** MockTransport и локальный
  браузер не доказывают доступность провайдера или работу native scanner.
- Ранее **FAILED** уведомления не переотправляются автоматически. Legacy pending ссылки
  читаются, но failed records требуют явной проверки оператором перед requeue.
- At-least-once доставка допускает повтор сетевого сообщения после uncertain send/crash;
  business effect не дублируется. Это честная граница outbox, не exactly-once обещание.
- Production demo reset CLI отсутствует. Исходный M0 план предлагал добавить его в M10,
  но последняя команда запрещает новые product features. Безопасность отсутствующего reset
  не объявляется проверенной; disposable fixture cleanup — другое действие.
- M9 pending create UUID хранится в памяти экрана, не переживает полный browser restart.
  После reopening нужно проверить список. M8 check-in limiter остаётся process-local.
- Production load, deployment, remote CI и live provider quotas не проверялись в M10.

## RISKS

См. KNOWN RISKS. Известных воспроизведённых и оставленных неисправленными ошибок в разрешённом
M10 scope нет. Тесты не являются математическим доказательством всех возможных interleavings.

## DECISIONS

- Существующие domain/state machines/constraints/locks сохранены.
- Усилена связная проверка границ модулей: она обнаружила F1, пропущенный isolated tests.
- Обработка errors стала безопаснее без добавления новых endpoints/features/dependencies.
- Current user scope явно отражён в IMPLEMENTATION_PLAN; новый demo reset не реализован.
- Независимый adversarial-review применён до fixes и повторён после них.

## BLOCKERS

Нет blockers для code milestone M10. Live MAX и production reset остаются явно названными
ограничениями, а не выданными за PASS проверками.

## NEXT

Остановиться. Ждать только команды **«Продолжай M11»**.

## REASONING

M10 улучшил надёжность уже существующего процесса: реальные межмодульные проверки обнаружили
потерю bot replies, а error-path tests — неправильный HTTP статус и два stale UI состояния.
Исправления минимальны и подтверждены RED→GREEN и полным relevant regression suite.
