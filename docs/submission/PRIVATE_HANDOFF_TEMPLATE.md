# Шаблон закрытой технической передачи

ПУБЛИЧНЫЙ ПУСТОЙ ШАБЛОН. Не вписывать реальные значения в repository или PDF public copy.
Заполненную копию создать вне Git и передать отдельно согласованным закрытым каналом уполномоченному проверяющему. Не отправлять автоматически.

| Field | Value to supply privately |
|---|---|
| Team / responsible contact | NOT PROVIDED |
| MAX bot link / mini-app launch | NOT PROVIDED |
| HTTPS API base URL / verification availability window | NOT PROVIDED |
| Frozen source commit OR archive filename + SHA256 | NOT PROVIDED |
| A / B / Coordinator accounts and role scope | NOT PROVIDED |
| Organization / venue / sessions / booking / offer fixture IDs | NOT PROVIDED |
| Fresh initData per role and secure refresh procedure | NOT PROVIDED |
| Credentials expiry / revocation contact | NOT PROVIDED |
| Operator-only MAX_BOT_TOKEN / MAX_WEBHOOK_SECRET / DATABASE_URL | Provide only if expressly needed by authorized technical operator; not general tester |
| Official DATA-API schema/version/validator | 1.0; organizer reference commit `8504a6d9b39e6f652bce689d96e88538d7541c6b`; [verification report](DATA_API_VERIFICATION.md): upstream PASS, exit 0, 12 external-input warnings; strict PASS, 23 operations, 14 checks + 1 cleanup; 7 local PostgreSQL 17.11 tests PASS. LIVE DATA-API NOT VERIFIED |
| DATA-API dedicated test session and cleanup authorization | NOT PROVIDED; separate from the current live booking B |
| DATA-API external inputs | `session_id`, `auth_a`, `auth_b`, `auth_coordinator`, `join_key`, `cancel_key`, `accept_key`, `cleanup_key`; values only in the private copy |
| B offer callback capture | `offer_b_id` from the offer button payload without clicking; authorized private read-only operator inspection, no public offers-list endpoint |

В API нет login/password endpoint. Не придумывать логины или постоянный bearer token: действующий signed initData выдаёт MAX, срок проверки backend1час. Предпочтительно tester открывает mini-app своим разрешённым MAX account; для автоматического evaluator согласовать безопасный краткоживущий доступ и обновление. Не отключать подпись/freshness ради проверки.

Дополнение 19.09.2026: версия DATA-API подтверждена организаторами; прежний запрос схемы закрыт. Роли сценария — `public`, `user_a`, `user_b`, `coordinator`. Для live используются существующие реальные MAX identities и отдельная будущая тестовая session: A CONFIRMED, B WAITING. Текущую live booking B не сбрасывать. Cleanup отменяет только согласованную тестовую session через `POST /api/admin/sessions/{session_id}/cancel`, сохраняет audit/history и может отправить уведомления участникам. Полный порядок и ограничения captures — в runbook.

Для технического слайда PDF стр.10 указать защищённое местонахождение заполненного пакета и контакт, без вывода secrets на публичный экран. Pass QR/short code и initData также не публиковать в issue/logs/screenshots. После проверки отозвать временные доступы и ротировать выданные secrets при необходимости.
