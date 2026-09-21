# Демонстрация: одно место, три роли, 85 секунд

> Public edition M17: machine home paths and live object/request IDs were redacted where present; original verification outcomes and timestamps are preserved. `PRIVATE-LIVE-REF-*` values are publication labels, not API inputs.

**20.09.2026 — mini-app подключили:** пользователь подтвердил подключение организаторами. Ожидание привязки снято; дальнейшая реальная проверка запуска B, signed initData/Bridge, pass/check-in и mobile/web — [текущий live report](M16_MAX_E2E_REPORT.md). Указания ниже об ожидании подключения отражают прежний этап; M16 целиком ещё не завершён.

**Контекст M15:** гончарный мастер-класс — синтетический demo case повторного распределения ограниченной квоты. Приоритетный пользователь уже выбрал активность, но мест нет. Казань / Татарстан — первый планируемый пилот, не географическая граница продукта; соглашений с оператором нет. Масштабирование описано в [PRODUCT.md](PRODUCT.md). Порядок действий, роли, сообщения, команды и тайминг ниже сохранены из M14.

**Статус M16, 19.09.2026 МСК:** [бот](https://max.ru/t728_hakaton_max_bot) подключён к собственному VPS; реальные A booking → B waitlist → A cancel → B offer/accept подтверждены пользователем и состоянием БД. B имеет одну CONFIRMED booking и новый pass; pass A отозван. Mini-app ещё должен прикрепить владелец бота. Полный A→B→pass UI→check-in и timed demo пока **NOT VERIFIED**. Актуальные UUID/deeplink и ограничения — [VPS_LIVE_DEPLOYMENT_REPORT.md](VPS_LIVE_DEPLOYMENT_REPORT.md). Ни mock transport, ни CLI не считаются live MAX smoke.

## Preconditions

**Текущий live fixture, 19.09.2026:** первоначальная session уже началась, поэтому до повторного A/B flow подготовлена [новая DEMO session на 22.09, 12:30 МСК](https://max.ru/t728_hakaton_max_bot), capacity=1. В ней A уже отменил запись, B принял предложение: FULL, одна CONFIRMED booking B/pass, A CANCELLED/pass revoked, offer ACCEPTED, waitlist FULFILLED. Это реальный пошаговый bot smoke, **не timed rehearsal**. Перед полной репетицией требуется отдельно подготовить начальное состояние A CONFIRMED/B WAITING; во время репетиции скрытых DB правок нет. Все booking/join/cancel/accept выполнили пользователи в MAX.

Локально: repository + Docker, `docker compose up --build`, healthy backend, защищённый reset ниже. Одна session «Гончарный мастер-класс», capacity1, A CONFIRMED, B WAITING, coordinator membership. Данные synthetic. Demo seed уже добавляет B в очередь; во время основного показа **не нажимать join второй раз для изображения нового действия**.

Для live MAX: отдельный HTTPS backend/worker/PostgreSQL, выданный bot token, webhook и mini-app URL, A/B/coordinator реальные MAX identities, membership, заранее созданная OPEN session с future times. A записан через бот, B нажал «Встать в очередь». Оба начали диалог с ботом. Выданы только соответствующие роли; реальные credentials не публикуются. Полный worker доставляет outbox; часы/таймзона проверены. Эти preconditions не выполнены автоматически offline Compose.

**До запуска таймера** подготовить и проверить ссылку на конкретную session. Текущий coordinator UI не показывает кнопку копирования ссылки: ответственный заранее получает `id` нужного занятия из существующего authenticated `GET /api/admin/organizations/{organization_id}/sessions` (сверяет title/date/venue), убирает дефисы UUID и составляет `https://max.ru/<bot>?start=s_<uuidhex>`. Использовать реальный настроенный ник бота; подписанные auth headers не добавлять в ссылку и не показывать на экране. Передать ссылку A/B заранее, проверить открытие именно этого занятия в MAX и подготовить coordinator screen. Во время 85-секундного показа не нужны скрытый терминал, ручные изменения DB или поиск ID; подготовка не входит в тайминг.

## Роли и точные действия в MAX — 85 секунд

| Time | Actor / action | Expected result |
|---|---|---|
| 00–10 | Ведущий показывает session и роли: одно место, A записан, B ждёт | Coordinator: confirmed1, waitlisted1, active_offers0; обозначить DEMO |
| 10–20 | B открывает session deeplink `https://max.ru/<bot>?start=s_<session_uuid_without_hyphens>` и «Статус» | «Вы в очереди. Это пока НЕ запись.»; до join для full session было «Мест нет» + «Встать в очередь» |
| 20–32 | A в боте нажимает «Не смогу прийти» на своей booking | «Эта запись отменена.»; C=0, A(active offers)=1 |
| 32–45 | B получает offer от worker | «Вы в очереди. Это пока НЕ запись. Место освободилось. Подтвердите участие до HH:MM (Europe/Moscow).»; кнопки «Подтверждаю» / «Не смогу» |
| 45–55 | B нажимает «Подтверждаю» | «Вы записаны. Участие подтверждено.»; Booking CONFIRMED, Offer ACCEPTED, Waitlist FULFILLED |
| 55–65 | B открывает mini-app через настроенную кнопку бота → запись → пропуск | DEMO, title/date/venue, CONFIRMED, QR и short code |
| 65–78 | Coordinator: организация → session → проверка пропуска; вводит short code B → подтверждает | «Посещение отмечено»; checked_in1 |
| 78–85 | Coordinator повторяет тот же code | «Пропуск уже использован» с тем же CheckIn; итог confirmed1/active_offers0/checked_in1 |

85 секунд — **режиссёрский тайминг**, не измеренный live прогон. Если сеть не успела доставить offer, не показывать fake success: открыть актуальный status/дождаться worker и честно отметить задержку. M14: **NOT VERIFIED — LIVE ENVIRONMENT REQUIRED**; пользователь подтвердил отсутствие контура. Реальные timed mobile/web репетиции требуют внешней настройки по docs/LIVE_MAX_VERIFICATION.md.

## Воспроизводимая локальная репетиция (85 секунд с объяснением)

После запуска и reset, во время 00–20с показать `demo status`; 20–55с выполнить `demo scenario` и объяснить A cancellation→B offer→accept/retry; 55–85с показать counters/check-in replay, проговорить границу offline vs MAX. Команды не требуют camera/token и используют настоящую DB:

```sh
docker compose exec -T backend python -m mesto_est.demo status
docker compose exec -T backend python -m mesto_est.demo scenario
docker compose exec -T backend python -m mesto_est.demo status
```

До: confirmed1/waiting1/active_offers0/checked_in0. После: confirmed1/waiting0/active_offers0/checked_in1; scenario возвращает duplicate_checkin_reused=true. CLI выполняет этапы автоматически, не печатает сообщения будто они доставлены в MAX и не выводит pass credentials. UI вне MAX остаётся launch shell.

Фактические замеры M14 (2026-09-16, три отдельных reset/run): offline CLI scenario **2.127 / 2.184 / 1.991с**, reset **2.095 / 2.322 / 2.078с**. Это wall time команды с PostgreSQL transactions, не active presentation time. SQL-проверка каждого run подтвердила A CANCELLED, B CONFIRMED, Offer ACCEPTED, Waitlist FULFILLED, один CheckIn и сохранённый offer outbox; SENT=0 ожидаемо offline. Evidence: docs/submission/evidence/m14-repeat-demo.json. Данные после последнего reset снова готовы: A confirmed/B waiting. Live target60–90с остаётся неизмеренным; не растягивать автоматическую команду искусственной задержкой ради цифры.

## Reset procedure

```sh
docker compose exec -T backend python -m mesto_est.demo reset --organization 3f3f7aea-e160-576a-9a7c-8b2bcd59ba9b
docker compose exec -T backend python -m mesto_est.demo status
```

Новый run_id/session_id, A CONFIRMED/B WAITING, история сохранена. Не удалять volume/реальные данные. Live MAX контур несовместим с offline DEMO_MODE reset. Для следующей live репетиции coordinator отменяет старую тестовую session и создаёт/публикует новую через существующий UI; до таймера ответственный готовит новую ссылку по процедуре выше, A бронирует, B вступает в очередь. Не менять реальные MAX IDs на synthetic.

## Scanner / network fallback

Coordinator использует `window.WebApp.openCodeReader(false)` только при наличии capability: запрашивает камеру, без выбора из галереи. Поддержка камеры не гарантирована на всех версиях. При отсутствии/ошибке/denied сразу ввести short code вручную (10символов, можно XXXXX-XXXXX). Это полноценный check-in тем же backend, не обход permissions. При DB/network failure UI не подтверждает посещение; повтор после восстановления вернёт текущий CheckIn. Cancelled/expired pass не допускает новый check-in; уже существующий CheckIn возвращается как ALREADY_CHECKED_IN с прежним временем.
