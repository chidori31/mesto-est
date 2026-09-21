# Own VPS operations — M16

Current host: `147.45.216.95`. Results and external blockers: [VPS_LIVE_DEPLOYMENT_REPORT.md](../../VPS_LIVE_DEPLOYMENT_REPORT.md). These commands operate only `mesto-est-vps`; do not run `docker system prune`, remove volumes, or restart Docker for ordinary application maintenance. Amnezia UDP 300 and x-ui 20530 belong to existing services.

Hosting and HTTPS belong to the user's team and are already deployed. The user supplies the mini-app URL through the organizers' form; the organizers attach it to the issued bot `t728_hakaton_max_bot`. The URL was already shared by message, but form submission and attachment are not confirmed. No organizer hosting/API, Railway account, or second bot is required.

**Before-connection verification PASS, 2026-09-19:** external probe at **18:24:59 UTC** confirmed trusted HTTPS, production HTML/JS/CSS, health/ready 200, OpenAPI parity, anonymous API 401 and unsigned webhook 403; [URL evidence](../../docs/submission/evidence/m16-vps-submission-url.json). Runtime probe at **18:26:45–49 UTC** confirmed healthy PostgreSQL/backend, full worker, migration 0003_worker, valid bot identity and exactly one unchanged subscription. B remains CONFIRMED with no check-in; Amnezia UDP 300/restart count 0 and x-ui TCP 20530 are preserved; [runtime evidence](../../docs/submission/evidence/m16-vps-before-connection.json). Real mini-app execution after attachment remains NOT VERIFIED.

## Layout and secrets

| Path / variable | Purpose |
|---|---|
| `/opt/mesto-est/source` | Public source/config checkout; cwd for Compose |
| `/etc/mesto-est/application.env` | Private backend/worker settings, mode 600, directory 700 |
| `DATABASE_URL` | PostgreSQL asyncpg DSN; hostname `postgres`, DB `mesto_live`, user `mesto`; secret password matches postgres.env |
| `MAX_BOT_TOKEN`, `MAX_WEBHOOK_SECRET` | Server secrets only; webhook secret matches registered subscription |
| `MAX_BOT_USERNAME` | `t728_hakaton_max_bot` |
| `/etc/mesto-est/postgres.env` | `POSTGRES_USER=mesto`, `POSTGRES_DB=mesto_live`, secret `POSTGRES_PASSWORD` |
| `APP_ENV`, `DEV_AUTH_ENABLED`, `DEMO_MODE` | Compose forces `production`, `false`, `false` |
| `MAX_CA_BUNDLE` | Compose mounts public CA file at `/run/certs/max-russian-trusted-ca.pem` |
| `/etc/letsencrypt/live/mesto-est-ip/` | Public fullchain and private key; never copy private key into source/archive |
| `mesto-est-vps_postgres-data` | Persistent data volume; no public PostgreSQL port |

Other settings retain validated defaults in [settings.py](../../backend/src/mesto_est/settings.py): offer TTL 1200 seconds, worker attempts 8, lease 60s, timeout 20s, tick 1s. Do not put secrets in `VITE_*`, YAML, command arguments, screenshots or pasted logs. Changing POSTGRES_PASSWORD in an existing volume's env alone does not rotate its DB role password.

## Normal start / status / stop

```sh
cd /opt/mesto-est/source
docker compose -f compose.vps.yaml config --quiet
docker compose -f compose.vps.yaml up -d --no-build
docker compose -f compose.vps.yaml ps --all
curl --fail --silent --show-error https://147.45.216.95/health
curl --fail --silent --show-error https://147.45.216.95/ready
```

Compose waits for PostgreSQL health, then successful `alembic upgrade head`, then backend health before full worker. After an intentional project stop, `up` re-establishes these gates. `docker compose restart` does not apply changed environment; after secret/config change use `up -d --force-recreate backend worker` and verify both (run from this directory with `-f compose.vps.yaml`).

```sh
# Stops only this project; preserves the data volume and host nginx/VPN.
docker compose -f compose.vps.yaml stop
# Re-start with readiness/migration gates.
docker compose -f compose.vps.yaml up -d --no-build
```

No `down -v`. While backend is stopped public requests receive proxy errors; schedule maintenance before judging. PostgreSQL image is digest-pinned in Compose. Current app image is `mesto-est-vps:m16`; retain it for rollback before any future rebuild.

## Reviewed source rebuild

