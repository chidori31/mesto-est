#!/usr/bin/env bash
set -euo pipefail
docker compose up -d --wait --wait-timeout 120
address="$(docker compose port backend 8000)"
curl --fail --silent --show-error "http://${address}/health"
curl --fail --silent --show-error "http://${address}/ready"
curl --fail --silent --show-error "http://${address}/miniapp/" >/dev/null
docker compose exec -T backend python -m alembic current
docker compose exec -T backend python -m mesto_est.demo scenario
