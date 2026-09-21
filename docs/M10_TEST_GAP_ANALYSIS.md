# TEST GAP ANALYSIS — M10

Initial review: 2026-09-16, before M10 code changes. Baseline M9:331 backend tests,
17 component tests,7 browser tests. No coverage percentage target.

## Sources and scope

No applicable AGENTS.md exists in repository or its workspace ancestors. Dependency/package
AGENTS files outside this repository do not define this project's invariants. The authoritative
invariants are ARCHITECTURE.md I01–I17 and the explicit milestone instructions. Compared against
IMPLEMENTATION_PLAN.md, actual backend/src/mesto_est, frontend/src and existing test inventory.
Repository is unborn/untracked; no commit/diff baseline is claimed.

The original M10 plan proposed a new demo.py seed/reset CLI. It is absent in existing code.
The current user explicitly forbids new product features, so M10 will not introduce it.
Isolated test fixtures and a repeatable integrated scenario are allowed; production demo reset
and live MAX rehearsal remain known gaps, not falsely marked implemented.

## Existing evidence and gaps

| Category | Existing meaningful evidence | Remaining risk / M10 action |
|---|---|---|
| DOMAIN join/duplicate/FIFO/cancel/create/expire/accept/decline/double/wrong owner/capacity | test_participation, test_session_lifecycle, test_idempotency, test_constraints, states/deadlines | Individual operations well covered. Add full transport→domain→outbox→mini-app→admission chain checking persisted state. |
| CONCURRENCY simultaneous accept/cancel vs accept/expiry vs accept/check-in/worker claim | concurrency/test_serialized_races, test_checkin_races, test_outbox_worker with real pg_blocking_pids | Preserve real PG proof; review new failure paths rather than replacing with SQLite/mocks. |
| IDEMPOTENCY callback/REST/commit-loss/cancel/check-in | test_max_bot, test_inbox_worker, test_transaction_retry, test_idempotency, test_checkin_api | Combined HTTP ingress retry→worker→MAX transport path has no single automated end-to-end test. |
| OUTBOX timeout/5xx/429/4xx/restart | test_protocol/test_worker_policy, test_outbox_worker, killed-process test_worker_restart | Most worker tests substitute a high-level Transport; combine actual MaxBotClient HTTP mock with worker and persisted delivery outcomes. |
| AUTH invalid/tampered/expired/roles/org | security/test_init_data, test_miniapp_auth, test_coordinator, test_checkin | End-to-end tests often override get_actor. New integrated scenario must use genuinely signed synthetic initData, no actor override. |
| ERROR UX invalid transition/expired/cancelled/MAX down | bot tests and App401/network states, Pass/CheckIn components | DB connection refusal/timeout coverage is readiness-only or injected SQLAlchemyError; real asyncpg failure may bypass HTTP503 handling. Frontend malformed/late successful responses and navigation after pending errors need adversarial review. |
| API status/schema/validation | participation_api, checkin_api, miniapp, coordinator, webhook parsing | Many read responses are dictionaries; add critical contract shape/status assertions along full scenario and invalid input cases; test safe DB errors beyond /ready. |
| FRONTEND critical states | empty, confirmed/cancelled/expired list,401,network failure,pass/QR/scannerfallback,coordinatorconfirmation | Check expired authorization with already-visible pass/check-in; late responses after navigation; unavailable backend followed by recovery; failed payload processing must not show optimistic success. |

## Invariant mapping

