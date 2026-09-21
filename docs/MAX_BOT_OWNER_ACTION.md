# Подключение mini-app через форму организаторов — M16

**20.09.2026 — mini-app подключили:** пользователь подтвердил подключение организаторами. Ожидание привязки снято; дальнейшая реальная проверка запуска B, signed initData/Bridge, pass/check-in и mobile/web — [текущий live report](../M16_MAX_E2E_REPORT.md). Указания ниже об ожидании подключения отражают прежний этап; M16 целиком ещё не завершён.

## Что передать в форме

**Единственный URL мини-приложения для формы:**

**[https://147.45.216.95/miniapp/](https://147.45.216.95/miniapp/)**

Бот: **t728_hakaton_max_bot**. Решение: **«Место есть»**.

Пользователь уже передал адрес сообщением. **Отправка через требуемую организаторами форму пока не подтверждена; подключение mini-app также не подтверждено.** Адрес формы нужно брать из сообщения самих организаторов: в материалах этой задачи он не зафиксирован, поэтому здесь не подставляется.

## Кто выполняет следующий шаг

1. **Пользователь** заполняет форму организаторов, указывает URL выше и username выданного бота, затем сохраняет подтверждение отправки. Сообщение с адресом не считается автоматически отправленной формой.
2. **Организаторы**, управляющие выданным ботом, прикрепляют к нему mini-app и подтверждают подключение либо сообщают точную ошибку.
3. **Пользователь и команда** после подтверждения открывают mini-app кнопкой в существующем боте, затем проверяют её на реальных MAX mobile и web. Отдельный deeplink для заполнения формы не нужен.

Собственный VPS и HTTPS обслуживает команда пользователя. Организаторский hosting, Railway или отдельный API не требуются; используются стандартные MAX Bot API и Bridge. Самостоятельный доступ пользователя к MAX Business для этого выданного бота не предполагается. Токены, пароли, initData и DB credentials в форму не включаются; действующий webhook не меняется ради привязки mini-app.

Эта редакция документа не отправляет форму или сообщение организаторам.

## Что уже зафиксировано и что осталось

- **Готовность адреса до подключения: PASS, 19.09.2026 18:24:59 UTC.** Внешняя проверка подтвердила trusted HTTPS, production HTML/JS/CSS и health/ready HTTP 200; [URL evidence](submission/evidence/m16-vps-submission-url.json). **18:26:45 UTC:** PostgreSQL/API healthy, full worker работает, действующая subscription сохранена, booking B CONFIRMED; [runtime evidence](submission/evidence/m16-vps-before-connection.json). Это не проверка запуска mini-app внутри MAX.
- Реальный бот-сценарий A отменяет → B получает offer → принимает завершён: состояние БД проверено **19.09.2026 09:37:07 UTC**, /status и detail B сопоставлены со снимком **12:07:56 UTC**. [Evidence B accept](submission/evidence/m16-vps-live-b-accepted.json), [evidence B status](submission/evidence/m16-vps-b-status-screenshots.json).
- Ошибка «Нет мини-приложения для запуска» зафиксирована **19.09.2026 12:10:48 UTC**. [Evidence](submission/evidence/m16-vps-miniapp-launch-blocked.json). Она подтверждает отсутствие доступного запуска в тот момент, но не доказывает запрет IP URL платформой.
- **Real mini-app launch / signed initData / pass UI / check-in / full mobile-web E2E: NOT VERIFIED.** После подключения следовать [checklist до и после подключения](LIVE_MAX_VERIFICATION.md). Текущую live booking B не сбрасывать.
- **DATA-API SCHEMA STATUS: CONFIRMED FROM ORGANIZER REFERENCE** — [example-data-api](https://gitverse.ru/stasnorman/example-data-api), версия 1.0; [локальная проверка выполнена](submission/DATA_API_VERIFICATION.md). Это не подтверждает live mini-app.
