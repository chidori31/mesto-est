# Место есть — 11 слайдов

**20.09.2026 — mini-app подключили:** пользователь подтвердил подключение организаторами. Ожидание привязки снято; дальнейшая реальная проверка запуска B, signed initData/Bridge, pass/check-in и mobile/web — [текущий live report](M16_MAX_E2E_REPORT.md). Указания ниже об ожидании подключения отражают прежний этап; M16 целиком ещё не завершён.

Позиционирование M15 сохранено; M16 обновляет только данные технической проверки. [PDF M15](docs/submission/PITCH.pdf) — историческая редакция, первый слайд PDF ещё не обновлён для финальной подачи. Собственный VPS и bot smoke работают; полный live E2E не подтверждён, пилот не подтверждён. Технические результаты и source ZIP M14 — исторический snapshot; перед подачей нужен новый freeze.

## 1. Technical verification

- Решение: «Место есть», MAX bot + mini-app. [MAX bot](https://max.ru/t728_hakaton_max_bot), [HTTPS API](https://147.45.216.95/health), [OpenAPI](https://147.45.216.95/openapi.json). VPS/TLS/webhook и real bot A cancel → B offer/accept PASS. Запуск mini-app: «Нет мини-приложения для запуска» — требуется владелец бота; initData/pass UI/check-in и full E2E **NOT VERIFIED**.
- Repository URL / commit: **NOT PROVIDED**. M14 source ZIP + SHA256 фиксируют технический аудит; тексты M15 требуют нового submission freeze.
- Local launch: `docker compose up --build`; health/ready; A→B→pass→check-in. Application/domain runtime после M14 не менялся; submission tooling/tests обновлены под DATA-API 1.0.
- Роли: A participant, B participant, coordinator одной organization. Synthetic local data отдельно от live accounts.
- OpenAPI 3.1 + DATA-API 1.0: [validator/strict verifier и 7 локальных tests PASS](docs/submission/DATA_API_VERIFICATION.md), 23 operations, 14 checks + 1 cleanup. Upstream exit 0, 12 предупреждений о внешних inputs. PostgreSQL 17.11, synthetic auth; live authenticated scenario **NOT VERIFIED**.
- Credentials только закрытым каналом жюри. PRIVATE_HANDOFF_TEMPLATE пуст; рабочие токены в публичный PDF не включаются.

## 2. Problem

- Ограниченное место после отмены не всегда автоматически переходит следующему желающему.
- Пользователь может вручную следить за записью или писать организатору; организатор ищет и подтверждает замену.
- Гипотеза: персональное предложение с дедлайном уменьшит ручную работу и поможет повторно использовать квоту.
- Частота проблемы и размер эффекта не измерены. Не каждое освободившееся место пропадает.

## 3. User / evidence

- Сегмент: молодой житель российского города 18–30 лет, участвующий в активностях с ограниченной вместимостью.
- Приоритет: уже выбрал конкретную бесплатную или доступную активность, но мест нет. Хочет получить освободившееся место без ручного мониторинга.
- Вторая сторона: организатор с ограниченной квотой, отменами, очередью и ручным распределением.
- Казань — первый планируемый пилот. Сегмент — гипотеза; evidence сейчас: локальные тесты и synthetic demo, без интервью и соглашений.

## 4. AS IS

- Полная запись → отмена в чате → координатор вручную ищет замену → уточняет состав группы.
- Ответы приходят в разное время; участнику трудно отличить «жду» от «записан».
- Место может остаться незаполненным, а координатор — потратить время на переписку.
- Это моделируемый процесс для проверки на пилоте, не наблюдение у названной организации.

## 5. Product / TO BE

- «Место есть» — сервис повторного распределения освободившихся мест в городских активностях с ограниченной вместимостью.
- Возвращаем освободившиеся места в городские активности: от отмены одного участника до подтверждённого места другого внутри MAX.
- Отмена → персональный offer с дедлайном → подтверждение → пропуск → участие. FIFO-очередь пока НЕ запись.
- B2C: уведомление и понятный статус. B2B: очередь, повторное использование квоты и check-in data. Экономию времени ещё нужно измерить.

## 6. Казань — DEMO CASE

- Синтетический «Гончарный мастер-класс», capacity 1: A записан, B ждёт. Это пример одной ограниченной квоты.
- План показа 85 с: A отменяет → B подтверждает → получает pass → coordinator вводит short code → повтор не создаёт CheckIn.
- Локальный PostgreSQL flow проверен в M14. Live MAX mobile/web: **NOT VERIFIED — LIVE ENVIRONMENT REQUIRED**; 85 с пока не измеренный live результат.
- Manual code — fallback без камеры. Demo не означает партнёрство с площадкой или проведённый пилот.

## 7. Effect hypotheses / metrics

- Гипотезы: меньше ручного перераспределения, больше повторно использованных мест; масштаб эффекта неизвестен.
- Pilot targets: cancellations, waitlist demand, redistribution rate, attendance и coordinator workload.
- Redistribution: заменённые места / освобождённая квота. Offer acceptance: ACCEPTED / terminal offers. Это разные показатели.
- До старта согласовать baseline, окно наблюдения и критерии продолжения; наблюдать reliability. Результатов пилота пока нет.

## 8. Why MAX / architecture

- Место освобождается асинхронно. MAX сообщает «Место освободилось»; пользователь отвечает «Подтверждаю» и получает статус и пропуск.
- Отмена, уведомление, подтверждение и check-in связаны одним messenger-first flow; бот и mini-app используют общий backend.
- FastAPI modular monolith + PostgreSQL + worker + React/TypeScript mini-app. Session lock; CONFIRMED + ACTIVE offers ≤ capacity.
- Domain + outbox atomic; delivery at-least-once. Verified initData и organization permissions. Live MAX не проверен; scheduled reminders в MVP нет.

## 9. Scale: core / variable part

- CORE: Organization, Venue, Session/Capacity, Booking, Waitlist, Offer/Confirmation, Pass, CheckIn, notifications, Audit и базовые counters.
- VARIABLE: организации, площадки, сессии, квоты, координаторы, совместимые правила, инструкции, тексты, язык, partner data и нужные integrations.
- Возможные контексты: культура, спорт, парки, молодёжные центры, музеи — там, где есть ограниченная квота, отмены и ожидающие.
- Гипотеза переноса: сохраняется booking/waitlist core. Self-service onboarding, многоязычность и внешние integrations не заявлены готовыми.

## 10. Казань / Татарстан: pilot roadmap

- 1 — PILOT: Казань, один оператор, несколько бесплатных сессий, две недели. Проверить cancellations, demand, redistribution, attendance и effort.
- 2 — CITY: несколько независимых организаций Казани. Проверить подключение без custom development, зафиксировать исключения.
- 3 — REGION: другие города Татарстана. Набережные Челны и Альметьевск — потенциальные направления, без договорённостей.
- 4 — CROSS-REGION: другие регионы России. Проверить тот же core с новыми данными и правилами. Пилот не подтверждён; каждый шаг зависит от предыдущего.

## 11. Roadmap / risks / team

- До пилота: отдельная live MAX/HTTPS-проверка, mobile/web репетиции, реальные роли, оператор и выделенная квота; затем новый submission freeze.
- Риски: спрос и экономия не подтверждены; доставка/камера требуют live проверки; новый оператор может потребовать адаптации процесса.
- Нет Timepad, Добро.рф, payment, Пушкинской карты; только собственная/выделенная квота. DATA-API 1.0 прошла structural/local HTTP validation; остаётся live acceptance после привязки mini-app владельцем бота.
- Команда reset. Капитан и основной разработчик — Афанасенков Тимофей Игоревич по сведениям M17. Подтверждение индивидуальных работ, включая первоначальных участников, ведётся в [CONTRIBUTIONS.md](CONTRIBUTIONS.md); формальный состав не назначает авторство автоматически.
