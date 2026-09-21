# MILESTONE REPORT — M17

Дата подготовки: **21.09.2026**. Scope: public GitHub publication и contribution governance; deployment M16 не изменялся.

## Status

| Поле | Фактическое состояние |
|---|---|
| STATUS | **IN PROGRESS — публикация явно разрешена, repository создан; commit/push и проверки ниже выполняются** |
| PUBLIC REPOSITORY | [chidori31/mesto-est](https://github.com/chidori31/mesto-est); создан по явному разрешению пользователя, POST → 201 |
| VISIBILITY | **PUBLIC**, подтверждено GitHub API |
| DEFAULT BRANCH | `main` (локальная и GitHub default branch) |
| LATEST COMMIT | Отсутствует: исходный repository не имеет commits |
| SECURITY SCAN | PASS: финальный Gitleaks candidate scan, exit 0; отдельно frontend bundle и exact-known-secret audit |
| GIT HISTORY SECRET SCAN | NOT AVAILABLE — отсутствуют commits, refs и reflog; история не переписывалась |
| CONFIDENTIAL MATERIAL AUDIT | PASS: официальный PDF отсутствует; свой PDF/screenshots проверены; public redactions и exclusions применены |
| README | PASS: public positioning/launch/limitations/contribution policy |
| CONTRIBUTING | PASS: fork/branch → PR → review → merge → evidence |
| CONTRIBUTIONS | PASS: фактические основания отделены от формального состава |
| SECURITY.md | PASS: private reporting, без личного email |
| CODEOWNERS | PASS: `* @chidori31`; аккаунт проверен через authenticated GET /user |
| LICENSE | NO LICENSE для собственного кода; USER DECISION REQUIRED для выбора. Сторонний DATA-API `licence.md` сохранён |
| CI | LOCAL REQUIRED CHECKS PASS; REMOTE CI NOT RUN — до первого push |
| BRANCH PROTECTION | PENDING — применяется после первого push; planned settings в governance runbook |
| PRODUCTION CODE CHANGES | NONE; все 87 runtime/config файлов совпадают с исходным SHA256 и в working tree, и в staged Git blobs |
| NEW TEAM CONTRIBUTION POLICY | PR-based; collaborator permissions не выдавались |

## Security / confidentiality

Проверены все собственные tracked/untracked/ignored файлы; dependency trees отдельно инвентаризированы. Git изначально unborn, existing history не уничтожалась. Установленный Git Credential Manager подтвердил authenticated account `chidori31`; token получен только в память и не сохранён в source/logs.

Gitleaks **8.30.1** получен из официального release, ZIP SHA256 сверён с опубликованными checksums и GitHub asset digest. Первый scan без project allowlist: **exit 1**, семь findings; каждое вручную подтверждено как SHA256 integrity metadata. Финальный narrow allowlist ограничен тремя файлами и четырьмя JSON property names (условие file AND anchored line), без исключения всей документации. Отдельный bundle scan — **exit 0**, без findings.

Шесть известных рабочих secrets, включая переданные ранее MAX/DB/webhook/SSH credentials, не обнаружены в собственных файлах и извлечённом тексте PDF. Значения в отчёт не включались. Два `.env.example` содержат безопасные шаблоны. Публичный CA PEM оставлен, private keys не найдены.

17 screenshots проверены OCR и по происхождению local fixtures; единственный PDF — собственный исторический PITCH, 11 страниц, без вложений/контактов/секретов. Официальный закрытый PDF задания в repository не копировался. Рабочие пути и live IDs в собственных отчётах обезличены; оригиналы сохранены вне Git.

**Рекомендация до публичной демонстрации/передачи:** перевыпустить ранее отправленный в чат MAX bot token и сменить ранее отправленный SSH password. Это рекомендация из-за прежней передачи, а не обнаружение credential в публикуемом source. M17 не изменял server secrets и не выполнял rotation/deploy.

Полный список **PUBLIC_SAFE / EXCLUDE_FROM_PUBLIC_REPO** — [PUBLICATION_SCOPE.md](docs/PUBLICATION_SCOPE.md). Исключены private env/keys, dumps/logs, cache/build/dependencies, agent scratch, закрытый operator rollback runbook и исходные неочищенные audit artifacts.

## Authorship

Капитан и основной разработчик **Афанасенков Тимофей Игоревич** указан на основании постановки M17 и действий в рабочем процессе. Подтверждаемые направления: продуктовые решения, руководство реализацией/приёмкой с помощью Codex, организация deployment/MAX connection, ручные live-проверки. Документы подтверждают результаты проекта; до первого импорта нет индивидуальной commit provenance по файлам.

Для **Урванцева Сергея, Ашихмина Ивана и Афанасенкова Максима**: «Фактический вклад требует подтверждения участником». Это не утверждение об отсутствии вклада. Новые участники учитываются после конкретного результата; дополнительные ФИО не опубликованы. См. [CONTRIBUTIONS.md](CONTRIBUTIONS.md).

## Verification — выполненные команды

Команды backend выполнялись из `backend`, frontend — из `frontend`. Local Python **3.12.0**, Node **24.18.0**, npm **11.16.0**; CI использует Python **3.12.12**. Existing dependencies проверены; fresh dependency install не заявляется.

| Command | Result |
|---|---|
| `.venv/Scripts/python.exe -m pip check` | PASS, exit 0 |
| `.venv/Scripts/python.exe -m pytest -q --ignore=tests/integration` | PASS, 99 tests, 9.27s |
| `.venv/Scripts/python.exe -m ruff check . ../scripts --config pyproject.toml` | PASS, exit 0 |
| `.venv/Scripts/python.exe -m ruff format --check . ../scripts --config pyproject.toml` | PASS, 112 files |
| `npm ls --depth=0` | PASS, exit 0 |
| `npm run lint` | PASS, exit 0 |
| `npm run typecheck` | PASS, exit 0 |
| `npm test` | PASS, 4 files / 23 tests, 24.91s |
| `npm run build` | PASS, Vite 495ms |
| `backend/.venv/Scripts/python.exe scripts/verify_submission.py --strict` из repo root | PASS: 23 operations, 14 checks + 1 cleanup; 12 external-input warnings upstream |

Самый тяжёлый PostgreSQL/concurrency suite повторно не запускался: runtime M14–M16 сохраняется, это явно разрешено scope M17. Полный workflow использует PostgreSQL service, но новый remote CI пока не запускался. Docker daemon локально недоступен; новая Docker build проверка не заявляется.

Приватные audit-команды из task workspace (не из public clone):

```powershell
& work/m17-public/tools/gitleaks-8.30.1/gitleaks.exe dir work/m17-public/owned-source-snapshot --config work/m17-public/audit-gitleaks.toml --redact=100 --ignore-gitleaks-allow --max-archive-depth 3 --no-banner --no-color --report-format json --report-path work/m17-public/gitleaks-owned-redacted.json
& work/m17-public/tools/gitleaks-8.30.1/gitleaks.exe dir outputs/mesto-est/frontend/dist --config work/m17-public/audit-gitleaks.toml --redact=100 --ignore-gitleaks-allow --no-banner --no-color --report-format json --report-path work/m17-public/gitleaks-dist-redacted.json
& outputs/mesto-est/backend/.venv/Scripts/python.exe work/m17-public/github_account.py
```

Их результаты: соответственно exit 1 (7 reviewed SHA256 false positives), exit 0, exit 0 (matching GitHub account, target 404). Токены не печатались.

### Final publication candidate

- `backend/.venv/Scripts/python.exe work/m17-public/verify_public_candidate.py` через task-relative путь `outputs/mesto-est/backend/.venv/Scripts/python.exe` — PASS: Git-visible source, внутренние ссылки, публичный CA и исключения, 87 неизменённых runtime hashes.
- Из `work/m17-public/public-candidate`: `../tools/gitleaks-8.30.1/gitleaks.exe dir . --config .gitleaks.toml --redact=100 --ignore-gitleaks-allow --no-banner --no-color --report-format json --report-path ../gitleaks-public-final.json` — PASS, exit 0, реально просканировано около 2.28 MB. Предварительный запуск с task-root путём `work/...` просканировал 0 bytes из-за scratch exclusion и **не засчитан**.
- `git add --all`, `git add --renormalize .`, `git diff --cached --check` — PASS после устранения trailing whitespace в четырёх исторических verification artifacts. Первоначальный diff check возвращал exit 2; исправлены только presentation whitespace и EOF.
- `git branch -m main`, `git branch --show-current` — PASS; локальная branch `main`.
- `git fsck --full --no-reflogs` — exit 0, unborn/no references на момент проверки; история отсутствует, scan history не заявляется как PASS.

Исправлены 15 старых относительных ссылок внутри архивной архитектуры: они учитывают её расположение в `docs/history/`. `.gitattributes` сохраняет байты проверенного baseline и vendor/CA hashes независимо от Windows `core.autocrlf`; Linux shell entrypoints сохраняют LF. Проверка staged blobs отдельно подтвердила отсутствие изменений всех 87 runtime/config файлов. Production code, locks и migrations не переписывались.

## Remaining actions

1. Создание PUBLIC `chidori31/mesto-est` и push явно разрешены пользователем. Для commit пользователь отдельно выбрал имя `chidori31` / email `kali31ux3@gmail.com`; этот email будет публичным в history. Настройка только local repository.
2. Создать commit и push без force; проверить anonymous public view/contents/CI; настроить main protection; заполнить реальные hash/status.

M17 не закрывает оставшиеся live проверки M16 и не создаёт tag `final`.

## Message for new team members

Готовый нейтральный текст после проверки публикации:

> Привет! Вот публичный репозиторий проекта: https://github.com/chidori31/mesto-est
>
> Текущая версия проекта уже реализована. Если хотите подключиться к работе — можете выбрать задачу или предложить изменение.
>
> Изменения принимаются через Pull Request. Фактический вклад фиксируется через GitHub history и CONTRIBUTIONS.md.

Сообщение подготовлено; участникам автоматически не отправлялось.
