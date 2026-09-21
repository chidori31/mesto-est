# M14 — judge attack and claim audit

2026-09-16. Severity describes impact if the claim succeeds. A hypothetical attack rejected by code and fresh tests is not a discovered vulnerability. Full execution evidence: FINAL_TECHNICAL_REPORT.md, m14-backend.xml and m14-frontend.txt. Detailed independent reviews: M14_DOMAIN_REVIEW.md, M14_MAX_SECURITY_REVIEW.md, M14_FRONTEND_DOCS_REVIEW.md.

| ID | CRITERION | ISSUE | SEVERITY | EVIDENCE | REAL OR HYPOTHETICAL | FIX | STATUS AFTER FIX |
|---|---|---|---|---|---|---|---|
| J01 | Admission / integration | Jury cannot open the core scenario in real MAX | CRITICAL (submission) | User confirms no live environment; PDF7/9/11; URLs absent | REAL external gap, not code defect | Separately authorized HTTPS/MAX setup and live verification | OPEN — EXTERNAL DEPLOYMENT / LIVE MAX VERIFICATION REQUIRED |
| J02 | Functionality | Two accepts spend the final place twice | CRITICAL | `test_simultaneous_same_offer_accept_creates_one_booking`, `test_two_users_compete_for_one_unreserved_place`; real PG locks | HYPOTHETICAL attack rejected | Existing Session FOR UPDATE, reservation accounting, unique booking | PASS — one committed effect |
| J03 | Stability | Retry after successful commit creates new booking | HIGH | `test_network_loss_after_accept_commit_replays_current_booking`, current-state receipt replay | HYPOTHETICAL attack rejected | Existing command/resource idempotency | PASS — same booking, including later cancellation |
| J04 | Functionality | Expired offer accepted after time spent waiting on lock | HIGH | `test_accept_uses_database_clock_after_waiting_for_session_lock`, expiry races | HYPOTHETICAL attack rejected | Existing post-lock DB clock and atomic expiration | PASS — no late admission to booking |
| J05 | Functionality | Cancel versus accept corrupts capacity/queue | HIGH | `test_cancel_booking_vs_accept_offer`, `test_cancel_session_vs_accept`, both lock orderings | HYPOTHETICAL attack rejected | Existing common session lock | PASS — final state invariants |
| J06 | Security | Foreign user accepts another offer | HIGH | `test_wrong_user_cannot_accept_racing_with_owner`, HTTP/bot owner tests | HYPOTHETICAL attack rejected | Existing owner before receipt/state checks | PASS — no foreign booking |
| J07 | Security | Coordinator changes another organization | HIGH | `test_foreign_org_venue_and_checkin_rejected`, forged org/revoked role tests | HYPOTHETICAL attack rejected | Existing DB membership and tenant checks | PASS — backend authorization |
| J08 | Security | Tampered initData or DEV flag forges identity | CRITICAL | `tests/security/test_init_data.py`, miniapp auth/settings tests | HYPOTHETICAL attack rejected | Existing HMAC/canonicalization/freshness and production guards | PASS — no trusted arbitrary user_id |
| J09 | Stability | Two scanners create two CheckIn records | HIGH | `test_two_checkins_token_and_code_one_physical_admission`, DB unique pass admission | HYPOTHETICAL attack rejected | Existing session serialization + unique CheckIn | PASS — same ID/time replay |
| J10 | Safety | Demo reset destroys real rows | CRITICAL | `test_reset_preserves_real_booking_pass_and_outbox`, mixed-session refusal, production guards | HYPOTHETICAL attack rejected | Existing demo-only organization/session guard and no row deletion | PASS — real records preserved |
| J11 | Worker | Two claimers own one due message; test name overstates two-row proof | MEDIUM evidence gap | Old test only had one row; new `test_two_uncommitted_claims_skip_locked_and_claim_distinct_rows` | REAL verification gap | Added held-uncommitted leader and separate PG backend follower | FIXED — deterministic test PASS |
| J12 | Worker | Reclaimed inbox old owner commits booking anyway | HIGH potential; MEDIUM evidence gap | Old test mocked final fence; new `test_reclaimed_inbox_fences_old_uncommitted_domain_transaction` | REAL evidence gap; exploit rejected | Actual concurrent lease replacement after flushing old domain writes | FIXED — stale transaction rolls back, new owner commits once |
| J13 | Observability | Cannot trace request through booking/offer/outbox/delivery | MEDIUM | Baseline formatter dropped IDs; check-in/coordinator generated unrelated audit IDs | REAL defect | Typed safe UUID fields, request/inbox correlation, persisted outbox metadata, worker outcomes | FIXED — formatter + HTTP audit + full transport E2E assertions PASS |
| J14 | Observability | Recipient mislabeled as initiating actor; expiration loses correlation | MEDIUM | Independent review of initial M14 instrumentation | REAL intermediate defect | Separate recipient_id; per-run expiration correlation shared with audit/outbox/result | FIXED — source review; full regression PASS |
| J15 | Stability | MAX outage rolls back valid booking or loses durable notification | HIGH | E2E timeout/503/429/400; worker restart; atomic rollback tests | HYPOTHETICAL attack rejected | Existing transactional outbox, retries/failure state | PASS — booking persists; delivery classified |
| J16 | Delivery | Claim promises exactly-once notification | MEDIUM | Crash after send before SENT; actual killed-process test with fake MAX socket | REAL accepted limitation | Document at-least-once; stable commands/idempotency | ACCEPTED — message may repeat, business effect does not |
| J17 | Auth | Stolen valid initData replays during its hour | MEDIUM | Stateless signed bearer revalidates, reviewed fresh validator | REAL model limitation | HTTPS/no-store/no logs; bounded freshness; no single-use claim | ACCEPTED — not a signature bypass; no bearer theft resistance claim |
| J18 | Abuse | Check-in limiter doubles across API replicas | MEDIUM when scaled | Process-local deque; two-instance probe | REAL scale limitation | Explicit single-API MVP boundary; shared limiter prerequisite | ACCEPTED — do not scale API as-is |
| J19 | Abuse | Valid user floods bot inbox faster than global ~1.82/s delivery | MEDIUM | No per-user ingress quota; queue model/code inference | HYPOTHETICAL availability attack, not load-tested | Document ingress/fairness monitoring before broad public load | OPEN operational risk; no invented throughput guarantee |
| J20 | UI | Missing/denied camera prevents admission | HIGH | CheckIn components and mobile/web browser fixture tests | HYPOTHETICAL attack rejected locally | Existing manual code and explicit submit | LOCAL PASS; actual MAX clients NOT VERIFIED |
| J21 | Demo | Presenter needs terminal repair to discover session link mid-demo | MEDIUM | Coordinator has no copy-link control; old DEMO omitted preparation | REAL documentation gap | Explicit pre-timer authenticated session-ID/deeplink preparation | FIXED documentation; live rehearsal outstanding |
| J22 | API docs | Phantom API or wrong schema/HTTP status breaks evaluator | HIGH | Real routes↔OpenAPI↔14 executed YAML checks | HYPOTHETICAL attack rejected locally | Generated contract + real PG HTTP sequence | PASS locally; official schema remains UNCONFIRMED |
| J23 | Submission tool | Verifier rejects absent team ID although solution name is present | LOW | PDF10 says name OR identifier; red regression reproduced failure | REAL validation bug | Accept either identifier; no fabricated team information | FIXED — test_submission_accepts_solution_name_without_team_identifier |
| J24 | Secrets | Token/pass/SQL leak into logs or frontend | HIGH | Gitleaks, canary tests, formatter allowlist, production bundle marker check | HYPOTHETICAL attack rejected in scanned paths | Typed UUID/control values only; no arbitrary message/exception/header logging | PASS scoped scan/tests; proxy/live logs still require external review |
| J25 | Docker | Fresh app starts before migrations or loses data on restart | HIGH | Fresh project volume; migrate/demo exit0; health; row fingerprints before/after restart/down/up | HYPOTHETICAL attack rejected | Existing health/completion dependency barrier | PASS — no fragile startup sleep |
| J26 | Product evidence | Pilot, external ticket integration, improved metrics are presented as facts | HIGH credibility | PRODUCT/PITCH explicitly synthetic, unconfirmed and absent | HYPOTHETICAL overclaim rejected | Preserve distinctions below | PASS — no fabricated traction/agreements |
| J27 | Notification UX | Notification rendered before cancellation is stale when delivered | LOW | State read then external I/O are not one transaction | REAL residual race | Later click always rechecks current locked state | ACCEPTED — stale button cannot resurrect participation |

