# MILESTONE REPORT — M15

> Public edition M17: machine home paths and live object/request IDs were redacted where present; original verification outcomes and timestamps are preserved. `PRIVATE-LIVE-REF-*` values are publication labels, not API inputs.

Дата: 2026-09-16. Scope: product positioning, target audience, national scale narrative, consistency of product materials. Post-MVP editorial milestone; новые features, архитектура, code и demo mechanics исключены.

## STATUS

**DONE. CODE CHANGES: NONE.** M15 завершает редакционную задачу, а не live MAX verification. Внешний статус M14 **EXTERNAL DEPLOYMENT / LIVE MAX VERIFICATION REQUIRED** сохранён; новая редакция не делает submission READY.

## OLD POSITIONING

PRODUCT и PITCH определяли priority как «житель Казани 18–30 лет» без отдельного уровня целевого сегмента продукта. Матрица повторяла «Kazan resident aged 18–30». Пилот, demo и границы продукта читались как одна узкая аудитория; масштабирование описывалось общим переносом core без последовательности региональных проверок.

## NEW POSITIONING

**«Место есть» — сервис повторного распределения освободившихся мест в городских активностях с ограниченной вместимостью.**

**ONE-LINER:** «Возвращаем освободившиеся места в городские активности: от отмены одного участника до подтверждённого места другого внутри MAX».

Пользователь, который уже выбрал активность, но не получил место, встаёт в очередь в MAX. Когда другой участник отменяет запись, система предлагает место следующему человеку. Он подтверждает участие и получает пропуск; координатор отмечает посещение. Ожидаемое уменьшение ручного перераспределения — гипотеза для пилота, не уже измеренный результат.

## TARGET SEGMENT

Молодые жители российских городов 18–30 лет, пользующиеся городскими, культурными, спортивными или образовательными активностями с ограниченной вместимостью. Это выбранный сегмент исследования, не новая возрастная проверка в приложении и не утверждение о всём населении страны.

## PRIORITY USER

Человек уже выбрал конкретную бесплатную или доступную активность, но регистрация заполнена. Его задача — получить освободившееся место без ручного мониторинга. Задача discovery не добавляется; более широкая формулировка доступности не означает встроенную оплату.

## FIRST PILOT

**Казань / Республика Татарстан — первый планируемый пилот и конкретный рынок проверки.** Предложение: один оператор, одна площадка, несколько бесплатных сессий одного типа, две недели наблюдения. Площадка, соглашение и ответственный пока не подтверждены.

Казанские городские, парковые и культурные программы задают контекст поиска площадки. Малая серия сессий позволяет проверить одну механику. Название «Парки Казани — DEMO» не свидетельствует о партнёрстве; гончарный мастер-класс остаётся synthetic demo case.

## B2B SIDE

Организатор с ограниченной квотой, отменами, очередью и ручным распределением. Реализованный процесс даёт структурированную очередь, повторное распределение собственной/выделенной квоты и check-in/counters. Экономия времени, повышение использования квоты и удобство для координатора требуют измерений.

## CORE

Organization, Venue, Session/Capacity, Booking, Waitlist, Offer, Confirmation, Pass, CheckIn, notification flow, Audit и базовые attendance/counters.

**FULL → WAITLIST → CANCELLATION → OFFER → ACCEPT → BOOKING → PASS → CHECK-IN.**

Session соответствует EventSession; Confirmation — существующий переход accept, не новая entity. Audit/analytics означает текущий audit и счётчики, не новый dashboard. Город не меняет этот алгоритм.

## VARIABLE PART

Организации, площадки, сессии, квоты, часовой пояс, координаторы, совместимые participation rules, инструкции, communication copy, язык при необходимости, partner data и отдельно согласуемые integrations.

Возможность переноса без переписывания core — проверяемая гипотеза для совместимых процессов. Произвольные правила, готовая многоязычность и автоматический onboarding не заявляются реализованными. Исходные organization/venue сейчас требуют операторской подготовки.

## SCALING ROADMAP

| Stage | Где / кто | Что проверяем |
|---|---|---|
| 1 — PILOT | Один оператор Казани, несколько бесплатных сессий | Отмены, спрос на очередь, redistribution, attendance, workload; критерии продолжения согласовать по baseline |
| 2 — CITY | Несколько независимых организаций Казани | Подключение без custom development; повторяемость подготовки данных/ролей, обучение, исключения и стоимость подключения |
| 3 — REGION | Другие города Татарстана; потенциально Набережные Челны и Альметьевск | Перенос на нового оператора, локальные данные и совместимые правила; сначала соглашение и ответственный |
| 4 — CROSS-REGION | Организации в других регионах России | Сохранение core при адаптации контекста, оценка нужных integrations и эксплуатации |

