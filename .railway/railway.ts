import { database, defineRailway, project, service } from "railway/iac";

// Dedicated project only. Preview with `railway config plan` before applying.
// No source repo/credentials/domain are invented; upload from repository root.
export default defineRailway((ctx) => {
  // postgres() currently defaults to major 18; keep the M14 baseline major 17.
  const db = database("postgres", "postgres", {
    image: "ghcr.io/railwayapp-templates/postgres-ssl:17@sha256:f79fd6806f02297f206ce01258f287e4f93faea2a6a2aaaffc24fe684417f0fb",
    output: "DATABASE_URL",
    defaultMountPath: "/var/lib/postgresql/data",
  });
  const runtime = {
    APP_ENV: "production",
    DEMO_MODE: "false",
    DEV_AUTH_ENABLED: "false",
    LOG_LEVEL: "INFO",
    DATABASE_URL: db.env.DATABASE_URL,
    MAX_BOT_TOKEN: ctx.shared.MAX_BOT_TOKEN,
    OFFER_TTL_SECONDS: "1200",
    DB_CONNECT_TIMEOUT_SECONDS: "3",
    DB_POOL_TIMEOUT_SECONDS: "2",
    DB_STATEMENT_TIMEOUT_MS: "5000",
    READINESS_TIMEOUT_SECONDS: "5",
  };
  const build = { builder: "DOCKERFILE" as const, dockerfilePath: "backend/Dockerfile" };
  const deploy = {
    sleepApplication: false,
    restartPolicyType: "ON_FAILURE" as const,
    restartPolicyMaxRetries: 10,
    drainingSeconds: 30,
  };

  const backend = service("backend", {
    rootDirectory: "/",
    build,
    deploy,
    replicas: 1,
    preDeploy: "python -m alembic upgrade head",
    start: "python -m mesto_est",
    healthcheck: "/ready",
    healthcheckTimeout: 120,
    env: {
      ...runtime,
      HOST: "0.0.0.0",
      PORT: "8000",
      MAX_WEBHOOK_SECRET: ctx.shared.MAX_WEBHOOK_SECRET,
      MAX_BOT_USERNAME: ctx.shared.MAX_BOT_USERNAME,
    },
  });
  const worker = service("worker", {
    rootDirectory: "/",
    build,
    deploy,
    replicas: 1,
    // Fails closed; this check does not wait for the backend migration.
    preDeploy: "python -m alembic current --check-heads",
    start: "python -m mesto_est.worker",
    env: {
      ...runtime,
      WORKER_MAX_ATTEMPTS: "8",
      WORKER_LEASE_SECONDS: "60",
      WORKER_DELIVERY_TIMEOUT_SECONDS: "20",
      WORKER_BATCH_SIZE: "20",
      WORKER_TICK_SECONDS: "1",
    },
  });

  return project("mesto-est", { resources: [db, backend, worker] });
});
