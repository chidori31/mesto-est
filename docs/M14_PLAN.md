# M14 — final verification plan

Scope: existing MVP only. No new product features, redesign, deployment platform, commit or push.

1. Re-read project contract, official 22-page PDF, current MAX documentation and actual source.
2. Independently review domain/transactions/worker, MAX/auth/security, frontend/docs; reproduce any concrete bug before fixing it.
3. Verify clean Docker build/start, migrations, readiness, offline domain scenario, restart/persistence and protected reset on a dedicated project volume.
4. Run fresh complete backend/PostgreSQL/concurrency and frontend/browser quality gates after all fixes. Validate actual OpenAPI/routes/DATA-API and secret/dependency evidence.
5. Repeat the complete demo domain scenario at least three times after reset. Keep real MAX/mobile/web rehearsal separate from local HTTP/transport fixtures.
6. Produce FINAL_REQUIREMENTS_MATRIX.md, adversarial findings/claim audit and FINAL_TECHNICAL_REPORT.md with exact commands and factual results.
7. Freeze a checksum archive without Git commit/push. Stop after the final verdict.

External state at start (2026-09-16): Docker Engine available; no configured MAX token/HTTPS endpoint, no Git remote/HEAD. Requested live environment location from user while continuing local verification. Official DATA-API schema/version/validator remains UNCONFIRMED by explicit user instruction. This item alone does not block readiness; a missing live MAX main flow does.

Evidence rules: old reports are navigation only; all PASS claims require fresh output. Use isolated `_test` PostgreSQL for tests (fixtures truncate all tables), separate disposable Compose project for demo; no user volume deletion. Real tokens never enter reports or source.
