# M0 — соответствие PROJECT CONTRACT и заданию

Исторический M0 audit. Текущая проверка подачи по повторно прочитанному PDF:
[SUBMISSION_CHECKLIST.md](SUBMISSION_CHECKLIST.md), M13_REPORT.md.

## Источники и метод

1. Пользователь разрешил только M0 и прямо запретил production implementation M1+.
2. PROJECT CONTRACT «Место есть», пользовательское вложение `pasted-text.txt`, прочитан полностью по разделам.
3. PDF «Досуг и развлечения.pdf», 22 страницы, предоставлен пользователем. SHA-256: `638e5de074ea38645f367d2c9d00385064a6db4c8e29036d1efc450a04c0914a`. Все страницы отрендерены и просмотрены; ключевые требования стр. 6–15 дополнительно прочитаны в тексте.
4. Первоначальный pypdf extraction повредил кириллицу; **он не использован как доказательство требований**. pypdfium2 дал читаемый текст; визуальный просмотр подтвердил содержание, в том числе двухколоночные стр. 7, 9, 10.
5. [Официальная MAX matrix](MAX_INTEGRATION_MATRIX.md) содержит дату, URL, подтверждённое поведение и ограничения. Claims об API не берутся из старых SDK.

PDF — предоставленное конкурсное задание. Его указания о сдаче материалов — требования к будущему deliverable, **не команда** сейчас загружать файлы, передавать token, регистрировать аккаунты или запускать deployment.

## PDF → архитектура → implementation acceptance

| PDF / требование | Решение M0 | Проверяемый milestone |
|---|---|---|
| Стр. 2, 5–6: конкретный пользователь, проблема, эффект | Казань, 18–30; свободное место после отмены; подтверждение без обзвона | M13 PRODUCT/PITCH; аргументированные допущения отдельно от фактов |
| Стр. 6: MVP с выданным токеном | Бот организаторов + подключённая mini-app | M5 live smoke, M14 реальный e2e |
| Стр. 6: потенциал масштабирования | Перенос одного booking/queue core на организации/площадки; меняются квоты, данные, инструкции и роли | M13 условия пилота/тиражирования |
| Стр. 7 п. 1–2: тематическая связь, основной сценарий в MAX | Работа с бесплатным занятием от очереди до check-in | M14 проверка в MAX |
| Стр. 7 п. 3: функциональность mobile/web | Callback actions + mini-app, code fallback для scanner | M7/M8/M14, реальные версии клиентов |
| Стр. 7 п. 4: JS/React рекомендованы, другие языки допустимы | React/TS UI, Python backend не противоречит заданию | M1/M7 |
| Стр. 7 п. 5: mini-app связана с ботом | Все публичные product entry points открывают MAX; raw browser без initData не авторизует | M7 auth/embed |
| Стр. 7 п. 6: API не обязателен и не даёт баллов сам по себе | Собственный API нужен UI, не добавляется ради бонуса | M13 OpenAPI/DATA-API обязательны вследствие выбранной архитектуры |
| Стр. 7 п. 7: разрешённые зависимости/API/код | Official documented API, license inventory | M12/M13 license validation |
| Стр. 7 п. 8: secrets вне repository | Env-only backend secrets; private submission packet | M1/M11/M12/M13/M14 scans |
| Стр. 7 п. 9: platform/конкурсные правила | Ссылка на legal.max.ru/ps прочитана; полная правовая экспертиза не заявлена. Сайт конкурса не удалось открыть веб-инструментом | M13/M14 проверить дополнительные регламенты и условия размещения данных |
| Стр. 7 п. 10, стр. 8,18: тестовые данные раскрыты | DEMO labels, synthetic sessions, собственная квота; no external integration claims | M7/M9/M13 |
| Стр. 7 п. 11: username бота после создания неизменен | Использовать выданный bot username как внешнюю настройку; не строить workflow на rename | M5/M14; это ограничение из PDF, отдельно не требуется новая API-функция |
| Стр. 7 п. 12, стр. 9: source freeze | Финальный commit hash либо archive checksum, неизменяемая сдаваемая версия | M14; изменение после freeze только по регламенту |
| Стр. 8: один end-to-end сценарий и объяснимый UX | Зафиксированный happy path и failure messages | M5–M10/M14 |
| Стр. 9: рабочая версия в MAX доступна при проверке | Docker local не заменяет hosted instance | M14 uptime/runbook/доступы |
| Стр. 9: README и lockfiles | Полный checklist в M13; backend/frontend зависимости фиксируются заранее | M1/M7/M13 |
| Стр. 9: Dockerfile, compose, .dockerignore, .env.example | API+worker image, postgres volume, migrations, static UI | M11 |
| Стр. 9: build ≤5 min без initial base pulls | Отдельный cold build benchmark с host и cache conditions | M11, повтор при изменении build в M14 |
| Стр. 10: презентация PDF обязательна | M13 PDF draft; M14 окончательная версия с live addresses/hash | M13/M14 render review |
| Стр. 10: служебный первый слайд | Приватная версия для жюри вне Git; public copy без credentials | M13/M14; канал передачи согласовать отдельно |
| Стр. 10: HTTPS API и OpenAPI 3.0/3.1 | Same-origin API, export из FastAPI | M13 schema, M14 HTTPS |
| Стр. 10: test accounts и data | A/B/coordinator MAX identities, воспроизводимый seed и sanitized JSON | M10/M13/M14; evaluator auth уточнить |
| Стр. 10: DATA-API.yaml, девять групп полей | План содержит все группы; формат/version не выдаётся за известный без официального образца | M13 external schema validation |
| Стр. 11: admission gates | Тема, работающий MAX, PDF presentation явно включены | M14 без пропущенных обязательных проверок |
| Стр. 12–14: продуктовая/техническая оценка, качество защиты | Архитектура/стабильность/безопасность; PRODUCT/PITCH с источниками и гипотезами | M10–M14 |
| Стр. 13: платформенный бонус не за количество функций | QR reader может быть полезной дополнительной возможностью; бонус не обещается | M8/M14, решение жюри |
| Стр. 15: bot/mini-app split, актуальные docs | Матрица MAX-01–17, повторная проверка в интеграционных milestones | M5/M7/M8/M14 |
| Стр. 16–20: As Is/To Be, метрики, pilot | Измерять время cancel→confirmation, долю восстановленных мест, manual contacts и check-in; значения пилота ещё неизвестны | M9 audit counts; M13 продуктовые гипотезы |
| Стр. 21: официальные источники — примеры, не обязательные интеграции | Не превращать список сайтов в scope API integrations | M13 честные limitations |

