# GitHub governance

Основной владелец/reviewer: **@chidori31**. Все файлы покрыты [.github/CODEOWNERS](../.github/CODEOWNERS). Фактическая настройка защиты и CI фиксируется в [M17 report](../M17_GITHUB_RELEASE_REPORT.md); наличие policy-файла не означает, что защита уже включена на сервере.

## Работа участников

Новые участники начинают с fork/PR по [CONTRIBUTING.md](../CONTRIBUTING.md). Приглашения и Write/Maintain/Admin access автоматически не выдаются. Авторство ведётся по [CONTRIBUTIONS.md](../CONTRIBUTIONS.md).

## Main protection

После создания repository и первого безопасного push владелец настраивает защиту default branch. Предпочтительная конфигурация:

- Require a pull request before merging.
- Require review from Code Owners для изменений других участников.
- Dismiss stale approvals после новых commits.
- Не разрешать force pushes и deletion.
- Сохранить возможность владельца/admin обходить review для собственной работы: не включать запрет bypass для administrators. Это позволяет капитану работать одному; обычным contributors прямой push закрыт.

Если API не позволяет применить настройку: **Settings → Branches → Add branch protection rule → Branch name pattern: `main`** (или фактическая default branch). Включить перечисленные требования PR/review; оставить Allow force pushes и Allow deletions выключенными. Проверить результат с фактическими permissions repository. Обязательные status checks имеет смысл выбирать после первого успешного запуска CI, по реальным именам jobs.

[GitHub: CODEOWNERS](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners) и [branch protection API](https://docs.github.com/en/rest/branches/branch-protection?apiVersion=2022-11-28). CODEOWNERS требует подходящих прав владельца в repository.

## Security reporting

Владелец включает private vulnerability reporting, если функция доступна: **Settings → Security → Advanced Security → Private vulnerability reporting → Enable**. Публичные Issues с credentials/персональными данными запрещены по [SECURITY.md](../SECURITY.md). [Официальная инструкция GitHub](https://docs.github.com/en/code-security/how-tos/report-and-fix-vulnerabilities/configure-vulnerability-reporting/configure-for-a-repository).

## Release naming

До завершения M16 live acceptance/final submission freeze не использовать tag `final`. Первый импорт текущего состояния и последующие изменения сохраняются отдельными commits; существующую meaningful history не переписывать.
