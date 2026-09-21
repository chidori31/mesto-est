# FINAL TECHNICAL REPORT — M14

> Public edition M17: machine home paths and live object/request IDs were redacted where present; original verification outcomes and timestamps are preserved. `PRIVATE-LIVE-REF-*` values are publication labels, not API inputs.

## M16 DATA-API addendum — 2026-09-19

Полученный от организаторов source подтверждает **DATA-API 1.0**. Новая редакция прошла эталонный validator и локальные HTTP contract tests: 14 checks + cleanup, 7 tests PASS, PostgreSQL 17.11. [Отдельный отчёт и команды](docs/submission/DATA_API_VERIFICATION.md). Runtime source/migrations/frontend/OpenAPI не менялись; submission tooling/tests/docs адаптированы. Исторические UNCONFIRMED/validator NOT RUN ниже относятся к M14. Live authenticated DATA-API и final freeze остаются отдельными незавершёнными проверками.

## M16 live addendum — 2026-09-18 UTC / 19 МСК

Own VPS `147.45.216.95` is deployed. Trusted Let's Encrypt IP HTTPS, health/readiness, PostgreSQL/migrations, full worker, mini-app HTTP/static assets and real MAX webhook are verified. Production certificate renewal dry-run and nginx reload hook pass. **Real bot A booking → B waitlist → A cancel → B offer/accept PASS**: one CONFIRMED B booking/pass, A CANCELLED/pass revoked, offer ACCEPTED, waitlist FULFILLED, notifications SENT; B /status/detail screenshots agree with DB. **M16 BLOCKED — BOT OWNER ACTION REQUIRED:** actual startapp attempt returned «Нет мини-приложения для запуска». Real initData, pass UI/check-in, platform-specific runs and final freeze remain pending; this is not evidence of IP URL rejection. See [VPS_LIVE_DEPLOYMENT_REPORT.md](VPS_LIVE_DEPLOYMENT_REPORT.md). The M14 text below records the historical local audit, not the current absence of deployment; application/domain code remains unchanged.

Date: 2026-09-16. **VERDICT: NOT READY for actual submission. LOCAL TECHNICAL AUDIT: PASS.**

**M14 BLOCKED — NOT READY:** EXTERNAL DEPLOYMENT / LIVE MAX VERIFICATION REQUIRED. User confirmed that no live MAX/HTTPS environment exists and instructed not to create one without a separate command. This is an external admission/verification gap, not a discovered code defect. Actual MAX smoke/E2E/mobile/web: **NOT VERIFIED — LIVE ENVIRONMENT REQUIRED**. Unknown DATA-API schema alone is not the reason for this verdict.

## 1. EXECUTIVE TECHNICAL SUMMARY

Fresh official PDF reread (22 pages, SHA256 638e5de074ea38645f367d2c9d00385064a6db4c8e29036d1efc450a04c0914a), PROJECT CONTRACT and current code/docs reviewed. No AGENTS.md found in repository/ancestor chain. Three independent focused reviews covered domain/PG/worker, current MAX/auth/security and frontend/docs. Historical milestone PASS claims were not reused as final evidence.

Final Linux backend: **366 tests PASS**, 0 failed / 0 error / 0 skipped, 136.75 s. Includes 48 tests in the dedicated concurrency directory and additional queue/deadlock/restart races elsewhere. Frontend: 23 component tests + 7 Chromium browser fixtures PASS. Ruff: 111 files; ESLint, TypeScript, production build, hash dependency installation and pip check PASS. Docker clean 47.45 s / cached 4.72 s; migrations/start/readiness/worker/frontend/persistence/reset PASS.

Fixed existing-scope issues only:

- Added deterministic concurrent two-row outbox claims and actual inbox lease-replacement rollback proofs.
- Corrected observability: safe internal UUID/action/outcome fields, request/inbox/audit/outbox correlation, recipient distinct from actor, expiration correlation, no false HTTP 200 delivery success.
- Corrected verifier's extra team-ID requirement: official PDF p. 10 accepts solution name OR team identifier. Added red→green regression.
- Corrected demo pre-timer session/deeplink preparation; synchronized architecture/status/submission docs and public 11-page PDF.

No new product features, migrations, domain transitions, rate-limit policies or deployment platform added. No commit/push, external message, production deployment or secret rotation performed.

