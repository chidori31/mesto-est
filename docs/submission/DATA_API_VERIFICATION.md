# DATA-API 1.0 — проверка 19.09.2026

**PASS: формат организаторов и локальный HTTP-сценарий. LIVE DATA-API: NOT VERIFIED.** Это уточнение submission contract внутри M16, не завершение M16 и не новый product milestone.

## DONE / FILES

- Организаторы указали [example-data-api](https://gitverse.ru/stasnorman/example-data-api). Зафиксирован commit `8504a6d9b39e6f652bce689d96e88538d7541c6b`, версия **1.0**, JSON Schema Draft 2020-12. Копии schema/validator/licence сохранены без изменений; SHA256 — в [PROVENANCE.json](data-api-reference/PROVENANCE.json).
- [DATA-API.yaml](../../DATA-API.yaml) переведён на `schemaVersion`, `solution.name`, `api`, `checks`, `${variables}`, `extract`, `bodySchema`. Сохранены 14 проверок и добавлен cleanup через существующую отмену **отдельной** тестовой session. Дополнительные inputs/auth инструкции вынесены в [runbook](DATA_API_RUNBOOK.md), поскольку schema запрещает лишние root fields.
- `scripts/verify_submission.py` теперь выполняет schema/semantic checks эталонного validator и дополнительные проверки status codes, обязательных параметров, auth placeholders и OpenAPI parity. CI уже вызывает этот script. Два contract test файла адаптированы к формату 1.0.
- Исправлено замечание Ruff в ранее добавленном M16 `scripts/start_local_max.py`: неиспользуемая переменная цикла и форматирование. Поведение launcher не менялось.
- SHA256 сравнение **96 runtime/product файлов** с baseline M16 прошло: backend source/migrations/locks, frontend, OpenAPI и PRODUCT неизменны. Submission tooling/tests/docs менялись намеренно; старое заявление о неизменности всех 146 защищённых файлов не применяется к этой редакции. M14 evidence/архивы и PDF M15 сохранены.

## VERIFICATION

Команды ниже реально выполнены. Пути без полного префикса относятся к указанному working directory. Python — существующая `backend/.venv`, PostgreSQL — **17.11**, отдельный локальный cluster `127.0.0.1:55419`, DB `m16_data_api_test`. Live DB не использовалась.

Из корня repository:

```powershell
& backend/.venv/Scripts/python.exe docs/submission/data-api-reference/validate_data_api.py DATA-API.yaml --schema docs/submission/data-api-reference/DATA-API.schema.json --openapi openapi.json
& backend/.venv/Scripts/python.exe scripts/verify_submission.py --strict
```

| Команда | Фактический результат |
|---|---|
| Эталонный validator | **PASS**, exit 0, 12 предупреждений о внешних inputs |
| Project verifier `--strict` | **PASS**, exit 0: 23 real OpenAPI operations, 14 checks + 1 cleanup, 11 слайдов исходника |

Из `backend`:

```powershell
.venv/Scripts/python.exe -m pytest -q tests/test_openapi.py tests/integration/test_openapi_contract.py --junitxml=../../../work/m16-data-api/contract-tests.xml
.venv/Scripts/python.exe -m ruff check . ../scripts --config pyproject.toml
.venv/Scripts/python.exe -m ruff format --check . ../scripts --config pyproject.toml
```

Pytest был запущен Python helper-ом `work/m16-data-api/run_contract_tests.py` из task workspace: он создал только выделенную test DB и передал дочернему процессу `TEST_DATABASE_URL=postgresql+asyncpg://postgres@127.0.0.1:55419/m16_data_api_test`. Это локальный одноразовый контур, не credential live-сервера. Для воспроизведения достаточно собственной disposable PostgreSQL DB с суффиксом `_test` и переменной `TEST_DATABASE_URL`.

| Проверка | Фактический результат |
|---|---|
| Targeted pytest | **PASS: 7 passed in 2.94 s**, без skipped/failed |
| Все 14 checks нового YAML + cleanup | **PASS**: реальные FastAPI handlers через HTTPX ASGI и настоящая PostgreSQL; synthetic MAX auth |
| Повтор accept | Тот же booking UUID, итоговая capacity соблюдена |
| Повтор check-in | Тот же CheckIn, `201` → `200`, одна запись входа |
| Cleanup | Session/bookings CANCELLED, passes отозваны, прежние booking/CheckIn сохранены |
| Ruff check + format | **PASS**, 112 файлов backend/scripts |
| Configured-secret scan | **PASS**: проверенные приватные token/secret/password значения не найдены в публичных файлах; это не доказательство отсутствия любого неизвестного секрета |
| Remote CI | **NOT RUN** |
| Live authenticated DATA-API scenario | **NOT VERIFIED** |

[Машинное evidence](evidence/m16-data-api-1.0.json) содержит stdout validator, source hashes, test names и границы проверок. Эталонный validator сам не выполняет HTTP-запросы. Полный suite M14 заново не запускался: runtime logic не менялась, пользователь ограничил M16 live/submission задачами.

### RED и устранённые замечания

- Эталонный validator на прежнем provisional YAML вернул **FAIL, exit 1**: неверные root/check/expected поля и отсутствующие обязательные поля 1.0.
- Новый `test_submission_uses_confirmed_organizer_schema` сначала завершился **FAIL** на устаревшем blocker «schema unavailable», после адаптации — PASS.
- Первая попытка подключения к прежнему локальному порту 55418 получила connection refused. Создан отдельный одноразовый cluster на 55419; VPS и его PostgreSQL не затрагивались.
- Полный Ruff backend/scripts обнаружил описанные выше lint/format замечания в local launcher; после исправления — PASS.

## RISKS / DECISIONS / BLOCKERS

- **Отсутствие схемы больше не blocker.** Версия взята из материала, предоставленного организаторами, а не предположена.
- 12 предупреждений относятся к приватным auth/IDs/command keys. Исполнителю нужен отдельный согласованный fixture и доступ к краткоживущим credentials. Поддержка процедуры передачи этих inputs реальной системой жюри ещё не проверялась.
- `offer_b_id` оператор получает из payload кнопки предложения **без нажатия** через разрешённый приватный read-only просмотр. Нажатие уже выполнит accept через bot handler и нарушит последовательность HTTP-проверки. Нового list-offers endpoint нет.
- `$.items[0].id` требует заранее сверенной первой booking A. Cleanup отменяет только целевую тестовую session, сохраняет audit/history и может породить тестовые уведомления. Текущая live booking B не использовалась и не сбрасывалась.
- Mini-app attachment владельцем бота, реальные initData/pass UI/check-in, полные platform E2E и final freeze остаются незавершёнными. Новые production ресурсы и product features не создавались.

## NEXT / REASONING

После подключения mini-app продолжить прежний live checklist. При подготовке проверки жюри приватно согласовать inputs отдельного DATA-API сценария; затем выполнить live acceptance и final freeze. Формат submission уже соответствует полученной schema, без подмены локальных результатов live-проверкой.
