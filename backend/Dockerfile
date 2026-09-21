# syntax=docker/dockerfile:1
FROM node:24.18.0-alpine@sha256:a0b9bf06e4e6193cf7a0f58816cc935ff8c2a908f81e6f1a95432d679c54fbfd AS frontend
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

FROM python:3.12.12-slim-bookworm@sha256:593bd06efe90efa80dc4eee3948be7c0fde4134606dd40d8dd8dbcade98e669c AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/app/backend/src
WORKDIR /app/backend
COPY backend/requirements-runtime.lock ./
RUN pip install --no-cache-dir --only-binary=:all: --require-hashes -r requirements-runtime.lock \
    && useradd --uid 10001 --create-home app
COPY backend/alembic.ini ./
COPY backend/migrations ./migrations
COPY backend/src ./src
COPY --from=frontend /build/dist /app/frontend/dist
USER 10001
EXPOSE 8000
CMD ["python", "-m", "mesto_est"]