Названия городов — направления проверки, не договорённости. Следующий шаг зависит от результата предыдущего; дат и обещаний национального охвата нет.

Контексты в PRODUCT: культура (мастер-класс, лекция, экскурсия, библиотечный клуб); спорт (тренировка, группа, любительская активность); парки/город (йога, занятия, программы); молодёжные центры (воркшоп, практикум, встреча); музеи (малые группы, бесплатные активности). Общий критерий — ограниченная квота, отмены и ожидающие.

## WHY MAX

Место освобождается асинхронно. Сообщение «Место освободилось» позволяет человеку выполнить короткое «Подтверждаю», получить статус и пропуск, затем пройти check-in в той же среде. Это объясняет MAX через последовательность действий, а не географическое обещание.

Scheduled reminders не реализованы: несмотря на упоминание reminder в желаемом narrative, оно не внесено в список готовых возможностей. Live mobile/web и delivery остаются **NOT VERIFIED — LIVE ENVIRONMENT REQUIRED**.

## FILES CHANGED

| Файл | Изменение |
|---|---|
| [PRODUCT.md](PRODUCT.md) | Product brief; четыре уровня аудитории; B2B2C; одна проблема; Why MAX/Why Kazan; core/variable; пять контекстов и четыре stage; claims/metrics/limitations |
| [PITCH.md](PITCH.md) | Согласованы 11 слайдов: сегмент отдельно от пилота, demo case отдельно от продукта, core/variable и staged roadmap; live/market caveats сохранены |
| [docs/submission/PITCH.pdf](docs/submission/PITCH.pdf) | Все 11 слайдов заново экспортированы из PITCH.md в прежнем оформлении; footer сохраняет synthetic/live/pilot caveats |
| [README.md](README.md) | Новое определение, one-liner, priority user/B2B/pilot, роль MAX и краткий roadmap; различены M15-тексты и исторический M14 snapshot; команды не менялись |
| [DEMO.md](DEMO.md) | Только вводный абзац: Казань — pilot, мастер-класс — synthetic case; все прежние действия, тексты сообщений, команды и тайминги сохранены |
| [SUBMISSION_CHECKLIST.md](SUBMISSION_CHECKLIST.md) | Редакция M15 отделена от технических evidence M14; аудитория/roadmap/PDF актуализированы; требуется новый freeze перед сдачей |
| [FINAL_REQUIREMENTS_MATRIX.md](FINAL_REQUIREMENTS_MATRIX.md) | M15 editorial addendum; R01 — сегмент/priority/pilot, R60 — конкретные потенциальные направления. Все статусы требований сохранены |
| [M15_POSITIONING_REPORT.md](M15_POSITIONING_REPORT.md) | Этот отчёт: решения, классификация старых формулировок, claims и verification |

### Проверены и сохранены

- **ARCHITECTURE.md:** текущее описание не ограничивает рынок Казанью; техническая архитектура не редактировалась.
- **FINAL_TECHNICAL_REPORT.md:** исторический технический результат M14; упоминания Казани относятся к synthetic demo. Не редактировался и не выдаётся за fresh M15 test run.
- **IMPLEMENTATION_PLAN.md, DOMAIN_API.md, SCHEMA.md, MAX sources, API/schema/config:** без изменений.
- **M0–M14 reports, docs/history, M14 review/evidence:** сохранены как история принятого scope и выполненных проверок.
- **M14 ZIP, SHA256 sidecar, verification sidecar и SOURCE_MANIFEST.json:** сохранены побайтно. Manifest относится к M14, не к новым текстам. Новый source archive не создавался.

## REPOSITORY-WIDE TEXTUAL AUDIT

Поиск выполнен по всему доступному repository через rg: русский/английский Kazan, Казань/Татарстан, варианты 18–30, мастер-классы, узкие формулировки аудитории и сильные market claims. Отдельно проверены текущий PDF и presentation source. Blind global replace не выполнялся.