Evidence: [backend XML](docs/submission/evidence/m14-backend.xml), [backend log](docs/submission/evidence/m14-backend.txt), [frontend evidence](docs/submission/evidence/m14-frontend.txt), [Docker log](docs/submission/evidence/m14-compose.txt), [repeated DB runs](docs/submission/evidence/m14-repeat-demo.json), [judge attack](docs/M14_JUDGE_ATTACK.md).

## 2. MAIN E2E RESULT

**PASS locally**, two complementary boundaries:

1. Actual FastAPI/auth/real PostgreSQL/inbox/domain/outbox/pass/coordinator HTTP chain; only outbound MAX socket mocked. `test_full_http_bot_waitlist_pass_checkin_with_max_failure` runs four variants (timeout/503/429/400), validates backend final state and safe visible messages. Replayed webhooks/callbacks/accept/check-in are included.
2. Actual containerized domain services from protected demo reset, repeated 3 times. SQL independently confirms names: «Парки Казани — DEMO», «Творческий павильон — DEMO», «Гончарный мастер-класс», capacity 1. Initial A CONFIRMED / B WAITING; each final state A CANCELLED / B CONFIRMED, Offer ACCEPTED, Waitlist FULFILLED, one CheckIn. One offer_created outbox row exists and SENT=0 is correct for the expiration-only offline worker.

| Step | Actual assertion / scope |
|---|---|
| B sees FULL / no place | HTTP/bot E2E asserts «Мест нет» and join button; capacity 1 occupied by A |
| B joins / already waiting | E2E duplicate callback retains one active entry; «Это пока НЕ запись» |
| A cancels | HTTP repeated cancellation returns CANCELLED; SQL cancelled 1 |
| Free seat becomes B reservation | Session-serialized allocation; one ACTIVE offer and required outbox, FIFO |
| Offer delivered | Real MaxBotClient JSON/auth serialization through MockTransport; recorded correct text/actions. Actual MAX NOT VERIFIED |
| Accept guards | Owner, ACTIVE, DB-clock deadline, session admissibility, capacity covered by positive and negative tests |
| Result | Exactly one confirmed B; ACCEPTED/FULFILLED; repeated accept returns same booking |
| Pass | Owner-only opaque token/short code; initial A pass revoked |
| Check-in/repeat | Coordinator manual code succeeds; token replay returns ALREADY_CHECKED_IN with identical ID/time |
| Final DB | confirmed 1, active_offers 0, waitlisted 0, checked_in 1; invariant helper and independent SQL |

No manual row deletion/update repaired the three happy-path demo runs. Separate fault-injection tests intentionally manipulate test deadlines; these are not presentation steps.

## 3. CONCURRENCY RESULT — CONCURRENCY PROOFS

**PASS on PostgreSQL 17.9.** No SQLite. Domain harness obtains a real leader session lock, starts a separate PG backend and observes `pg_blocking_pids` before releasing. Tests inspect committed rows, not just HTTP codes. Tests using only gather are identified as weaker smoke evidence in [domain review](docs/M14_DOMAIN_REVIEW.md).

All names below are under backend/tests/integration. Actual result for every row: **PASS in final 366-test run**.

