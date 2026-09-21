# M16 — реальная mini-app после подключения

> Public edition M17: machine home paths and live object/request IDs were redacted where present; original verification outcomes and timestamps are preserved. `PRIVATE-LIVE-REF-*` values are publication labels, not API inputs.

## Статус 20.09.2026

**Подключение mini-app подтверждено пользователем:** «Миниприложение подключили». Ожидание привязки организаторами снято. Отдельное доказательство отправки формы больше не блокирует дальнейшую проверку: подключение уже сообщено как выполненное.

**REAL MAX MINI-APP E2E: IN PROGRESS. Android launch + MAX auth + pass UI — PASS.** Пользователь B подтвердил «Код и qr есть, всё окей», затем «Платформа андроид». В production safe logs: detail 200 в 11:21:32 UTC и pass_view 200 с 11:21:35 UTC; actor сопоставлен с владельцем booking B через read-only DB, DEV auth выключен. [Android evidence](docs/submission/evidence/m16-vps-android-pass.json).

Это подтверждает работу `window.WebApp.initData` в реальном frontend и принятую backend MAX-подпись для запроса пропуска. Scanner и остальные Bridge capabilities этим не проверены. Версия Android/MAX клиента пока не записана. **Android coordinator/manual check-in, повтор без дубля и B USED UI — PASS** по отдельному шагу ниже. **MAX Web mini-app и экран использованного пропуска — PASS по подтверждению пользователя**, см. отдельную границу evidence ниже.

## Свежие независимые проверки

- **20.09.2026 11:18:56 UTC — PASS:** внешний HTTPS mini-app, HTML/production JS/CSS, `/health`, `/ready`, runtime/OpenAPI parity. Anonymous bookings API — 401; webhook без secret — 403. [Evidence](docs/submission/evidence/m16-vps-after-connection-https.json).
- **20.09.2026 11:19:19 UTC — PASS, read-only DB:** текущая DEMO session FULL, capacity 1; A CANCELLED/pass revoked; B CONFIRMED с одним неотозванным pass; check-in 0. Offer ACCEPTED, waitlist FULFILLED, четыре domain notifications SENT. Занятие начинается 22 сентября в 12:30 МСК. Текущий сценарий не сбрасывался.
- **20.09.2026 11:20:48 UTC:** production=true, DEV auth=false, demo mode=false. В отобранных safe logs последних 30 минут ещё нет относимых booking/pass/check-in запросов. Это не ошибка приложения и не доказательство успешного запуска: ждём реальный пользовательский шаг.

Команды из task workspace:

```powershell
& outputs/mesto-est/backend/.venv/Scripts/python.exe work/m16-vps/verify_submission_url.py --evidence-name m16-vps-after-connection-https.json
& work/m16-vps/ssh-venv/Scripts/python.exe work/m16-vps/remote.py work/m16-vps/active-demo-state.sh --timeout 35 --save-private
& work/m16-vps/ssh-venv/Scripts/python.exe work/m16-vps/remote.py work/m16-vps/miniapp-access.sh --timeout 35 --save-private
```

Все три команды завершились exit 0. Первые две доказывают доступность/состояние, третья собирает безопасные метаданные; её успешное выполнение **не** считается live auth PASS. [Connection/state evidence](docs/submission/evidence/m16-vps-miniapp-connected.json).

## Выполненный пользовательский шаг B — Android

С аккаунта **B** открыть внутри MAX:

