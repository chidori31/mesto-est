#!/bin/sh
set -eu
mkdir -p /tmp/m13-frontend
cp /repo/frontend/package.json /repo/frontend/package-lock.json /tmp/m13-frontend/
cp /repo/frontend/*.ts /repo/frontend/*.js /repo/frontend/tsconfig.json /repo/frontend/index.html /tmp/m13-frontend/
cp -r /repo/frontend/src /repo/frontend/browser-tests /repo/frontend/smoke /tmp/m13-frontend/
cd /tmp/m13-frontend
npm ci --no-audit --no-fund
npm run lint
npm run typecheck
npm test
npm run build
npx playwright install --with-deps chromium
npx playwright test