| Race / initial state | Concurrent operations | Expected final result | Actual test name(s) |
|---|---|---|---|
| One ACTIVE reservation, K1 | Two accept requests, same/different command IDs | One booking, one terminal transition | concurrency/test_serialized_races.py::test_simultaneous_same_offer_accept_creates_one_booking |
| K1, unreserved seat | Two users book | C1; loser no extra booking | ::test_two_users_compete_for_one_unreserved_place |
| Accept already committed | Lost-response retry/repeated accept | Existing current booking; no second effect | test_transaction_retry.py::test_network_loss_after_accept_commit_replays_current_booking; test_idempotency.py::test_accepted_replay_returns_cancelled_booking |
| Booking + valid reservation in same session | Cancel vs accept, both lock orders | C+A≤K; valid related states | concurrency/test_serialized_races.py::test_cancel_booking_vs_accept_offer |
| Offer before/at deadline | Expiration vs accept; also lock wait crosses deadline | One outcome; no expired acceptance | ::test_expiration_vs_accept; ::test_accept_uses_database_clock_after_waiting_for_session_lock; test_outbox_worker.py::test_worker_expiration_races_accept_on_real_session_lock |
| One booking or two separate bookings | Simultaneous cancellations | Release/allocate once per place | concurrency/test_serialized_races.py::test_two_cancellations_of_same_booking_allocate_once; ::test_two_distinct_booking_cancellations_fill_two_places |
| K1 + waiting people | Two allocators; concurrent joins; ties | One reservation, stable FIFO, no duplicate active entry | ::test_concurrent_offer_creation_allocates_single_reservation; ::test_concurrent_duplicate_join_has_one_active_entry; ::test_fifo_tie_breaker_survives_concurrent_allocators |
| Valid pass | Token/code simultaneous admission | One CheckIn, same repeated state | concurrency/test_checkin_races.py::test_two_checkins_token_and_code_one_physical_admission |
| Two due outbox rows | Leader claim flushed/uncommitted; follower with other PID claims | Distinct IDs/tokens, attempt 1 each; first not yet visible as claimed | test_outbox_worker.py::test_two_uncommitted_claims_skip_locked_and_claim_distinct_rows |
| Old inbox processor flushed domain writes | Another backend expires/reclaims lease before old final fence | Old effects rollback; fresh claimant commits once | test_inbox_worker.py::test_reclaimed_inbox_fences_old_uncommitted_domain_transaction |
| Duplicate/invalid direct DB writes | Bypass service in isolated test | Unique/FK/check rejection | test_constraints.py; actual PostgreSQL constraints/indexes and named failures |
| Two deliberately reversed lock sequences | Actual PostgreSQL deadlock | Known aborted transaction fully retried, one effect each | test_transaction_retry.py::test_real_postgres_deadlock_retries_whole_transaction |

No claim of an exhaustive proof against arbitrary privileged SQL or all future writers. Existing supported mutations use common ordering.

## 4. TRANSACTION / IDEMPOTENCY RESULT

K>0; C=count(CONFIRMED); A=count(**all ACTIVE offers**, including overdue until committed expiration); F=K−C−A; **C+A≤K**. Availability, allocation, accept, expiry, cancellation and OPEN/FULL projection all use this interpretation.

READ COMMITTED. Resolve immutable session → EventSession FOR UPDATE → membership FOR SHARE where required → receipt/domain/audit/outbox. Queue claim commits before domain/network. No HTTP inside domain transaction. Timeout bounds and whole-TX retries apply only to known aborts 40P01/40001/receipt conflict, not unknown commit.

Join/leave/cancel/accept/decline use actor-scoped command receipts plus resource uniqueness; same key / different request: 409; replay returns current persisted state. Session cancellation atomically closes offers/queue/bookings and revokes passes. Webhook digest, stable callback command, queue fencing and unique admission protect replays. No new capacity or state policy introduced in M14.

## 5. OUTBOX / WORKER RESULT

**PASS locally:** mutation + outbox rollback/commit together; success, timeout, connection failure, 5xx, 429, arbitrary 4xx, max attempts, restart after actual process kill, multiple claimers, expiry and next FIFO offer tested. Retry-After is not used: no confirmed MAX-specific policy claimed. Backoff and lease/fence protect recovery; terminal failures persist for diagnosis. Sent/failed messages do not undo confirmed business state.

External delivery is at-least-once: crash after MAX accepts send but before SENT may repeat a message. Stable commands prevent duplicate booking. Old rendered buttons may become stale during external I/O; later clicks recheck current backend. Expiration-only Compose actually starts worker; full worker logic is exercised against real PostgreSQL with fake external transport.

Observability now links server request UUID → audit, webhook request → inbox UUID → audit/outbox → worker result. Only typed internal IDs and controlled outcomes are logged. MAX 200 without valid success body is not SUCCESS. Recipient is distinct from actor. No tokens/passcode/body/SQL/raw exception text.

## 6. MAX BOT RESULT

**Official documentation/code/protocol review PASS; actual MAX NOT VERIFIED — LIVE ENVIRONMENT REQUIRED.** Fresh public sources for current api2 host/TLS, Authorization, subscriptions, updates, messages, answers, buttons, start, rates and current limitations are mapped in [M14_MAX_SECURITY_REVIEW.md](docs/M14_MAX_SECURITY_REVIEW.md). Unsupported/private APIs were not added.

Mocks validate actual client serialization/parsing and worker behavior, but cannot prove platform registration, real webhook payload variants, delivery timing, certificate trust from deployment or callback lifetime. No real bot token was supplied or live message sent.

## 7. MINI-APP / AUTH RESULT

