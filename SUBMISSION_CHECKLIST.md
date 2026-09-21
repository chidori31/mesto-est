# Submission checklist — M15 editorial update / M14 technical evidence

**20.09.2026 — mini-app подключили:** пользователь подтвердил подключение организаторами. Ожидание привязки снято; дальнейшая реальная проверка запуска B, signed initData/Bridge, pass/check-in и mobile/web — [текущий live report](M16_MAX_E2E_REPORT.md). Указания ниже об ожидании подключения отражают прежний этап; M16 целиком ещё не завершён.

**Новый официальный порядок M16 (19.09.2026):** участник размещает mini-app самостоятельно; hosting и отдельный hackathon API организаторы не предоставляют. Собственный VPS готов. **MINI_APP_SUBMISSION_URL: https://147.45.216.95/miniapp/** — внешняя проверка trusted HTTPS/production bundle PASS. Пользователь передаёт URL через официальную форму → организаторы подключают его к боту → реальные аккаунты проходят mobile/web E2E. Railway/organizer VPS/separate API не являются blockers. **DATA-API SCHEMA STATUS: CONFIRMED FROM ORGANIZER REFERENCE**, [source](https://gitverse.ru/stasnorman/example-data-api). [Точный BEFORE/AFTER report](M16_ORGANIZER_UPDATE.md).

**M16 update, 19.09.2026 МСК:** own VPS, trusted HTTPS/IP certificate, webhook and real bot A→B redistribution verified, including final DB state and B status screenshots. Real startapp returned «Нет мини-приложения для запуска»: [bot owner action required](docs/MAX_BOT_OWNER_ACTION.md). Mini-app attachment, real initData/pass UI/check-in/mobile/web/rehearsal and new final archive remain pending. Current results: [VPS_LIVE_DEPLOYMENT_REPORT.md](VPS_LIVE_DEPLOYMENT_REPORT.md). M15 positioning is preserved; earlier live-environment gaps below are historical.

