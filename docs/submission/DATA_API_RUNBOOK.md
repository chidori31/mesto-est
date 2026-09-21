# DATA-API 1.0 — проверка и подготовка отдельного сценария

Дополнение M16 от 19.09.2026. Этот документ описывает проверку конфигурации и подготовку HTTP-сценария. Он не является evidence выполнения live-проверок. Текущую live booking B, полученную в реальном бот-сценарии, сохраняем; для DATA-API нужна отдельная тестовая session.

## Источник и версия

Организаторы предоставили [stasnorman/example-data-api](https://gitverse.ru/stasnorman/example-data-api). Используется commit `8504a6d9b39e6f652bce689d96e88538d7541c6b`, версия `schemaVersion: "1.0"`. Публичные копии исходной JSON Schema, эталонного validator и лицензии находятся в [data-api-reference](data-api-reference/).

Корневые поля формата — `schemaVersion`, `solution.name`, `api.baseUrl`, `api.openapi`, `checks`; параметры проверок используют camelCase: например, `dependsOn`, `statusCodes`, `contentType`, `requiredFields`, `timeoutMs`. Внешние значения передаются исполнителю, а запросы ссылаются на них как `${variableName}`. Реальные credentials в [DATA-API.yaml](../../DATA-API.yaml) не записываются.

Полученный источник закрывает прежний запрос schema/version/validator. Маркеры `UNCONFIRMED` в исторических материалах M13/M14 отражают состояние до 19.09.2026; baseline, архив и manifest не переписываются.

## Три разных результата проверки

| Уровень | Что проверяет | Чего результат не подтверждает |
|---|---|---|
| Эталонный validator, offline | JSON Schema 1.0, семантику конфигурации, наличие path/method в локальном OpenAPI | Не выполняет HTTP-запросы, не проверяет credentials, runtime, MAX или состояние БД |
| Локальный HTTP contract test | Реальный FastAPI и отдельную PostgreSQL fixture, последовательность 14 шагов, payload/schema, повторы и DB-инварианты | Синтетические подписи теста не доказывают реальный MAX launch, доставку или live roles |
| Live acceptance | Действующий HTTPS endpoint, реальные роли и fresh MAX initData, бизнес-сценарий и mini-app/check-in | Не заменяется успешной структурной проверкой файла |

### Offline-команда

Из корня repository, в Python environment с зависимостями validator:

```sh
python docs/submission/data-api-reference/validate_data_api.py DATA-API.yaml --schema docs/submission/data-api-reference/DATA-API.schema.json --openapi openapi.json
```

Все входные документы здесь локальные. Validator возвращает `0` при успешной проверке конфигурации, `1` при ошибках конфигурации, `2` при невозможности проверки. Его предупреждения о переменных, которые не были получены через `extract`, нужно сверять с таблицей внешних inputs ниже: их значения поступают закрыто от оператора, а не из предыдущего HTTP-ответа.

**Проверено 19.09.2026:** эталонный validator — PASS (12 предупреждений о внешних inputs); 14 HTTP checks и cleanup на отдельной PostgreSQL 17.11 — PASS; 7 contract tests — PASS. Команды и границы результата: [DATA_API_VERIFICATION.md](DATA_API_VERIFICATION.md). Текущий live blocker — владелец бота должен прикрепить mini-app; real initData/pass UI/check-in и полный mobile/web E2E остаются отдельной проверкой.

## Изолированная fixture

### Локальный тест

`backend/tests/integration/test_openapi_contract.py` использует отдельную disposable PostgreSQL DB с именем, оканчивающимся на `_test`. Fixture очищает все таблицы этой БД. Её нельзя направлять на live PostgreSQL или существующую demo DB с нужными данными. Подписанные тестовые initData и synthetic IDs остаются только в этом локальном контуре; [test-data.json](test-data.json) не является перечнем действующих MAX-аккаунтов.

### Live-подготовка до запуска checks

1. После восстановления запуска mini-app подготовить отдельную будущую тестовую session в согласованной DEMO organization/venue. Использовать существующие реальные identities и действующего координатора этой организации. Не менять даты, бронирования или историю текущей live session B.
2. Session должна быть опубликована, capacity `1`, waitlist включён. Начало выбирается с запасом на выполнение сценария: после начала новые участия запрещены; предложение B нужно принять до его `expires_at` и начала session.
3. Подлинный A занимает место, подлинный B вступает в очередь. Начальная проверка ожидает `status=FULL`, `confirmed=1`, `waitlisted=1`, `active_offers=0`, `checked_in=0`.
4. Подтвердить, что первая запись ответа A `GET /api/me/bookings?offset=0` относится именно к этой тестовой session. API сортирует записи по `starts_at` по убыванию, затем booking UUID; ответ не содержит session UUID. До мутаций сверить booking UUID с сохранённым результатом записи A и данными session. Если первый элемент другой, остановить сценарий и подготовить подходящую fixture, не отменяя чужую запись.
5. Приватно зафиксировать UUID тестовой session, роли, временные credentials и command keys. Подтвердить, что завершающая отмена относится только к этой session; участники должны ожидать тестовые уведомления.

Offline `mesto_est.demo reset/seed` с реальными MAX credentials запрещён существующими guards. Не обходить guard и не подменять роли synthetic identities. Между checks не выполнять скрытые исправления БД: исходная fixture должна быть подготовлена заранее.

## Роли и внешние inputs

| Роль DATA-API | Доступ |
|---|---|
| `public` | `/health`, `/ready`, без auth |
| `user_a` | Только собственная запись A в согласованной session |
| `user_b` | Собственная очередь, offer, booking и pass B |
| `coordinator` | Активная COORDINATOR membership именно этой organization; check-in и cleanup |

Coordinator может совпадать с A, если существующая membership это разрешает; роли A и B используют разных реальных участников. Auth проверяется backend, поле `role` в YAML само по себе не выдаёт права.

| Input | Как получить / использовать |
|---|---|
| `session_id` | UUID отдельной подготовленной session; не текущей live session B |
| `auth_a` | Fresh signed initData A для `X-Max-Init-Data`, только приватно |
| `auth_b` | Fresh signed initData B для `X-Max-Init-Data`, только приватно |
| `auth_coordinator` | Fresh signed initData действующего координатора, только приватно |
| `join_key` | Новый UUID команды вступления B; сохранять при retry этой команды |
| `cancel_key` | Отдельный UUID отмены A; сохранять при retry |
| `accept_key` | Отдельный UUID принятия B; повтор accept использует тот же UUID |
| `cleanup_key` | Отдельный UUID финальной отмены тестовой session; сохранять при retry |
| `offer_b_id` | UUID из payload кнопки полученного предложения, **без её нажатия**: разрешённый приватный read-only просмотр оператором. Обычный пользователь UUID в чате не видит. Локальная fixture читает committed Offer только в тестовой БД |

Inputs передаются исполнителю по закрытому каналу. Например, `${auth_a}` в конфигурации означает подстановку приватного значения, а не буквальную строку и не публичный тестовый credential. Внешние inputs не образуют произвольный дополнительный раздел официальной схемы.

Подпись initData и `auth_date` проверяются существующим backend: срок 1 час, допуск времени в будущее 30 секунд. Обновлять credentials нужно повторным запуском mini-app из MAX. Нет login/password, JWT/token-mint или доверенного `user_id` endpoint. Bot token и webhook secret не являются пользовательскими credentials и не передаются обычному evaluator. Если initData истекла между шагами, сохранить полученные UUID и command keys, обновить авторизацию и повторить только соответствующий шаг.

## Порядок 14 checks и captures

Последовательность сохраняет бизнес-сценарий:

`health → ready → session_initial → capture_initial_a → join_b → cancel_a → reservation → accept_b → repeat_accept → booking_b → pass_b → checkin_b → repeat_checkin → final_session`.

- B уже `WAITING` в начальной fixture: `join_b` возвращает `200`. Первичное вступление без такой fixture могло бы вернуть `201` и не соответствует этому сценарию.
- После `cancel_a` место зарезервировано предложением B: `confirmed=0`, `active_offers=1`, session остаётся `FULL`. До `accept_b` оператор получает `offer_b_id` из payload кнопки предложения без нажатия. Нажатие создаст входящий callback и уже выполнит действие через бот, нарушив HTTP-сценарий. Публичного list-offers endpoint нет; этот приватный ручной input нужен дополнительно к auth.
- `accept_b` и `repeat_accept` возвращают `200`; один `accept_key` должен ссылаться на одну booking.
- `checkin_b` возвращает `201`, `repeat_checkin` — `200`/`ALREADY_CHECKED_IN`; результат относится к прежнему CheckIn.
- До cleanup итоговые counters: `capacity=1`, `confirmed=1`, `waitlisted=0`, `active_offers=0`, `checked_in=1`.

| Шаг | `extract` | Назначение |
|---|---|---|
| `capture_initial_a` | `booking_a_id: $.items[0].id` | Отмена именно заранее сверенной booking A; prerequisite первого элемента обязателен |
| `accept_b` | `booking_b_id: $.resource_id` | Чтение принятой booking B и её pass |
| `pass_b` | `short_code_b: $.short_code` | Ввод coordinator при check-in; sensitive, не сохранять публично |
| `checkin_b` | `checkin_b_id: $.check_in.id`, `checkin_b_at: $.check_in.checked_at` | Фиксация первого входа; локальный тест дополнительно сравнивает весь CheckIn повторного ответа |

Схема описывает `${variableName}` в запросах и `extract` из ответов. Равенство booking UUID между accept/repeat_accept и равенство `check_in.id`/`checked_at` между check-in/repeat_checkin отдельно проверяются локальным contract test. Не заявляется, что эталонный structural validator выполняет такие сравнения или поддерживает динамическую интерполяцию ожидаемых значений между HTTP-ответами.

`repeatable` для отдельной команды не означает, что весь stateful сценарий можно повторить с тем же исходным состоянием. Для нового полного прогона нужна новая согласованная тестовая session, новые command keys и исходное распределение A/B; история прежнего прогона сохраняется.

## Cleanup — отмена только тестовой session

После `final_session` используется существующий endpoint:

```text
POST /api/admin/sessions/{session_id}/cancel
X-Max-Init-Data: ${auth_coordinator}
Idempotency-Key: ${cleanup_key}
```

Endpoint требует действующего координатора организации. Ожидается HTTP `200`, session `CANCELLED`. Отмена закрывает активное участие и предложения, отзывает пропуска; записи, CheckIn, audit и история сохраняются. Возможны реальные уведомления участникам тестовой session.

Это доменное завершение тестовых данных, не физическое удаление: `DELETE` endpoint для session отсутствует. Cleanup не сбрасывает всю organization/DB и не применяется к действующей live booking B. При неполном сценарии сначала проверить приватно зафиксированный `session_id` и фактическое состояние; нельзя подставлять другую session, повторять весь flow или удалять данные для получения зелёного результата.

## Что записывать в evidence

- Версию/pin источника, команду validator, exit code и полный безопасный список предупреждений.
- Отдельно — команду и результат локального contract test на disposable `_test` DB.
- Для live — только разрешённые UUID, время, HTTP-коды, состояния и request IDs; не raw initData, callback bodies, bot token, QR или short code.
- Факт получения схемы, structural PASS, local HTTP PASS и live MAX PASS указывать раздельно. Mini-app owner action, pass UI/check-in/mobile/web и новый final freeze не становятся выполненными из-за обновления YAML.