**Local PASS:** signed X-Max-Init-Data validated server-side with official WebAppData HMAC/canonicalization, duplicate/tampered data rejected, 1 h freshness and 30 s future-skew policy. initDataUnsafe/platform/client user_id never grant identity or role. DEV mode guarded against production/proxy/non-loopback/unsafe DB configuration.

Actual MAX launch/mobile/web/Bridge embedding **NOT VERIFIED — LIVE ENVIRONMENT REQUIRED**. Frontend: 23 unit + 7 browser fixtures at 360/1280 px cover critical loading/empty/error/cancelled/used/expired and manual fallback states. Browser fixtures use Vite and mocked Bridge/API; production build is a separate successful check. No bot token in browser config.

## 8. PASS / CHECK-IN RESULT

**PASS locally:** 128-bit cryptographically random opaque token, 50-bit readable code, unique collision retry; QR contains no PII. Pass issued atomically with confirmed booking; cancelled booking/session revokes; server verifies organization, session, booking status, pass status, end time. Duplicate/concurrent admission gives one persisted CheckIn with existing state. Manual fallback works without camera; `openCodeReader(false)` is documented and capability-checked but real camera unverified. Single API check-in attempt limiter: 30/min/actor; no scale-out global limit claim.

## 9. SECURITY RESULT

Negative auth/role/owner/organization tests PASS; safe error/log canaries PASS. Current-source, production frontend bundle and verification-log scans found no working secrets in scanned paths. Final archive/source scan disposition and tool versions: [m14-security.txt](docs/submission/evidence/m14-security.txt). Synthetic local DB/test credentials are intentional and not external working keys. No real .env found; only examples; no Git history exists to scan.

Dependency versions/hashes installed; runtime and build images digest-pinned. Inventory: 52 Python distributions, 248 npm lock entries; every npm entry has a version. Third-party license metadata is present (project package itself lacks a chosen distribution license). No obvious proprietary dependency/private API identified. Inventory is not a comprehensive legal or vulnerability certification; no mass upgrades were performed.

## 10. DOCKER RESULT

**PASS:** Engine 29.2.1 / Compose 5.1.0, Linux containers; config; pre-pull pinned bases; genuinely fresh project volume; migration → seed barrier; healthy API; /health, /ready, /miniapp: 200; worker running without restart loop; migrations head 0003_worker. Independent PostgreSQL catalog inspection found 16 tables including Alembic, 43 indexes and 73 constraints; statuses use named CHECK constraints. Full rows for booking/pass/checkin/outbox compared by digest across restart and down/up without deleting volume. Safe reset succeeds; history/non-demo protection covered in real PG tests. Services stopped cleanly; volumes retained.

Fresh final measurements from scripts/verify_compose.ps1:

- Clean no-cache build **47.45 s** (<300 s requirement).
- Cached build **4.72 s**.
- Base pull/registry recheck **9.44 s**, excluded. Layers already present; this is **not** a measurement of first-ever download.

No system Docker files or user volumes deleted. Historical image tag: m11 and verification-script prefix: m11 identify existing tooling, not an old source revision; current Docker context was built.

## 11. CI RESULT

**LOCAL CI EQUIVALENT: PASS. REMOTE CI: NOT RUN.** Clean dependency installs, Ruff, full pytest with PG, all frontend checks, production build, Chromium fixtures, actionlint, Gitleaks and Docker equivalent executed. No remote/HEAD, so no GitHub Actions URL or green remote claim. Workflow uses a real PG service, read-only permissions, pinned actions/caches and requires all jobs. No secrets added to workflow.

## 12. API / OPENAPI RESULT

**PASS:** actual 23 operations = runtime-generated OpenAPI = exported openapi.json; OpenAPI 3.1 validator passes. Real error/success status/body/auth schemas checked. 14 stateful DATA-API checks execute against actual HTTP + PG, including owner pass/coordinator check-in/replay. No phantom endpoint or fabricated login/offer-list endpoint. /ready separately checks DB and migration head. Final doc verifier failure modes remain explicit.

## 13. DATA-API RESULT

**Local YAML/content/endpoint checks: PASS. DATA-API SCHEMA STATUS: UNCONFIRMED — WAITING FOR ORGANIZER. ORGANIZER INPUT REQUIRED.**

All 9 semantic fields required by PDF p. 10 are present. Official version/template/validator was not provided and was not invented. Base URL null waits for live HTTPS. Solution name satisfies name OR team ID; separate presenter team/contact still needs input. Official evaluator validation NOT RUN. Schema uncertainty alone does not cause this verdict; missing live MAX main flow does.

