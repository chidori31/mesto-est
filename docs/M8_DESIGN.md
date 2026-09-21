# M8 — pass and check-in

Scope: authorized M8, implementing existing M0 lifecycle. No M9 event management.

- Pass issued in booking/offer-accept transaction, one per booking. CSPRNG token16bytes
  (128bits hex32), code10 Crockford Base32 characters (50bits). Bounded collision retry
  using existing unique constraints. No PII in QR; payload is token only.
- Existing M7 bookings without pass: explicit owner POST issuance under session lock,
  only confirmed/current booking; GET remains read-only. This safe owner-scoped repair
  replaces a bulk backfill and never recreates revoked/used credentials.
- Valid only when booking confirmed, session OPEN/FULL and DB time<ends_at, not revoked/used.
  Early admission from publication remains M0 policy. Cancellation revokes. Used remains
  historical fact even after session cancellation, with booking/session status included.
- Check-in locks EventSession then coordinator membership FOR SHARE. Find credential in
  that session; different tenant never disclosed. Existing CheckIn returns same state200;
  new admission validates all guards, INSERT CheckIn + audit atomically. UNIQUE(pass_id)
  backup, READ COMMITTED, same order as cancellation. No capacity decrement.
- Body contains exactly one token/code and URL-selected session. Normalise manual code
  uppercase and optional single presentation hyphen; no ambiguous-letter guessing.
  Local actor limiter30/minute matches M0 single API instance boundary.
- Owner pass API no-store: reveal token/code only for VALID pass, never to coordinator
  responses/logs. UI includes event/date/time/venue/DEMO/instructions and QR/short code.
- Minimal coordinator page: explicit session UUID (or signed c_<uuidhex> route hint),
  permission-checked context, scan/manual submission. No coordinator catalog/dashboard.
- Official https://dev.max.ru/docs/webapps/bridge checked2026-09-16: openCodeReader(fileSelect)
  documented, string result; false camera only, true permits file/gallery. Feature detect,
  catch rejection/non-string/invalid payload, manual fallback always. No universal client
  compatibility inferred; real device smoke separate NOT RUN when environment unavailable.
- Tests first: issuance/atomicity/uniqueness, permissions/status, duplicate/races real PG,
  QR encode/decode, scanner failure/manual UX, full regression/typecheck/lint/build.
