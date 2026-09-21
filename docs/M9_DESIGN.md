# M9 — coordinator workflow

Existing OrganizerMembership(role=COORDINATOR, active, organization_id) remains the only
role authority. No public role assignment. Each request checks current membership on backend.
Organization selector contains only authorized memberships; no global administrator role.

Minimal list/detail/create draft/publish/cancel, aggregate statistics, paginated participant
overview with anonymous per-entry labels/status/check-in only. No MAX IDs, names, phones,
pass tokens or codes. Reuse M8 check-in and M3 cancel logic, never copy domain rules.

Create uses caller-generated immutable session UUID to make retries idempotent. Body excludes
organization/status/demo flags. Organization comes from authorized path; venue must belong
to it. INSERT ON CONFLICT(id) DO NOTHING plus immutable payload comparison handles create
collision safely; existing sessions are never modified by create. New create locks membership,
validates venue/time/capacity and records audit in one transaction.
Publication locks session then membership, allows only future DRAFT→OPEN. Cancellation uses
existing ParticipationService and explicit UI confirmation, stable command key.

Counts read in one SQL snapshot through correlated aggregates; ACTIVE offers include expired
reservations until M6 processes them. Waitlisted means WAITING+OFFERED. Accepted/expired offer
and check-in totals are actual persisted facts, not pilot estimates. No capacity edits or ERP.

Local trusted CLI may grant/revoke existing organization membership with explicit MAX ID,
for operational bootstrap only. No role inferred from initData metadata or client flags.
Tests: ordinary/foreign/revoked access, forged organization/venue, create retry, publishing,
cancel dependent states, counts/PII, frontend confirmation and M8 reuse, full regression.

Review fixes: a membership operator must not update MaxUser's unique key before membership:
that reverses the audit FK lock order. Insert-if-absent then membership upsert/update avoids
that cycle. A real PostgreSQL deadlock was reproduced before this correction.
Unknown create results retain the payload/UUID; in-app navigation/refresh is blocked until
retry resolves the outcome. Distinct organization/data loading prevents premature form mounts.
