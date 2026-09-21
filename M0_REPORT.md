# MILESTONE REPORT — M0

> Public edition M17: machine home paths and live object/request IDs were redacted where present; original verification outcomes and timestamps are preserved. `PRIVATE-LIVE-REF-*` values are publication labels, not API inputs.

Дата: 2026-09-16. Scope: research + architecture + implementation plan. **M0 DONE на уровне design/documentation.** Runtime-готовность продукта не заявляется.

## DONE

- Исследован весь текущий workspace: до работы только пустые `work/` и `outputs/`, исходников и Git repository нет. Другой repository не предоставлен.
- Прочитаны PROJECT CONTRACT и все 22 страницы PDF задания; выполнены text extraction и визуальная сверка страниц.
- Проверены официальные MAX Bot API, webhook, mini-app, Bridge, initData validation, deep links, buttons, code reader, platform detection и changelog. Раскрыта интерактивная схема message_callback/user.
- Подготовлены domain model, I01–I17, пять state machines, T1–T5, concurrency/idempotency/outbox/auth/security/demo, proposed tree, план M1–M14 и traceability к PDF.
- Production implementation, migrations, frontend, commit/push/PR и deployment не выполнялись.

## FILES

| Файл | Содержание |
|---|---|
| [ARCHITECTURE.md](ARCHITECTURE.md) | Полная архитектура, инварианты, 8 Mermaid diagrams, transactions, риски |
| [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) | M1–M14: цели, файлы/действия, зависимости, acceptance, проверки, риски |
| [MAX_INTEGRATION_MATRIX.md](MAX_INTEGRATION_MATRIX.md) | MAX-01–17, official URLs, дата и границы подтверждения |
| [REQUIREMENTS_TRACEABILITY.md](REQUIREMENTS_TRACEABILITY.md) | Постраничная привязка PDF, покрытие M0, разграничение design/runtime |
| [M0_REPORT.md](M0_REPORT.md) | Этот отчёт и фактическая verification evidence |

Исследовательские извлечения PDF/PNG и инструменты проверки лежат в `work/`, не являются продуктовым кодом или поставкой приложения.

## VERIFICATION

### Фактически выполненные команды и наблюдения

Рабочая директория: текущий workspace. Python runtime: `<USER_HOME>/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe`.

| Проверка | Команда / инструмент | Статус / результат |
|---|---|---|
| Инвентаризация | `Get-ChildItem -Force -Recurse` до создания документов | PASS — две пустые директории, кода нет |
| Наличие Git | `git rev-parse --show-toplevel` | NOT APPLICABLE — команда вернула `not a git repository`; diff/history недоступны |
| Поиск локальных входных материалов | `rg --files -g AGENTS.md -g '*.pdf' -g '*Место*' -g '*mesto*' '<USER_HOME>\Documents\Codex' '<USER_HOME>\.codex\attachments'` | PASS — репозиторий/задание в текущем проекте не обнаружены; затем пользователь указал PDF в Downloads |
| PDF fingerprint | `Get-FileHash -LiteralPath '<USER_HOME>\Downloads\Досуг и развлечения.pdf' -Algorithm SHA256` | PASS — hash совпадает с указанным в ARCHITECTURE |
| Первая попытка PDF text | pypdf PdfReader/extract_text | FAIL первоначально — кириллица повреждена; результат отвергнут, устранено заменой extraction engine |
| Дополнительные PDF tools | import fitz; вызов pdftotext.exe | NOT APPLICABLE — fitz/pdftotext отсутствуют; использован доступный pypdfium2 |
| Итоговое чтение PDF | pypdfium2 PdfDocument/get_textpage/get_text_range + render(scale=1.25), 22 страницы; view_image для всех листов | PASS — текст читаемый, все 22 страницы визуально просмотрены; вывод Python переведён в UTF-8 после console encoding error |
| Firecrawl | два firecrawl_search | FAIL внешнего инструмента — HTTP 402; fallback на web/browser выполнил исследование |
| MAX official research | web open/search/find/click по URL из MAX matrix; browser Update→message_callback→callback→user | PASS — содержание подтверждено; это research, не MAX integration test |
| Library research | Context7 resolve SQLAlchemy; query `/websites/sqlalchemy_en_20` | PASS — AsyncSession per task и FOR UPDATE подтверждены официальными docs |
| Дополнительный сайт конкурса | web open `https://hackathon-max.vk.company/` | NOT RUN полноценно — инструмент не открыл сайт; PDF задания прочитан, внешние регламенты проверить до сдачи |
| Document structural checks | Python command указан ниже | PASS — 17 проверок, 0 ошибок; 13 локальных ссылок без разрывов |
| Mermaid parser | Node command указан ниже | PASS — 8/8 diagrams; Mermaid 12.0.0, Node 24.18.0; синтаксис проверен, полный визуальный render схем не выполнялся |
| Backend/frontend lint/tests/build | Не запускались | NOT APPLICABLE — реализации нет по scope M0 |
| Concurrency runtime tests | Не запускались | NOT APPLICABLE — это будущие M4/M8/M10; M0 содержит review протокола |
| MAX live/mobile/web/QR smoke | Не запускались | NOT RUN — M0 design only, token/accounts/settings не предоставлены |
| Docker/CI/deployment | Не запускались | NOT APPLICABLE — M11/M12/M14 |