| Найденное место / формулировка | Классификация | Решение |
|---|---|---|
| PRODUCT User: «житель Казани 18–30 лет» | Ошибочно смешаны продуктовый сегмент и первый контекст | Разделены segment / priority / second actor / pilot |
| PITCH slide 3 и прежний PDF: та же аудитория | Текущее product positioning | Обновлены MD и все PDF-слайды |
| FINAL_REQUIREMENTS_MATRIX R01: «Kazan resident aged 18–30» | Текущая формулировка аудитории | Обновлена с отдельным Kazan pilot |
| R60, PRODUCT/PITCH Scaling: общий перенос без следующего контекста | Недостаточно конкретный план | Добавлены четыре stage и потенциальные направления; статус переноса остаётся NOT VERIFIED |
| README/DEMO, seed/test fixtures, test-data.json, screenshots/evidence names: Казань, гончарный мастер-класс | Demo / начальный пилот | Сохранены названия/IDs и механика; в prose пояснён уровень demo case |
| M13_REPORT.md, docs/history/ARCHITECTURE_M0-M12.md, REQUIREMENTS_TRACEABILITY.md | Исторический scope M0/M13 | Сохранены; не являются текущим market brief |
| docs/M14_FRONTEND_DOCS_REVIEW.md и docs/M14_JUDGE_ATTACK.md: young Kazan participants / первоначальный rollout | Исторический review и гипотеза первого пилота | Сохранены; текущее решение описано в M15 и R60 |
| ARCHITECTURE.md / FINAL_TECHNICAL_REPORT.md | Техническое описание / фактические demo evidence | Неверной глобальной географической границы нет; изменений не требуется |
| Старые упоминания reminders в M0/M5/M6 plan/history | Отложенный scope, не существующая feature | В M15 явно указано отсутствие scheduled reminders; код/история не менялись |
| «сервис для Казани», «только бесплатные мастер-классы», безусловные национальные обещания | Точные искомые формулировки | В текущих product materials не обнаружены; не подменялись абстрактной массовой аудиторией |

## CLAIMS AUDIT

### FACTS — CONFIRMED FACT

- В существующем коде реализованы limited capacity, FIFO, offer/confirmation, pass, check-in, audit и notification flow; технические evidence — M14.
- Гончарный мастер-класс — synthetic demo; его механика сохранена.
- Подтверждённого live MAX-контура, пилотного соглашения и измеренного эффекта нет.
- Городские/возрастные формулировки M15 не добавляют API-ограничений или новых integrations.

### HYPOTHESES

- Выбранный сегмент испытывает неудобство ручного ожидания.
- Персональное предложение может снизить ручную работу и улучшить использование квоты.
- Новая организация с совместимым процессом сможет подключиться без custom development.
- MAX удобен для короткого подтверждения после асинхронного изменения availability; фактическую доставку/UX нужно проверить.

### PILOT TARGETS

Измерить cancellations, waitlist demand, redistribution rate, attendance и coordinator effort. До старта согласовать baseline/окно/критерии. Offer acceptance не смешивается с долей повторно распределённых мест; у новых показателей не заявлен готовый dashboard или уже собранные данные.

### SCALING OPPORTUNITIES

Совместимые ограниченные группы в культуре, спорте, парках, молодёжных центрах и музеях; сначала Казань, затем потенциально Татарстан и другие регионы. Не заявлены партнёры, национальные показатели спроса, миллионы пользователей или готовность масштабной эксплуатации.

## CONSISTENCY CHECK

| Проверка | Результат |
|---|---|
| 1. Казань в актуальном positioning — первый pilot, не граница продукта; исторические исключения классифицированы | PASS |
| 2. Priority user конкретен: активность выбрана, регистрация заполнена | PASS |
| 3. Сегмент не расширен до всего населения: 18–30 + limited-capacity activities + конкретная задача | PASS |
| 4. Одна проблема: повторное распределение освободившейся квоты | PASS |
| 5. Discovery/агрегатор и ticketing не появились | PASS |
| 6. MAX объяснён через async notification → confirmation → status/pass/check-in | PASS |
| 7. Неизменяемое core перечислено и связано с существующей моделью | PASS |
| 8. Variable part перечислена с границами конфигурации и будущей адаптации | PASS |
| 9. Roadmap из четырёх stage с проверками и без выдуманных соглашений | PASS |
| 10. Facts / hypotheses / pilot targets / scaling opportunities разделены | PASS |

## CODE CHANGES

**NONE.** SHA256 baseline снят до редактирования для 252 repository files и трёх внешних M14 artifacts. Repository не имеет HEAD; все source files untracked, поэтому пустой git diff сам по себе недостаточен.

Побайтовое сравнение подтверждает неизменность 150 технических файлов (backend, frontend, scripts, CI, Compose/env/API), архитектуры и M14 technical report. Изменены только шесть существующих Markdown-файлов и presentation PDF; добавлен этот Markdown-отчёт. Demo после удаления единственного нового вводного абзаца полностью совпадает с прежним текстом; fenced commands README/DEMO идентичны.

