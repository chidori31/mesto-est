# MILESTONE REPORT — M7

## DONE

M7 code integration: user-facing MAX mini-app, React/TypeScript/Vite. Own booking list/history,
booking detail, honest pass status shell. Loading/empty/success/cancelled/expired/error states.
Read-only owner-scoped API and official MAX initData signature/freshness verification.
Safe explicit local DEV authentication, production default/fail-closed guards.
No M8 QR issuance/scanner/check-in, catalog, domain rewrite or deployment.

## FILES

- `frontend/`: exact package versions + package-lock.json, Vite/TS/ESLint config,
  React screens, API/Bridge adapters, responsive CSS, component and browser tests.
- `backend/src/mesto_est/auth/max_init_data.py`, `auth/dependencies.py`: signed identity.
- `backend/src/mesto_est/miniapp.py`: list/detail/pass-status queries with owner filtering.
- `backend/src/mesto_est/settings.py`, `main.py`: DEV guards, safe errors, routers/static mount.
- `backend/tests/security/test_init_data.py`, `tests/integration/test_miniapp*.py`.
- `.env.example`, `.gitignore`, README, ARCHITECTURE, IMPLEMENTATION_PLAN, MAX_INTEGRATION_MATRIX.
- `docs/M7_DESIGN.md`, `docs/M7_MAX_INTEGRATION.md`, `docs/m7-{list,pass}-{360,1280}.png`.

## VERIFICATION

Windows; Python3.12.0; PostgreSQL17.11 real isolated database `mesto_m7_test`;
Node24.18.0/npm11.16.0. Test DB credentials remain outside outputs in ignored scratch.
Commands below actually executed, relative to indicated directories.

Backend (`outputs/mesto-est/backend`):

```powershell
$env:TEST_DATABASE_URL=[IO.File]::ReadAllText((Resolve-Path '..\..\..\work\m7\db-url.txt'))
$env:DATABASE_URL=$env:TEST_DATABASE_URL
& .venv/Scripts/python.exe -m pytest -q
& .venv/Scripts/python.exe -m pytest tests/security/test_init_data.py tests/integration/test_miniapp.py tests/integration/test_miniapp_auth.py -q
& .venv/Scripts/python.exe -m ruff check .
& .venv/Scripts/python.exe -m ruff format --check .
& .venv/Scripts/python.exe -m pip check
& .venv/Scripts/python.exe -m alembic current
& .venv/Scripts/python.exe -m alembic check
```

Targeted final M7 suite: **46 PASS /12.95s**. Covers HMAC independent Node vector,
unknown signed fields, literal plus/unicode/encoding, tamper, duplicate fields/headers,
wrong token, invalid identity, auth expiry/future, production/remote/Origin/forwarded DEV
rejection, SQLAlchemy routing query bypass, ownership, foreign404, no pass secrets,
existing pass states. Pip check PASS. Alembic head0003_worker; schema check PASS, no changes.
Final full regression: **282 PASS /203.91s**, including all previous M1–M6 tests. Ruff check PASS; format check PASS,86 files.

Frontend (`outputs/mesto-est/frontend`):

| Actual command | Result |
|---|---|
| `npm ci` | PASS;193 packages installed, audit0 vulnerabilities at execution |
| `npm run typecheck` | PASS |
| `npm run lint` | PASS |
| `npm test` | PASS;7 component tests |
| `npm run build` | PASS;18 modules, JS228.80kB /72.04kB gzip |
| `npx playwright test` | PASS;3 tests, Microsoft Edge,360/1280px and outside-MAX gate |

Browser fixtures verify navigation list→detail→pass→detail, visible content, no horizontal
scroll/page errors and auth header transport. Screenshots inspected. All displayed sample
bookings are synthetic DEMO data. This is not live MAX or a production deployment.

Negative build check (workspace):

```powershell
$env:VITE_DEV_AUTH='1'
npm --prefix outputs/mesto-est/frontend run build
Remove-Item Env:VITE_DEV_AUTH
```

Build intentionally **FAIL/exit1** with `DEV authentication must be disabled for every build`:
security check **PASS**. Normal production build above PASS.

Local running backend: started hidden `.venv/Scripts/python.exe -m mesto_est` via
Start-Process with database URL from scratch. Actual smoke command:

```powershell
foreach ($path in @('/health','/ready','/miniapp/','/api/me/bookings')) {
  $r=Invoke-WebRequest -Uri ('http://127.0.0.1:8000'+$path) -SkipHttpErrorCheck
  Write-Output ($path+' '+$r.StatusCode)
  if($path -eq '/api/me/bookings') {
    if($r.StatusCode -ne 401){throw 'Unsigned API allowed'}
  } elseif($r.StatusCode -ne 200){throw 'Smoke failed'}
}
```

**PASS:**200,200,200,401 respectively. No MAX outbound request in this smoke.

TDD evidence: initial auth26 FAIL→26 PASS; read API2 FAIL404→2 PASS; component suite
initial missing App FAIL→7 PASS. One component test initially returned its list fixture
for the detail request (mock changed after click); corrected fixture ordering.
Review reproduced DEV DB URL routing-override bypass: regression FAIL before fix,
PASS after rejecting query parameters. Independent reviewer checked auth/owner boundaries and confirmed the routing-override fix; no remaining important findings.
Initial Ruff findings fixed and formatted; no unresolved implementation failure claimed.

**REAL MAX MINI-APP SMOKE TEST: NOT RUN.** No configured real mini-app environment.
Native bot registration and live iOS/Android/MAX web launches still need credentials/HTTPS
settings and test users; mock/browser tests do not prove provider acceptance.

## RISKS

- MAX real-client launch/embedding/CDN behavior is unverified. Official sources and exact
  registration boundary: docs/M7_MAX_INTEGRATION.md.
- Signed initData is a bearer credential valid up to1hour; secure HTTPS environment required.
  It is not one-use authentication. Domain idempotency remains the existing M4 mechanism.
- DEV requires genuinely separate local credentials/database; name checks cannot establish
  data provenance. It cannot be enabled with production config or a live MAX token.
- Pass shell is deliberately not an admission credential. Full pass/check-in is M8.

## DECISIONS

- Native MAX bot launch button configured in official settings, no guessed open_app payload.
- Same-origin mini-app and API; no external user login, localStorage token or arbitrary user_id.
- HMAC matches official algorithm; freshness3600s per recommendation, future30s local policy.
- start_param only routes to an owner-checked booking. Platform never authenticates.
- Semantic HTML/CSS instead of MAX UI dependency after reviewing its current documentation.
- No schema or booking/waitlist/offer writer changes. All management remains in bot.
- TypeScript6.0.3 chosen within typescript-eslint supported range (<6.1), rather than
  incompatible latest7.x. Exact versions and npm lockfile are recorded in deliverable files; no git commit created.
- M0 live-client acceptance remains unverified; latest M7 request explicitly permits NOT RUN.

## BLOCKERS

No code-integration blocker. Real MAX smoke requires live bot credentials, registered HTTPS
mini-app URL and access to mobile/web MAX clients. No deployment performed in M7.

## NEXT

M8 only after **«Продолжай M8»**. No M8 implementation started.

## REASONING

Recommend **High** for M8: pass identity/ownership, revocation and check-in idempotency/races.
