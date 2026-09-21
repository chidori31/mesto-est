# Railway M16 configuration

**Prepared offline; no provider plan/apply/deployment has run.** Follow
[LIVE_DEPLOYMENT_PLAN.md](../LIVE_DEPLOYMENT_PLAN.md) before using this file.

The pinned official `railway@3.11.0` SDK exposes the TypeScript IaC API.
The provider CLI is a separate tool (minimum 5.42.1 for this SDK).
These dependencies are configuration tooling only; they are not part of the
frontend bundle or application Docker build.

From repository root:

```sh
npm --prefix .railway ci --ignore-scripts
npm --prefix .railway run check
```

Use a new dedicated project with private shared variables `MAX_BOT_TOKEN`,
`MAX_WEBHOOK_SECRET`, and public `MAX_BOT_USERNAME` already set. The IaC stores
references only. `postgres` provisioning supplies the private database URL.
The SDK's default postgres helper selects major 18; this config instead uses
its database resource with the official PostgreSQL 17 image pinned by digest.
Review actual server version, persistent storage and backup policy after apply.

After account access, target linking and any required spending approval:

```sh
railway config plan
railway config apply
railway up --service backend
# Wait for migration success and actual public /ready = 200.
railway up --service worker
```

Never apply to an unrelated environment: omitted resources can become deletion
proposals. Do not use `--show-values` or `config pull --include-variables`.
There is no Git source or assigned public domain in the configuration. Upload
the repository root; keep rootDirectory `/`. Assign a generated HTTPS domain
only to backend (target port 8000), then attach `/miniapp/` to the real bot.

The backend is the single migration writer. Worker predeploy is a read-only
head check, not a dependency waiter. Always sequence the first deployments.
Worker has no HTTP healthcheck. Both services use the same source image content.

If actual runtime TLS requires `MAX_CA_BUNDLE`, first provide an official
verified PEM file inside the runtime and then add the path to the intended
service configuration. An environment string does not install a certificate;
predeploy filesystem changes do not carry over. No TLS bypass is permitted.

Sources: [IaC workflow](https://docs.railway.com/infrastructure-as-code),
[IaC reference](https://docs.railway.com/infrastructure-as-code/reference),
[SDK source](https://github.com/railwayapp/railway-ts-sdk),
[predeploy](https://docs.railway.com/deployments/pre-deploy-command).