## Покрытие результата M0

| Запрошенный результат | Где находится |
|---|---|
| System context, components, responsibilities, data flow, bot/mini split | ARCHITECTURE §2, §11 |
| Domain model и exact invariants | ARCHITECTURE §3–4, I01–I17 |
| Booking/Waitlist/Offer/Session state machines, pass lifecycle | ARCHITECTURE §5; 5 Mermaid state diagrams |
| Transaction boundaries, concurrency | ARCHITECTURE §6, T1–T5 и race table |
| Idempotency/outbox/auth/permissions/security/failures | ARCHITECTURE §7–9 |
| Demo architecture/primary flow | ARCHITECTURE §11, sequence diagram, reset policy |
| Proposed tree | ARCHITECTURE §13 |
| MAX capability/source/behavior/limitation | MAX_INTEGRATION_MATRIX, MAX-01–17 |
| Risks and actual unknowns | ARCHITECTURE §14, R01–R16 |
| M1–M14 goals/changes/dependencies/acceptance/verification/risks | IMPLEMENTATION_PLAN |
| Design consistency/coverage verification | M0_REPORT |

## Различие соответствия design и готовности продукта

**Design-level coverage:** в M0 каждому техническому требованию назначены решение и проверка. **Runtime compliance:** ещё не доказана, потому что пользователь запретил M1+. Нет оснований утверждать, что MAX demo, сборка, concurrency или API evaluator уже работают.

Документы не подтверждают спрос, партнёрство, соблюдение всех правовых требований или результат будущего судейства. Эти вопросы не блокируют технический M0; известные внешние зависимости закреплены в плане до соответствующих этапов.
