# M14: independent frontend, documentation and judge review

> Public edition M17: machine home paths and live object/request IDs were redacted where present; original verification outcomes and timestamps are preserved. `PRIVATE-LIVE-REF-*` values are publication labels, not API inputs.

Date: 2026-09-16. Scope: current source, frontend tests/browser-test definitions, README, ARCHITECTURE, PRODUCT, DEMO, PITCH, SUBMISSION_CHECKLIST, actual API routes, OpenAPI and DATA-API. Earlier milestone reports were not treated as fresh execution evidence. No production code changed; no shared DB tests run.

## Decision

No new critical/high implementation defect found in the reviewed frontend. Local checks below pass. **This is not a submission-ready verdict:** working MAX access, real mobile/web walkthrough, live HTTPS, official evaluator configuration and final technical handoff remain unresolved in the reviewed materials. These limitations are stated honestly, rather than disguised as successful live integration.

The official brief was freshly extracted from `<USER_HOME>/Downloads/Досуг и развлечения.pdf` using pypdf. SHA256 independently matches `638e5de074ea38645f367d2c9d00385064a6db4c8e29036d1efc450a04c0914a`. Relevant requirements read: pp.2,5–20, including all admission/submission requirements on pp.7,9–11. This was content review, not PDF typography certification.

## Fresh executable evidence

| Command | Directory | Result |
|---|---|---|
| `npm test` | frontend | Exit 0; 4 files, 23 tests passed; 25.94 s |
| `npm run build` | frontend | Exit 0; `tsc --noEmit` and Vite production bundle succeeded; 49 modules |
| `npm run lint` | frontend | Exit 0; ESLint |
| `npm run typecheck` | frontend | Exit 0; TypeScript |
| `./backend/.venv/Scripts/python.exe scripts/verify_submission.py` | repository root | Exit 0; OpenAPI standard + runtime route/schema parity, 23 operations, 14 DATA-API checks |

The verifier explicitly reports official evaluator validation NOT RUN, schema/version/validator unavailable, live HTTPS URL missing and team identifier missing. Its non-strict exit 0 does not certify final submission readiness. Initial host review inspected browser-test source without rerunning the suite. The subsequent isolated Linux rerun below renews frontend/browser evidence; earlier DB/application-Docker timings are not renewed by this reviewer. The host build regenerated `frontend/dist` as the expected build output.

### Subsequent fresh Linux verification

The coordinating agent requested a complete clean CI-equivalent rerun. The pinned `node:24.18.0-bookworm-slim` image at digest `6f7b03f7c2c8e2e784dcf9295400527b9b1270fd37b7e9a7285cf83b6951452d` ran the existing frontend-check.sh with `CI=true` and repository mounted read-only; all writes were to a disposable container copy. Clean npm ci, lint, typecheck, 23 unit tests, production build, Chromium dependency installation and **all 7 Playwright browser fixtures passed**, Docker exit 0. Total 136.02 s includes downloads; browser tests 8.5 s. Exact expanded command/output: `work/m14/frontend-final.log`; public reproduction/result: [m14-frontend.txt](submission/evidence/m14-frontend.txt). This is local Linux execution, not remote hosted CI or live MAX. Browser fixtures serve Vite, while production build is a separate successful stage.

The actual 11-page public `docs/submission/PITCH.pdf` was text-extracted; technical slide and representative problem/demo/pilot/final slides retain the same NOT PROVIDED / NOT RUN / hypothetical-effect boundaries as PITCH.md.

## Adversarial claims and findings

Severity concerns the consequence if the challenged claim were made. “Real” identifies observed implementation/material state; “hypothetical” means a proposed failure or unsupported assertion, not a reproduced defect.