## 14. DEMO REHEARSAL

Actual offline command times after 3 safe resets: **2.127 s, 2.184 s, 1.991 s**. Reset: **2.095 s, 2.322 s, 2.078 s**. Each distinct run/session passed independent SQL final-state checks. Final reset restored A confirmed / B waiting before stop.

**Actual active 60–90 s MAX presentation: NOT VERIFIED — LIVE ENVIRONMENT REQUIRED.** DEMO.md: 85 s is a planned script, not a measured human run. No timer padding/fake delivery. Docs now require session UUID/deeplink prepared before timer, so terminal ID discovery is not a hidden middle step. Manual code fallback is included. Disaster recovery offline command:

```sh
docker compose exec -T backend python -m mesto_est.demo reset --organization 3f3f7aea-e160-576a-9a7c-8b2bcd59ba9b
```

Live reset differs: offline DEMO_MODE forbids MAX credentials. Separate authorized deployment must provision real test org/venue/roles and pre-stage a fresh session through the existing UI; do not bypass the safety guard.

## 15. JUDGE ATTACK

[27 claims with criterion/severity/evidence/real-or-hypothetical/fix/final status](docs/M14_JUDGE_ATTACK.md). All potential High/Critical code attacks listed there are rejected by current source/fresh tests; no unresolved confirmed High/Critical code issue found. **J01 CRITICAL submission gap remains external:** live MAX unavailable. Medium findings J11–J14 and J21 fixed; low verifier bug J23 fixed. At-least-once delivery, bearer replay window, process-local limiter, possible authenticated queue flooding and stale-message window remain explicit limits, not hidden feature promises.

## 16. REQUIREMENTS MATRIX SUMMARY

[67 requirements](FINAL_REQUIREMENTS_MATRIX.md): **42 PASS, 13 NOT VERIFIED, 10 EXTERNAL INPUT REQUIRED, 2 NOT APPLICABLE, 0 FAIL**, with exact requested status vocabulary and source page/implementation/method/evidence. Local PASS is separated from platform NOT VERIFIED and external inputs. Matrix includes all DATA-API items, PDF presentation, secret/dependency boundary, scope and claim honesty. It does not self-award jury scores or claim legal certification. Final archive/source evidence is recorded below and in the manifest.

## 17. KNOWN LIMITATIONS

- Demo synthetic; no confirmed pilot/agreement/interviews/effect metrics.
- Timepad, Добро.рф, payment, Пушкинская карта integrations absent; own/allocated quota only.
- Live MAX/HTTPS/mobile/web/native camera unverified; offline Compose delivery disabled.
- Network notifications may duplicate after ambiguous send; FAILED rows require operator review.
- Check-in limiter is process-local; authenticated bot-ingress quota/fairness and broad load capacity unverified.
- Signed initData is a bearer with a freshness window, not single-use login.
- Completion operation exists but worker does not auto-schedule all sessions COMPLETED; backup/retention/alerts need deployment configuration.

## 18. EXTERNAL INPUT REQUIRED

[Exact live checklist](docs/LIVE_MAX_VERIFICATION.md): real bot link, HTTPS API and mini-app URL, same bot attachment, official subscription with secret and four update_types, full worker, PG/migrations/trust store, real A/B/coordinator, membership, initial demo org/venue/session fixture, evaluator access/refresh procedure, availability window and responsible contact. Secret **names only**: DATABASE_URL, MAX_BOT_TOKEN, MAX_WEBHOOK_SECRET; optional MAX_CA_BUNDLE; MAX_BOT_USERNAME, APP_ENV/HOST/PORT, worker policy names documented there. No actual secret values in this report.

Organizer DATA-API template/version/validator when available; actual team/contact/roles for presentation. Git remote only for remote CI; source archive is an allowed alternative.

## 19. REMAINING RISKS

Actual MAX certificate chain, webhook registration/client payloads, launch/moderation, delivery latency/camera compatibility and main-flow timing can only be established in a live environment. A queued notification may be stale by click time; domain revalidates. Hot-session writes intentionally serialize; no scale/throughput SLA claimed. Readiness does not prove MAX availability. Public protocol review is not live interop proof.

## 20. SUBMISSION BLOCKERS

