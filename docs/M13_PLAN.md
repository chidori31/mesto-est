# M13 — план и границы

Дата сверки: 2026-09-16. Разрешены документация, контракт существующего API и пакет проверки. Новые product endpoints, deployment и M14 не входят.

1. Повторно прочитать все 22 страницы официального PDF; выписать условия подачи с номерами страниц.
2. Сверить handlers, settings, модели, транзакции, worker, frontend и Compose с документацией.
3. Исправить только OpenAPI metadata: реальные ответы, custom errors, auth, HTTP statuses. Сначала воспроизвести пробелы тестами.
4. Экспортировать OpenAPI, описать проверки DATA-API и synthetic dataset. Не выдавать собственную структуру YAML за неизвестную схему организаторов.
5. Обновить README / ARCHITECTURE / PRODUCT / DEMO / PITCH, создать публичный PDF и безопасный шаблон закрытой передачи доступа.
6. Проверить Docker walkthrough, контракт, relevant tests, secret scan, PDF; сохранить команды и результаты в M13_REPORT.

Внешние незакрытые условия: официальная DATA-API schema/version/validator; действующие MAX/HTTPS адреса и реальные тестовые роли; live mobile/web smoke; финальная фиксация версии. Их нельзя заменить локальными PASS.