[Запись B в mini-app](https://max.ru/t728_hakaton_max_bot).

Пользователь открыл **«Мой пропуск»** по инструкции и подтвердил QR/короткий код на Android. Сами pass credentials и initData в чат не передавались. Отдельные визуальные поля (точная дата, venue и DEMO marker) ещё не перечислены пользователем, поэтому их поэлементный visual PASS не заявляется.

Верификация объединяет user report с соответствующим защищённым `pass_view` HTTP 200, production guard и владельцем booking в DB. Safe logs не содержат raw headers/initData/QR/short code. Статус-only запись лога без action не приписывается определённому endpoint; идентификация операции основана на существующем route action, а связь с текущей записью — на ответе пользователя и DB-сверке владельца.

## Выполненный шаг — первый и повторный check-in

1. Сохранить короткий код B приватно до первого check-in: после входа UI его скроет.
2. A/coordinator: **Все записи → Вход для координатора → Парки Казани — DEMO → Гончарный мастер-класс, 22 сентября 12:30 → Проверить пропуск**.
3. Ввести код, нажать **«Отметить посещение»**. Ожидается «Посещение отмечено»/201. Повторить тем же кодом: «Пропуск уже использован»/200, один CheckIn и прежний timestamp. Коды в evidence не публиковать.
4. Пользователь подтвердил USED у B: «На телефоне В видно, что он уже использован». Затем отдельно подтвердил сообщение «Пропуск уже использован» у A: «Да, на A видно это сообщение».

**Фактический результат — PASS:** первый реальный запрос A в 11:26:38 UTC вернул 201; повтор в 11:27:28 UTC вернул 200. Read-only DB в 11:28:42 UTC: ровно один CheckIn `PRIVATE-LIVE-REF-009`, созданный в 11:26:37.982776 UTC; booking B CONFIRMED, один неотозванный pass. Начальная фраза «при повторном использовании ничего не происходит» уточнена пользователем: и B USED, и ответ A отображаются. Дефект не подтверждён; runtime не менялся. [Check-in evidence](docs/submission/evidence/m16-vps-android-checkin.json).

Тело live HTTP-ответа не перехватывалось: доказательство составляют safe request logs, последующая DB-сверка и сообщения пользователя. Read-only сбор:

```powershell
& work/m16-vps/ssh-venv/Scripts/python.exe work/m16-vps/remote.py work/m16-vps/miniapp-access.sh --timeout 35 --save-private
& work/m16-vps/ssh-venv/Scripts/python.exe work/m16-vps/remote.py work/m16-vps/verify-pass-owner.sh --timeout 35 --save-private
& outputs/mesto-est/backend/.venv/Scripts/python.exe work/m16-vps/record_android_checkin.py
```

Все три команды — exit 0. Evidence не содержит QR, short code, initData или токены. Агент не выполнял business mutations.

## Выполненный шаг — MAX Web mini-app и пропуск

На инструкцию открыть mini-app в MAX Web, перейти к записи и «Мой пропуск», проверить использованное состояние без действующего QR пользователь ответил: **«Всё то же, работает на Web»**. Это реальная ручная проверка, не browser fixture. Результат: **PASS — USER REPORTED**. [Web evidence](docs/submission/evidence/m16-vps-web-pass.json).

Свежий read-only сбор safe logs в **11:47:33 UTC**: production=true, DEV auth=false, demo mode=false. Логи содержат успешные защищённые pass_view, но не записывают платформу/браузер; поэтому не утверждается независимая привязка конкретного HTTP-запроса к Web. Версия клиента не записана. Авторизация Android ранее сопоставлена отдельно; для Web основание платформенного результата — ответ пользователя.

Команды из task workspace, обе exit 0:

```powershell
& work/m16-vps/ssh-venv/Scripts/python.exe work/m16-vps/remote.py work/m16-vps/miniapp-access.sh --timeout 35 --save-private
& outputs/mesto-est/backend/.venv/Scripts/python.exe work/m16-vps/record_web_pass.py
```

## VPS во время ручной E2E проверки

**20.09.2026 11:49:49 UTC — PASS, моментный снимок:** 2 logical CPU; общая занятость CPU за одну секунду 9.73%; доступно RAM около 2.73 GiB из 3.82 GiB, swap не используется. Контейнеры backend/PostgreSQL/worker занимают соответственно 87.63/47.85/58.04 MiB; backend и PostgreSQL healthy, worker running. Свободно на диске около 48.95 GiB. Amnezia running, UDP 300 и x-ui TCP 20530 слушают. Это не замер пика и не нагрузочный тест. [Resource evidence](docs/submission/evidence/m16-vps-e2e-resources.json).

```powershell
& work/m16-vps/ssh-venv/Scripts/python.exe work/m16-vps/remote.py work/m16-vps/e2e-resources.sh --timeout 35 --save-private
```

Команда завершилась exit 0; только read-only операции, перезапусков нет.

## Оставшиеся live проверки

- MAX Web coordinator: счётчик «Пришли = 1» и повторный ручной ввод кода; DB count = 1 и Android manual check-in уже проверены.
- Нативный scanner/камера при доступности — отдельно от успешного ручного ввода.
- Оставшиеся failure paths, полные репетиции и final freeze по [checklist](docs/LIVE_MAX_VERIFICATION.md).

До реальных результатов оставшиеся шаги — **NOT VERIFIED**. Никакого synthetic initData, auth bypass, изменения production DB ради положительного результата или нового product scope. Ранее подтверждённая DATA-API 1.0 и собственный VPS остаются текущей технической основой. M16 в целом ещё не объявлен завершённым.