```sh
cd /opt/mesto-est/source
DOCKER_BUILDKIT=0 docker build --file backend/Dockerfile --tag mesto-est-vps:m16 .
docker compose -f compose.vps.yaml up -d --no-build
```

This exact build passed in 159 seconds on the VPS. It includes frontend build and installs pinned application dependencies. Do not rebuild just to synchronize Markdown documentation; public docs do not change the runtime image. Application rollback and DB schema compatibility must be reviewed together before a future code/migration deployment.

## Certificate operations

nginx serves HTTP-01 from `/var/lib/mesto-est/acme` on 80 and proxies HTTPS 443 to loopback 8088. [nginx-http.conf](nginx-http.conf) is the initial issuance config; [nginx-https.conf](nginx-https.conf) is current. Config path `/etc/nginx/sites-available/mesto-est`, enabled by symlink. Do not overwrite other sites on a different host without its audit.

```sh
/opt/mesto-est-certbot/bin/certbot renew --cert-name mesto-est-ip --dry-run --run-deploy-hooks --no-random-sleep-on-renew
systemctl list-timers mesto-est-cert-renew.timer --no-pager
systemctl show mesto-est-cert-renew.service -p Result -p ExecMainStatus
openssl x509 -in /etc/letsencrypt/live/mesto-est-ip/cert.pem -noout -issuer -dates -ext subjectAltName
nginx -t
```

The checked-in service/timer and deploy hook are installed under `/etc/systemd/system/` and `/etc/letsencrypt/renewal-hooks/deploy/20-mesto-est-nginx`. Every four hours Certbot 5.8.0 checks renewal, then validates/reloads nginx only when a renewed certificate is deployed. Current IP certificates are short-lived; keep port 80 reachable. Do not force production reissuance repeatedly; use staging/dry-run for diagnostics. No external expiry notification service is configured.

## Backup / demo

Before a controlled fixture change, a **private** backup can be taken on the server:

```sh
install -d -m 700 /root/mesto-est-vps-backups
umask 077
docker compose -f compose.vps.yaml exec -T --interactive=false postgres \
  pg_dump -U mesto -d mesto_live > "/root/mesto-est-vps-backups/mesto-live-$(date -u +%Y%m%dT%H%M%SZ).sql"
```

Backups contain personal/business data; do not add them to submission. Actual restart/persistence was checked; off-host backup and full restore drill were not performed. No automated destructive reset is enabled in production. `python -m mesto_est.demo reset` belongs only to isolated offline demo; never bypass its MAX/production guard. Live fixtures must stay in the marked DEMO organization with actual MAX identities, and be prepared before a timed scenario.

## Diagnostics

- `/health` good, `/ready` bad: inspect PostgreSQL health/migration exit and bounded service logs privately; never paste raw configuration.
- Bot quiet: inspect aggregate inbox/outbox states and worker health; verify registered subscription with secret-safe tooling. Do not create duplicate webhook/long-poll consumers.
- Browser shows MAX launch requirement: opening the external URL is not equivalent to signed MAX initData. Follow the [organizer form handoff](../../docs/MAX_BOT_OWNER_ACTION.md); organizers attach the issued bot, then real users test the standard MAX Bridge in mobile/web. Do not require the user to change MAX Business settings or enable DEV auth.
- TLS renewal failure: check timer result, port 80/ACME route and Certbot private logs; preserve SSH/VPN rules.
- Recovery of the owner's pre-existing port-443 service is documented in a private operator runbook, excluded from the public repository. Coordinate with the owner before changing port ownership; two services cannot bind the same `IP:443`.

One mini-app URL for the organizers' form: **[https://147.45.216.95/miniapp/](https://147.45.216.95/miniapp/)**. The user confirms form submission; organizers confirm attachment; existing real A/B/coordinator users then verify signed initData, pass UI/check-in and mobile/web using [the before/after checklist](../../docs/LIVE_MAX_VERIFICATION.md). Preserve the current live booking B and use separate sessions for new full runs. Keep Amnezia UDP 300 and x-ui TCP 20530 unchanged.

**DATA-API SCHEMA STATUS: CONFIRMED FROM ORGANIZER REFERENCE** — [example-data-api](https://gitverse.ru/stasnorman/example-data-api), version 1.0. [Structural/local HTTP validation passed](../../docs/submission/DATA_API_VERIFICATION.md); live authenticated DATA-API and full mini-app E2E remain **NOT VERIFIED**. Standard MAX Bot API/Bridge are used; this documentation change performs no form submission, outbound message or server action.