## FOUND / FIXED / KNOWN

Found and fixed: J11–J14, J21, J23. No confirmed unresolved Critical/High code defect found in the reviewed supported paths. J01 is a real admission blocker owned by external deployment/live verification, explicitly confirmed by user. This is not a statement that unknown defects are impossible. Medium operational limitations J16–J19 and real platform verification remain visible.

## Product / jury claim audit

| Class | Allowed claim | Evidence / restriction |
|---|---|---|
| CONFIRMED FACT | Modular monolith, real PostgreSQL constraints/transactions, verified HMAC and organization roles | Source + fresh tests; implementation fact, not a production performance claim |
| CONFIRMED FACT | Bot operations and Bridge calls match reviewed official public API | Current official source table; no live transport/client compatibility claim |
| DEMO RESULT | Synthetic capacity1 flow returns one booking/pass/check-in after three reset runs | m14-repeat-demo.json; offline DB/domain, no MAX delivery |
| DEMO RESULT | Local browser fixtures render at360/1280px and manual fallback works | m14-frontend.txt; simulated Bridge/API, not actual MAX client |
| HYPOTHESIS | FIFO offers reduce empty places and coordinator effort for young Kazan participants | PRODUCT.md; interviews/baseline/effect sizes absent |
| HYPOTHESIS | One coordinator, one venue/type, two-week pilot can test refill/attendance/effort | Pilot proposal only; no agreement or users claimed |
| HYPOTHESIS | Core transfers to another venue/city with new quota owner and data | Scaling plan; not proven nationwide readiness or arbitrary throughput |
| LIMITATION | Synthetic data, own/allocated quota only | No external stock reconciliation |
| LIMITATION | Timepad, Добро.рф, payment, Пушкинская карта absent | Explicitly stated in README/PRODUCT/PITCH |
| LIMITATION | Live MAX/HTTPS/mobile/web/real scanner and active60–90s rehearsal are unverified | User confirmed environment absent; no substitute PASS |
| LIMITATION | Remote CI unavailable; no Git HEAD/remote | Local equivalent tested, archive alternative provided |
| LIMITATION | DATA-API evaluator version/validator not provided | UNCONFIRMED; PDF-derived draft, not an official schema |

No measured pilot improvement, partner agreement, working live endpoint or actualMAX timing was invented. Team identity/contacts remain operator input for final presentation; DATA-API already has the solution name required by PDF10.