Инструменты генерации PDF/проверки находятся только в рабочем scratch `work/m15`, вне repository; новые product scripts не добавлены. Commit/push/deployment не выполнялись.

## VERIFICATION

Команды PowerShell; если не указано иначе, cwd — `outputs/mesto-est`. Статусы относятся к M15 documentation checks, не к повторному выполнению M14 runtime suite.

| Command / check | Status | Actual result |
|---|---|---|
| `git status --short`; `git diff --stat`; `git diff --check` | PASS | Unborn/untracked repository, tracked diff пуст; дополнительно применено SHA256 comparison |
| Repository-wide `rg`, точная команда ниже / task root | PASS | Сопоставлены актуальные product statements, historical scope и synthetic data; классификация выше |
| `backend/.venv/Scripts/python.exe scripts/verify_submission.py` | PASS | OpenAPI standard/parity: 23 operations, 14 DATA-API references; обязательные файлы, 11-slide source, YAML |
| `backend/.venv/Scripts/python.exe scripts/verify_submission.py --strict` | BLOCKED | Exit 2: прежние external gaps — official schema/version/validator и live HTTPS URL. Это не blocker редакционного M15 |
| `& '<USER_HOME>/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe' work/m15/audit.py` / task root | PASS | Allowlist только docs/PDF; 150 technical files и M14 artifacts unchanged; demo/commands unchanged; Markdown fences/tables и 193 локальные ссылки; все 11 PDF pages совпадают с bullets PITCH; matrix statuses unchanged |
| `& '<USER_HOME>/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe' work/m15/create_pitch.py` / task root | PASS | 11 страниц, прежний visual template, без переполнения content area |
| `& '<USER_HOME>/.cache/codex-runtimes/codex-primary-runtime/dependencies/native/poppler/Library/bin/pdftoppm.exe' -scale-to 1280 -png outputs/mesto-est/docs/submission/PITCH.pdf work/m15/pitch-pages/slide` / task root | PASS | 11 PNG; просмотрены все страницы, отдельно roadmap в полном размере; обрезаний/наложений не выявлено |
| Full backend/concurrency/frontend/Docker suite | NOT RUN | Production code не менялся; повтор не нужен для positioning-only milestone |
| Live MAX/mobile/web/pilot results | NOT VERIFIED | LIVE ENVIRONMENT REQUIRED; M15 не выдаёт новые проверки рынка/платформы за PASS |
| Gitleaks 8.30.1, точная команда ниже | PASS | Exit 0, no leaks found в current source по repository scan configuration |

Точная команда текстового поиска из task root:

```powershell
rg -n -i 'Kazan|18[–—-]30|18.?30|сервис для Казани|только бесплатн|Казахстан|Kazakhstan|федеральн|миллион|всех россиян' outputs/mesto-est --glob '*.md' --glob '*.json' --glob '*.yaml' --glob '!package-lock.json' --glob '!SOURCE_MANIFEST.json'
```

Точная команда secret scan из repository:

```powershell
$repoPath=(Get-Location).Path
docker run --rm -v "${repoPath}:/repo:ro" -w /repo ghcr.io/gitleaks/gitleaks@sha256:c00b6bd0aeb3071cbcb79009cb16a60dd9e0a7c60e2be9ab65d25e6bc8abbb7f dir /repo --config /repo/.gitleaks.toml --redact --no-banner
```

Отдельный Markdown lint workflow в repository не настроен. Локальные ссылки и fenced blocks проверены scratch-аудитором; действующий submission verifier выполнен без изменения кода. Проверка 14 DATA-API references в M15 — статическая contract validation, не новый HTTP/DB E2E run.

## RISKS

- Сегмент 18–30, частота проблемы и B2B-эффект требуют интервью/baseline; национальные показатели не заявлены.
- Первый пилот выбран, но оператор/площадка/соглашение и реальные участники не подтверждены.
- Новый оператор может потребовать другую организационную процедуру или rules; переносимость проверяется по стадиям, не обещается универсально.
- Availability в MAX, реальные mobile/web UX и камера требуют live verification; reminder, payment, новые integrations и onboarding не появляются от изменения текста.
- M14 manifest/архив сохранены как исторические. Обновлённые материалы M15 потребуют нового source freeze вместе с реальными адресами перед фактической сдачей.
- DATA-API schema остаётся UNCONFIRMED; официальный ответ нужно учесть, когда он появится.

**M15 DONE. Разработка остановлена; следующая работа требует новой команды пользователя.**
