# Public repository scope — M17

Публичная поставка содержит проект команды reset, собственную документацию и безопасные тестовые материалы. Закрытые оригиналы остаются у капитана вне Git. Публикация не меняет production deployment или результаты M14–M16.

## PUBLIC_SAFE

- `backend/`, `frontend/`: source, migrations, тесты с synthetic fixtures, dependency manifests/locks; установленные зависимости и build outputs исключены.
- `Dockerfile`, Compose, безопасные deployment templates и `.env.example` без рабочих значений.
- `deploy/certs/max-russian-trusted-ca.pem`: **публичный CA trust anchor**, используемый MAX transport; это не private TLS key. Он намеренно разрешён в `.gitignore`.
- README, architecture/product/domain/schema/demo docs, OpenAPI и DATA-API с переменными вместо auth credentials.
- CONTRIBUTING, CONTRIBUTIONS, SECURITY, CODEOWNERS, PR template и CI workflow.
- Собственный `docs/submission/PITCH.pdf`: историческая редакция M15, 11 страниц; актуальные статус и атрибуция находятся в README/CONTRIBUTIONS. Это не официальный PDF задания.
- Organizer-reference DATA-API schema/validator с provenance и исходным отдельным `licence.md`.
- Отчёты проверок и безопасные evidence: без auth, pass credentials, личных контактов и raw MAX updates. Публикуемые screenshots созданы на локальных synthetic fixtures.
- Публичные URL бота и HTTPS приложения, необходимые для проверки; они не предоставляют права доступа к данным.

## EXCLUDE_FROM_PUBLIC_REPO

- Официальный PDF задания и закрытые материалы организаторов: отсутствуют в source tree и не копируются из приложений/Downloads.
- Заполненные handoff-файлы, переписка поддержки, закрытые dashboards/скриншоты участников, личные emails/телефоны.
- `.env`, `.env.*` кроме `.env.example`, private/secrets/credentials directories, GitHub/MAX/API tokens, webhook secret, DB/SSH passwords, raw initData, cookies/sessions.
- Private TLS/SSH keys, certificate credentials, DB dumps/backups, операторские конфигурации вне source tree.
- `deploy/vps/XRAY_ROLLBACK.md`: приватная инструкция владельца существовавшего на VPS сервиса; не требуется для запуска проекта.
- `docs/superpowers/`: временные планы выполнения агентом; технические решения и CI runbook остаются в обычной документации.
- Логи, reports, test-results, coverage, venv/node_modules, compiled bundles/caches, IDE/system files, локальные work/attachments и agent scratch.
- Приватные pre-publication audit logs, исходники документов до обезличивания и mapping идентификаторов: хранятся вне repository.

## Public edition of historical evidence

В M17 часть собственных исторических отчётов обезличена: пути домашнего каталога заменены на `<USER_HOME>`, идентификаторы объектов/запросов live demo — на `PRIVATE-LIVE-REF-*`. Deep links на конкретные live-записи заменены ссылкой на бот. Это метки публикации, их нельзя использовать как API inputs. Результаты и timestamps проверок сохранены; приватные оригиналы доступны капитану для проверки.

M14 `SOURCE_MANIFEST.json` и упоминания прежних архивов относятся к историческому snapshot. Они не являются checksum нового публичного дерева M17. Авторство первого импортирующего commit также не заменяет подтверждения прежнего индивидуального вклада.

## Scanner interpretation

Gitleaks запускается с redaction. Проверенные ложные срабатывания на SHA256 DATA-API ограничены точными путями, именами JSON properties и форматом 64 hex characters в `.gitleaks.toml`. Source/tests не исключаются целиком. Production frontend bundle проверяется отдельно, поскольку `dist/` не входит в Git.

Даже успешный scan не является гарантией отсутствия неизвестных секретов. Перед дальнейшими PR проверяйте также новые изображения, PDF и generated files. Правила безопасного сообщения о проблемах — [SECURITY.md](../SECURITY.md).