| # | Challenged claim / adverse scenario | Real or hypothetical; severity | Evidence and conclusion | Classification |
|---|---|---|---|---|
| 1 | “The package is ready for technical admission because local tests pass.” | Real external gap; **critical for admission** | Official PDF p.7 requires the main flow in MAX mobile and web; p.9 says Docker does not replace working MAX; p.11 gives 0 when the MAX core scenario cannot be checked. README:7, PITCH:7 and DATA-API:8 still show no live result/URL. Honest blocker, not a new UI defect. | Limitation |
| 2 | “The 85-second show is a measured live end-to-end run.” | Hypothetical false claim; high | DEMO explicitly calls 85 seconds a director's timing; actual local commands run domain services without MAX delivery. PDF pp.9,13 require a checkable real flow. Do not convert rehearsal timing or mocked screenshots into a measured MAX claim. | Demo / limitation |
| 3 | “A newly created session can be shared directly from the current coordinator screen.” | Real preparation gap; medium; **documented fix applied** | Coordinator.tsx offers create/publish/check/cancel but no share-link control or displayed UUID. DEMO now requires an authenticated existing sessions API read and a verified deeplink BEFORE the timer, including after live reset/recreation. No hidden terminal/DB edits are part of the timed show. | Confirmed fact / limitation |
| 4 | “Camera availability is necessary, or a hung bridge call traps the operator permanently.” | Hypothetical failure; high impact, not reproduced | CheckIn.tsx capability check, explicit QR confirmation, strict token format, 15-second timeout, manual-abandon button and generation fence are present. Current unit tests cover missing scanner, rejection and hanging-call abandonment. Manual input posts to the same permission-checked endpoint. Actual native camera overlay behavior remains untested. | Confirmed code/test fact / limitation |
| 5 | “Frontend success is optimistic even when the backend is down or auth expires.” | Hypothetical defect; high impact, not found | api.ts throws on failed status; App clears stale pass data; CheckIn updates result only after successful response. App tests include backend recovery, expired auth hiding a displayed pass, and late repair failure after navigation. Unknown check-in outcome requests a safe retry. | Confirmed code/test fact |
| 6 | “DATA-API is officially validated and entirely self-contained.” | Real external/input gap; high for submission | DATA-API:4 has UNCONFIRMED, :8 has null URL, :151 requires offer ID from B's callback or local fixture observation. There is no fabricated public offers-list/token-mint endpoint. Project verifier validates routes/references, not an unknown organizer schema or human callback capture. | Limitation |
| 7 | “The product already reduced empty seats or coordinator effort; Kazan park is a partner.” | Hypothetical unsupported assertion; medium/high for product credibility | PRODUCT calls problem/segment hypotheses, metrics a pilot plan, venue synthetic and partnership unconfirmed. PITCH/PDF repeat no measured effect/no pilot. Domain tests establish mechanics, not user demand or business effect. | Hypothesis / demo |
| 8 | “The command list contains a working external MAX setup or an invented login.” | Hypothetical phantom-command defect; medium, not found | README/DEMO commands map to actual demo CLI `seed/status/scenario/reset`, Alembic and npm scripts; bot.py implements `/start`, `/status`, `/my` and `s_<uuidhex>`. README says live setup is external and no password/JWT endpoint exists. Commands were source-checked; Docker/DB CLI was not rerun here. | Confirmed source fact / limitation |
| 9 | “Responsive browser tests prove both MAX clients work.” | Hypothetical overclaim; high for admission | browser-tests explicitly replace Bridge and `/api/**`; Playwright starts Vite. They test layout/interaction at 360/1280 px, not real MAX identity, webhook, worker delivery or native camera. README calls them fixtures. | Demo / limitation |
| 10 | “The pilot/replication plan is already specific enough for maximum scaling marks.” | Real product-evidence limitation; medium | PDF p.12 gives scaling 35% of product score; pp.19–20 ask where first, resources, adaptation, access and next step. PRODUCT describes reusable core and adaptations, but does not select a concrete next context beyond the initial Kazan segment or provide a committed pilot owner. Do not invent these; obtain/label a proposed target and decision criterion. | Hypothesis / limitation |
| 11 | “Repeated UI creation is durable across every browser restart.” | Hypothetical boundary; medium | Coordinator.tsx preserves the same UUID/body in `pending.current` after an unknown result and locks navigation; tested same-page retry succeeds. That ref is in-memory. A complete reload loses it, so no universal across-restart UI dedupe promise is supported. Existing docs only claim same-id/body server idempotency. | Confirmed code fact / limitation |

## UI state and mobile/web review

- **Entry/auth:** outside MAX yields the launch shell; production build rejects DEV auth configuration. Credentials travel as headers, not URLs, and API requests disable caching/redirect following. Existing tests do not establish real MAX mobile/web launch compatibility.
- **Owner:** loading/empty/error/cancelled/expired/pass-used states exist. Used/revoked/closed credentials are not rendered. Valid pass QR is generated locally from the opaque token, with a quiet zone; the decode test proves the token payload. Polling refreshes every 15 seconds while visible; the backend remains authoritative at admission.
- **Coordinator:** no-membership/empty-session/no-venue states are explicit. Venue state is cleared on organization transitions. Session creation uses the displayed device timezone and converts to ISO; session display uses venue timezone. Cancellation requires an explicit named-session confirmation. Unknown creation responses retain the payload for retry rather than creating a new UUID.
- **Check-in:** manual code remains available without camera capability. Rejection/invalid scan cannot navigate a scanned URL. Context changes clear the previous token/result; current generation fences abandoned scans. Cancellation/completion closes new-entry controls. Historical duplicate lookup is available at API level; the UI does not expose manual lookup for an already-closed context.
- **Responsive evidence limit:** CSS provides narrow-screen layouts and 48px primary controls. Existing browser definitions inspect width overflow and common journeys; they do not cover real mobile keyboards, native camera overlay dismissal or touch behavior inside MAX. A late-resolution-after-abandonment test and a timer-expiry test would strengthen scanner coverage but no corresponding code defect was found.

## Demo practicality and minimal change

DEMO.md was changed only with coordinator authorization: prepare the correct current session ID/deeplink through the existing authenticated sessions endpoint before starting the timer; verify title/date/venue, provide A/B the link, open the coordinator context, and repeat preparation after a new session. Auth headers never enter the link. This documents the existing operator workflow; it adds no product capability.

The stateful API/demo sequence is coherent: seeded B is already WAITING, so DATA-API's join expects 200 rather than pretending to demonstrate a fresh join; A cancellation reserves one offer; B accepts using the resolved offer ID; the pass is read owner-scoped; coordinator submits the code; duplicate check-in expects the same ID/time. Live offer ID acquisition and fresh auth are explicit preconditions, not hidden automatic capabilities.

Before final judging: provision and measure the real MAX mobile/web path, resolve public/private handoff and official DATA-API requirements, update technical addresses/team fields, then regenerate the final PDF/archive/manifest consistently. Do not mark these complete from this local review. Product improvements such as a share control or a new integration are outside this review and were not implemented.

## Evidence classes for final reporting

- **Confirmed fact:** fresh host and clean Linux 23 frontend tests, lint/typecheck/build, seven Linux browser fixtures, source-inspected routes and fresh 23-operation OpenAPI parity.
- **Demo:** synthetic organization/users/session; mocked Bridge/API browser scripts; isolated local domain scenario.
- **Hypothesis:** audience problem prevalence, reduced empty seats/manual effort, future pilot/replication targets.
- **Limitation:** no fresh live MAX/mobile/web/camera result, no working HTTPS URL in reviewed handoff, unknown official DATA-API schema, in-memory UI retry boundary, no pilot agreement or measured impact. Earlier backend/browser/Docker results require their own current evidence.