**EXTERNAL DEPLOYMENT / LIVE MAX VERIFICATION REQUIRED**: no working MAX link/HTTPS API, actual mobile/web main flow, private judge account access or measured live 60–90 s rehearsal. PDF pp. 7/9/11 requires actual access. User confirmed absence and forbade creating arbitrary production deployment. Local implementation audit can finish; final submission READY cannot be asserted.

DATA-API schema UNCONFIRMED alone is not an automatic blocker. Local tests are green; no unresolved reproduced Critical/High code failure. Team/contacts and final working-address slide are completion inputs, not fabricated.

## 21. EXACT VERIFICATION COMMANDS AND RESULTS

All commands below were executed. PowerShell unless noted. Repository cwd:

```text
<USER_HOME>/Documents/Codex/2026-09-16/firecrawl-plugin-app-6a314a73f8ac819195b0d55e36b9c609-openai-curated-2/outputs/mesto-est
```

| Command / cwd | Status | Actual result |
|---|---|---|
| docker version --format '{{json .}}'; docker info --format '{{json .ServerVersion}}' | PASS | Engine 29.2.1, desktop-linux available |
| docker compose config --quiet / repo | PASS | Valid service graph/env |
| & ./scripts/verify_compose.ps1 -Project mesto-m11-verify-m14-release / repo | PASS | Full command trace: m14-compose.txt; no-cache 47.45 s, cached 4.72 s, health/ready/start/persist/reset |
| sh ../docs/submission/evidence/m14-backend-check.sh / container:/repo/backend | PASS | Fresh hash install/editable install/pip check/Ruff/full 366 pytest/contract/license inventory; detail below |
| sh /repo/docs/submission/evidence/frontend-check.sh / pinned Node container, CI=true | PASS | Clean install/lint/typecheck/23 tests/build/Chromium 7 tests; 136.02 s including downloads |
| .venv/Scripts/python.exe -m pytest tests/test_logging.py -q / backend | FAIL→PASS | Red: 1 failed, 3 passed, missing ID; after fix: 4 passed; scope-test included in final full run |
| .venv/Scripts/python.exe -m pytest tests/test_openapi.py::test_submission_accepts_solution_name_without_team_identifier -q --tb=short / backend | FAIL→PASS | Red: 1 failed, extra TEAM requirement; fixed suite: 4 passed; final full run includes it |
| .venv/Scripts/python.exe -m pytest tests/integration/test_end_to_end_flow.py tests/integration/test_checkin_api.py tests/integration/test_coordinator.py tests/integration/test_inbox_worker.py tests/integration/test_outbox_worker.py -q --tb=short / backend | PASS | 52 tests, targeted PG regressions |
| & ./work/m14/repeat-demo.ps1 / taskroot | FAIL→PASS | Initial harness incorrectly expected counts from reset response; corrected to query demo status. Application reset was valid. Final 3 runs SQL verified; public copy: m14-repeat-demo.ps1 |
| backend/.venv/Scripts/python.exe scripts/verify_submission.py / repo | PASS | 23 operations, 14 checks, YAML/OpenAPI; official schema not asserted |
| backend/.venv/Scripts/python.exe scripts/verify_submission.py --strict / repo | BLOCKED (exit 2 expected) | Official schema/live HTTPS missing; no invented version/address |
| Pinned actionlint .github/workflows/ci.yml | PASS | Exit 0 |
| Pinned Gitleaks dir /repo --config /repo/.gitleaks.toml --redact --no-banner | PASS | Scan result in m14-security.txt |
| Pinned Gitleaks dir /audit and dir /bundle --redact --no-banner | PASS | M14 work logs 172.62 KB and built frontend 280.84 KB, no leaks |
| git rev-parse --verify HEAD; git remote -v / repo | NOT RUN (remote CI) | First exit 128 (unborn), second empty; no remote available |
| backend/.venv/Scripts/python.exe scripts/package_submission.py --milestone M14 / repo | PASS | ZIP readback, per-file manifest, current-source bytes and SHA256 sidecar independently verified; no Git commit/push |
| Real MAX smoke / HTTPS / mobile / web timed E2E | NOT RUN | NOT VERIFIED — LIVE ENVIRONMENT REQUIRED |

The outer final backend execution was:

```powershell
$repoPath=(Get-Location).Path
docker run --rm --name mesto-m14-backend-final --network container:mesto-m14-postgres -e TEST_DATABASE_URL=postgresql+asyncpg://ci:ci-local-only@127.0.0.1:5432/mesto_m14_test -e PYTHONUTF8=1 -v "${repoPath}:/repo" -w /repo/backend python:3.12.12-slim-bookworm@sha256:593bd06efe90efa80dc4eee3948be7c0fde4134606dd40d8dd8dbcade98e669c sh ../docs/submission/evidence/m14-backend-check.sh
```