**DATA-API update, 19.09.2026:** организаторы предоставили [example-data-api](https://gitverse.ru/stasnorman/example-data-api), commit `8504a6d9b39e6f652bce689d96e88538d7541c6b`. Версия `schemaVersion: "1.0"`, JSON Schema и эталонный validator известны; запрос схемы закрыт. [Свежая проверка](docs/submission/DATA_API_VERIFICATION.md): upstream validator **PASS**, exit 0, 12 предупреждений о внешних inputs; `--strict` **PASS** — 23 operations, 14 checks + 1 cleanup; **7 targeted tests PASS** на отдельной локальной PostgreSQL 17.11. [Runbook](docs/submission/DATA_API_RUNBOOK.md) разделяет эти результаты и live acceptance: **LIVE DATA-API NOT VERIFIED**. Историческое M14 evidence сохранено.

Источник: официальный «Досуг и развлечения.pdf», 22 страницы, повторно прочитан 2026-09-16. SHA256: 638e5de074ea38645f367d2c9d00385064a6db4c8e29036d1efc450a04c0914a. Требования PDF не разрешают публиковать secrets или создавать deployment.

Полная актуальная матрица: [FINAL_REQUIREMENTS_MATRIX.md](FINAL_REQUIREMENTS_MATRIX.md). Фактические команды и результаты: [FINAL_TECHNICAL_REPORT.md](FINAL_TECHNICAL_REPORT.md). Старые reports являются историческими.

M15 уточняет сегмент, пилот и историю масштабирования, без новой технической проверки продукта. Целевой сегмент — молодые жители российских городов 18–30 лет; priority user уже выбрал активность, но запись заполнена; первый планируемый пилот — Казань / Татарстан. Подробности и границы claims: [M15_POSITIONING_REPORT.md](M15_POSITIONING_REPORT.md).

| Requirement | Current disposition |
|---|---|
| Конкретный пользователь/проблема досуга | PRODUCT/DEMO/PITCH: гипотезы отдельно от фактов |
| Работающий MAX и mobile/web, PDF7/9/11 | VPS/HTTPS и реальный bot A cancel → B offer/accept PASS; полный platform E2E/mobile/web NOT VERIFIED, mini-app/initData/pass UI/check-in ещё не проверены |
| Mini-app привязана к боту, PDF7/15 | BLOCKED — BOT OWNER ACTION REQUIRED; реальный startapp сообщил «Нет мини-приложения для запуска» |
| Commit либо archive+checksum, PDF9 | Git unborn/no remote; M14 snapshot/manifest + SHA256 сохранены исторически. Тексты/PDF M15 появились после snapshot; перед подачей нужен новый freeze |
| README, одна команда Docker, PDF9 | docker compose up --build; fresh migrations/seed/reset/health/restart/persistence |
| Locks/Dockerfiles/env examples, build≤300s | Пинованные dependencies/images; clean47.45s, cached4.72s, base pull отдельно |
| HTTPS API/test roles, PDF10 | Действующий HTTPS URL и реальные bot identities A/B/coordinator есть; fresh mini-app initData и роль-зависимый live HTTP-сценарий NOT VERIFIED. Локальная fixture использует synthetic auth |
| OpenAPI3.0/3.1, PDF10 | OpenAPI3.1,23operations; runtime/export/routes parity; фактические HTTP проверки |
| DATA-API9элементов, PDF10 | Формат 1.0, upstream validator и strict verifier PASS; 14 HTTP checks + 1 cleanup выполнены локально, 7 targeted tests PASS. Live authenticated scenario NOT VERIFIED; cleanup — только отдельная тестовая session |
| PDF и первый технический слайд, PDF10–11 | 11 слайдов исходника; M15 позиционирование сохранено, технический текст обновлён по M16. PDF M15 исторический: перед подачей обновить рабочие адреса/evidence и реальные сведения о команде |
| Secrets и зависимости, PDF7/13 | Gitleaks current source/final artifact, auth/log canary tests, license inventory; не юридическая сертификация |
| Synthetic/limitations/pilot/scaling | Own quota; synthetic demo; неподтверждённый пилот. Один оператор Казани → город → Татарстан → другие регионы; core/variable part разделены, эффект и переносимость пока гипотезы |
| Актуальная MAX documentation, PDF15 | docs/M14_MAX_SECURITY_REVIEW.md, официальные URL и фактические ограничения |

## DATA-API: точные смысловые требования страницы 10

1. Версия конфигурационной схемы проверяющей системы.
2. Название решения / команды.
3. Единый HTTPS base URL.
4. Обязательные проверки ключевой функциональности.
5. Метод HTTP и относительный путь.
6. Query/path/header/body параметры.
7. Роль пользователя.
8. Ожидаемые HTTP-коды.
9. Content-Type, JSON structure и обязательные поля.

Историческое состояние M13/M14: в предоставленном PDF не было machine-readable схемы, номера версии, примера YAML или адреса validator. Пользователь разрешил завершить M13 с `schema_version: UNCONFIRMED`; `base_url: null` ожидал отдельно разрешённый HTTPS-контур. Эти маркеры описывали состояние того snapshot. Дополнение 19.09.2026 выше заменяет текущий статус: схема 1.0 получена, HTTPS URL существует; новая редакция прошла structural validation и локальный HTTP contract test, результаты — в [отчёте](docs/submission/DATA_API_VERIFICATION.md).


## M14 clarification — historical snapshot

At M14: DATA-API SCHEMA STATUS was **UNCONFIRMED — WAITING FOR ORGANIZER**. Unknown official version alone was not an automatic NOT READY. The solution name satisfies PDF10 item2: a separate team identifier is optional there; the verifier was corrected after a failing regression. Team names/contact still need real input for presentation and handoff. The schema status was superseded by the dated M16 update above.

Actual live MAX main flow is a separate external admission blocker. Docker and mocked browser/API transport cannot substitute for it. User explicitly asked to finish all local checks and not create arbitrary deployment.

## Before actual submission

- Follow [LIVE_MAX_VERIFICATION.md](docs/LIVE_MAX_VERIFICATION.md): HTTPS URL, env/secret names, webhook, bot attachment, initial live organization/venue provisioning, real roles and mobile/web repetitions.
- Complete private role access and real team/contact without public secrets.
- DATA-API 1.0 structural validation and local HTTP contract checks are recorded in [the verification report](docs/submission/DATA_API_VERIFICATION.md); complete live role-dependent acceptance separately. Update URLs/PDF, then create a new final archive+checksum. Preserve historical M14 artifacts and the current live booking B; do not reset it for the evaluator scenario. Do not modify the version after deadline outside an authorized window.
- Remote CI is NOT RUN: no Git HEAD/remote. Local verification is separate evidence. The DATA-API update performed no new deployment, live business mutation, commit/push, external message or secret rotation.
