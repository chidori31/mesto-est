# M11: local reproducibility

Approved scope: M11 only. One multi-stage image builds React and runs FastAPI or the
existing worker. PostgreSQL has a persistent volume. Startup order is PostgreSQL
healthy → Alembic completed → demo seed completed → backend / worker.
Compose `service_healthy` and `service_completed_successfully` follow
[official startup ordering](https://docs.docker.com/compose/how-tos/startup-order/).

The default stack is an isolated offline DEMO. No real MAX token, no authentication
bypass, no fake successful delivery. Worker processes expiration; MAX delivery stays
pending. The built mini-app requires MAX authentication. A CLI exercises the existing
domain services locally, including pass and check-in.

Seed is idempotent and never resets progress on restart. Reset requires explicit demo
organization UUID, DEMO_MODE and development configuration. It preserves history,
cancels old sessions, revokes passes, suppresses old unsent domain notifications,
and creates a new run. A PostgreSQL advisory transaction lock serializes administrative
seed/reset; session locks retain the existing order. No DELETE/TRUNCATE is used.
Synthetic identities cannot be used with a real bot token. Production rejects DEMO_MODE.

Verification: failing tests first for seed/reset guards and isolation; real PostgreSQL
tests; clean Docker build timed separately from base image pulls; start, schema, seed,
scenario, restart, persistence, reset, stop and second start. No CI/deployment (M12+).