Точные команды проверки документов:

```powershell
& '<USER_HOME>\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' 'work\verify_m0.py'
node work/verify_mermaid.mjs
```

Parser dependencies установлены только в scratch: `npm install --prefix work/m0-tools --no-save --no-package-lock --ignore-scripts mermaid jsdom`. Это инструмент проверки документа, не dependency будущего продукта. Первый запуск завершился успешно после долгого старта; повтор с диагностикой — 8 PASS, exit 0. Технические проблемы extraction/Firecrawl обойдены подтверждёнными альтернативами; unresolved failure, нарушающих acceptance M0, нет.

Проверяющий скрипт проверяет наличие пяти файлов, UTF-8, отсутствие незаполненных маркеров, code fences, локальные links, I01–I17, T1–T5, M1–M14, MAX-01–17, количество схем и PDF hash/pages. Это структурные проверки документов, не доказательство business correctness.

### Ручная проверка внутренней непротиворечивости

| Проверенное условие | Вывод design review |
|---|---|
| Capacity | Create offer: A+1 только при F>0. Accept: C+1/A−1. Cancel: C−1, затем allocation. Expire: A−1, затем allocation. Ни один переход не требует C+A>K |
| FIFO | Все writers одной session сериализованы; joined_at назначается под lock; tie-breaker queue_seq; waitlist SKIP LOCKED не используется |
| Deadline | DB clock читается после lock; boundary equality истекла; delayed worker не делает offer допустимым |
| State machines | Offer terminal без обратного перехода; LEFT/FULFILLED entries не переиспользуются; Session cancel не запускает allocator; completed сохраняет историю |
| Retry | Accepted replay не создаёт booking после последующей отмены; cancel target immutable; check-in UNIQUE; receipt payload mismatch конфликт |
| Delivery | Inbox durable before ACK; domain+audit+outbox в transaction; lease claim отдельно от сети; повтор доставки не объявлен невозможным |
| Demo завтра, check-in сегодня | Ранний check-in явно разрешён с публикации до ends_at и не является тайным demo bypass |
| Reset | Новый run/resource IDs, старые tokens/callbacks terminal; non-demo sentinel проверяется M10 |
| Milestone dependencies | M3 пишет outbox; M5 только one-shot adapters; M6 daemon; M7 auth/shell; M8 pass; M9 full coordinator |
| Main demo flow | Для каждого шага есть actor, transport, mutation, persistence, UX и будущий acceptance test |
| PDF coverage | Каждое техническое требование из стр. 6–15 привязано к архитектуре/плану; ≤5min, presentation PDF и DATA-API включены |
| MAX-specific statements | Claims ссылаются на MAX matrix; непроверенные QR compatibility/Retry-After/dedup guarantees не выданы за факт |

Ручной review проверяет логику design. Он не заменяет обязательные будущие PostgreSQL concurrency tests и живое прохождение MAX.

## RISKS

- MAX API/CA/клиентские возможности меняются: источники перепроверять перед интеграцией и сдачей.
- QR scan совместимость по версиям не гарантирована; manual code обязателен.
- Схема DATA-API и evaluator authentication protocol требуют внешнего уточнения до M13.
- Bot token/settings, тестовые MAX actors и Railway account/budget/region нужны для соответствующих live milestones.
- Анализ дополнительных правил сайта конкурса ограничен недоступностью страницы в веб-инструменте; это не означает, что PDF не проверен.

## DECISIONS

1. Modular monolith, PostgreSQL, один domain service для bot и REST.
2. READ COMMITTED + EventSession FOR UPDATE + constraints; ACTIVE offers резервируют capacity.
3. Durable inbox/outbox; bounded retries; exactly-once business effect без обещания exactly-once сообщений.
4. Backend raw initData validation; server-side membership; no identity из frontend payload.
5. Static React из backend image; Railway только будущий provider M14; никакого deploy на M0.
6. Отдельный приватный submission material для секретов; репозиторий и публичная презентация их не содержат.

## BLOCKERS

Для M0 blockers отсутствуют. Неизвестные будущих milestones перечислены в ARCHITECTURE R08–R12/R16; отсутствие optional plugin не blocker. Полученный PDF снимает первоначальную неопределённость о задании.

## NEXT

Только M1: backend skeleton, settings, подключение PostgreSQL, Alembic baseline, health/readiness и их проверки. Реализация начинается исключительно после команды **«Продолжай M1»**.

## REASONING

**Medium достаточно** для M1: архитектурные решения уже описаны, следующий этап ограничен каркасом и подключением БД.