| Invariants | Main existing tests | M10 additional pressure |
|---|---|---|
| I01/I04 capacity | constraints, participation/capacity_two_offers, serialized races | Full flow C+A≤K after every committed stage |
| I02/I03 uniqueness | duplicate DB constraints, join/accept races | Duplicate ingress/callback + independent DB counts |
| I05 FIFO | joined_at tie queue_seq, concurrent joins | Ordered participants through expired/next offer flow where needed |
| I06/I07 owner/deadline | wrong owner before/after accept, DB-clock race deadlines | Signed actor in complete HTTP scenario |
| I08/I09 replay | accepted current-state replay, repeated cancel/outbox uniqueness | Network retry through the public interfaces |
| I10/I14 pass/check-in | unique constraint, real check-in races, revoke/wrong-org | Owner pass from signed API, manual check-in and replay |
| I11/I12 linked states | relation constraints, invariant helper, incompatible states | Assert offer/entry/booking linkage in integrated final state |
| I13 terminal session | cancel_session lifecycle tests | Cancelled/expired UX remains honest under delayed notifications |
| I15 atomic audit/outbox | rollback injection, inbox final fence, killed worker recovery | Real transport failure cannot undo accepted booking |
| I16 session locking | real PostgreSQL races, coordinator publish and membership review | Inventory writes unchanged; no unguarded reset/seed product path |
| I17 tenant | composite FK, coordinator/CheckIn forbidden, role revocation | Signed HTTP authority across full flow |

## Execution plan (writing-plans + TDD)

- [x] Add integrated test under backend/tests/integration using existing isolated world,
  real FastAPI/PostgreSQL, durable webhook/inbox/outbox and MaxBotClient with HTTP stub.
  Exercise main scenario and assert invariants, persisted state and response contracts.
- [x] Reproduce concrete API/DB and frontend failure gaps as failing tests, then minimal fixes.
- [x] Independent adversarial review: exploit existing surfaces, report reproducible paths.
- [x] Run all backend tests on isolated PostgreSQL; all frontend typecheck/lint/tests/build/
  browser scenarios; inspect any failure and rerun the affected suite after fixes.
- [x] Update architecture only for corrected behavior; final report includes FOUND ISSUES,
  FIXED ISSUES, KNOWN RISKS, exact commands and actual PASS/FAIL/NOT RUN.

Live MAX and camera are unavailable for verification; fixtures must not be labelled real MAX.
M11, Docker architecture and production deployment remain out of scope.


## Findings and fixes after adversarial verification

| ID | Proven failure | Minimal correction | Regression evidence |
|---|---|---|---|
| F1 HIGH | start/deeplink reply committed to outbox but delivery becomes FAILED/INVALID_NOTIFICATION; no MAX request | write canonical SESSION enum value, accept exact legacy session value | test_full_http_bot_waitlist_pass_checkin_with_max_failure; test_start_reply_refresh_accepts_canonical_and_legacy_session_type |
| F2 MEDIUM | actual authenticated request with refused PostgreSQL connection returns500 instead of503 | safe OSError/TimeoutError503 boundary | test_authenticated_api_connection_refusal_returns_safe_503; test_backend_transport_failure_has_retryable_safe_response |
| F3 MEDIUM | pass-issuance POST fails after navigation and overwrites unrelated detail page | tracked AbortController and stale-completion guards | late pass issuance failure cannot replace the page after navigation |
| F4 MEDIUM | org-B venue load fails, org-A options remain visible | clear scope data and render form only after successful current load | failed venue fetch never exposes previous organization venues |

Each failure was observed RED before its fix. F1 emerged from the new cross-layer test;
F3/F4 were identified independently by read-only review, then reproduced locally.
Additional tests protect503 recovery, expired authorization hiding an already visible QR,
REVOKED/CLOSED credential hiding, canonical/legacy persisted references and actual messages/
answers HTTP contracts. No coverage percentage was used to decide completeness.

### Remaining honest limits

- Live MAX/camera: NOT RUN; local browser fixtures and HTTP stubs do not prove live embedding.
- A production demo reset CLI does not exist. Disposable test cleanup is not that feature.
- Existing FAILED notifications are not automatically requeued by this fix. Pending legacy
  references are readable; operators must inspect previously failed records before retry.
- At-least-once delivery can duplicate network messages after an uncertain send/crash;
  domain effects remain idempotent. Existing killed-process test verifies this boundary.
- In-memory pending coordinator creation survives in-app retry, not full browser restart;
  check current sessions after reopening (M9 limit). Single-process check-in rate limit remains.

Final execution evidence and exact commands: ../M10_REPORT.md.

Final verification:340 backend PASS /225.93s;23 component PASS /4.29s;7 Playwright PASS /12.0s. TypeScript, ESLint, build, Ruff, pip and Alembic checks PASS. See report for exact commands and RED evidence.