Isolated PostgreSQL setup (executed once, test credential only):

```powershell
docker run -d --name mesto-m14-postgres -p 127.0.0.1:55414:5432 -e POSTGRES_USER=ci -e POSTGRES_PASSWORD=ci-local-only -e POSTGRES_DB=mesto_m14_test --health-cmd 'pg_isready -U ci -d mesto_m14_test' --health-interval 2s --health-retries 15 postgres:17.9-alpine@sha256:c7526c0f6c3f30260a563d7bcf8ad778effac59a44f8ffa86678c35418338609
```

Inside backend runner (exact script, fail-fast):

```sh
python -m venv /tmp/m14-venv
/tmp/m14-venv/bin/python -m pip install --require-hashes -r requirements.lock
/tmp/m14-venv/bin/python -m pip install --no-deps --no-build-isolation -e .
/tmp/m14-venv/bin/python -m pip check
/tmp/m14-venv/bin/python -m ruff check . ../scripts --config pyproject.toml
/tmp/m14-venv/bin/python -m ruff format --check . ../scripts --config pyproject.toml
/tmp/m14-venv/bin/python -m pytest -q --junitxml=../reports/m14-backend.xml
/tmp/m14-venv/bin/python ../scripts/verify_submission.py
/tmp/m14-venv/bin/python ../scripts/dependency_inventory.py python > ../reports/m14-python-dependencies.json
cd ..
/tmp/m14-venv/bin/python scripts/dependency_inventory.py npm > reports/m14-frontend-dependencies.json
```

Frontend exact outer command/steps/digest are in m14-frontend.txt; Docker exact pull/build/up/restart/down/query commands in m14-compose.txt and scripts/verify_compose.ps1. Full suite includes clean upgrade → downgrade base → upgrade, repeated twice, Alembic check (no model/schema drift), constraint catalog assertions and real rejection tests. No production DB used. An exploratory verifier invocation from task root used the wrong relative path and failed before execution; rerun from repo cwd succeeded. Patch-application context errors during editing were not application test failures.

### Archive / freeze evidence

Local M14 snapshot: sibling file mesto-est-M14-source.zip; checksum in mesto-est-M14-source.zip.sha256; per-file hashes in docs/submission/SOURCE_MANIFEST.json. Archive excludes Git-ignored .env, dependencies, build outputs, temporary screenshots, DB dumps and work files; public verification evidence is intentional. No HEAD was invented. Final checksum cannot appear inside the archive's own report without a circular hash; sidecar is the authority. This is a local verification freeze, not a claim of completed live judging freeze. Final extracted-archive secret scan passed with no leaks; independent readback confirmed current source equals every manifest entry and archive entry, and the sidecar SHA256 matches. No private environment or generated dependency/output directories are packaged. The archive contains 252 files, including the manifest. M13 snapshot was preserved.

Final archive commands, repository cwd (all PASS):

```powershell
backend/.venv/Scripts/python.exe scripts/package_submission.py --milestone M14
backend/.venv/Scripts/python.exe docs/submission/evidence/m14-archive-check.py . ../../work/m14/archive-review-final
$archiveReviewPath=(Resolve-Path ../../work/m14/archive-review-final).Path
docker run --rm -v "${archiveReviewPath}:/archive:ro" ghcr.io/gitleaks/gitleaks@sha256:c00b6bd0aeb3071cbcb79009cb16a60dd9e0a7c60e2be9ab65d25e6bc8abbb7f dir /archive --redact --no-banner
```

The extraction destination must be new when repeating this check. The scanner used no repository path exclusions for the extracted archive. Scan output and final archive checksum are kept outside the frozen source to avoid circular self-hashing.

## 22. LAST SAFE ACTIONS BEFORE SUBMISSION

Current turn ends after local report. With a new explicit command and live inputs: configure authorized HTTPS/MAX, test actual mobile/web roles, perform timed rehearsals, complete private handoff/real addresses, check organizer DATA-API reply, re-run contracts and freeze updated archive. No public secrets. No M15, new features, commit/push or deployment started.

**M14 BLOCKED — NOT READY. Local verification complete; external deployment/live MAX evidence required.**
