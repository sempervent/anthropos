# syntax=docker/dockerfile:1

ARG PYTHON_IMAGE=python:3.13-slim-bookworm
# Pin uv release; bump intentionally when upgrading (see docs/deployment.md).

FROM node:22-alpine3.20 AS frontend-build
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM ${PYTHON_IMAGE} AS python-deps
COPY --from=ghcr.io/astral-sh/uv:0.6.14 /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
COPY src ./src
RUN uv sync --frozen --no-dev

FROM ${PYTHON_IMAGE} AS runtime
ARG SOURCE_REVISION=unknown
LABEL org.opencontainers.image.title="ANTHROPOS" \
      org.opencontainers.image.description="Agent-based social simulation observatory" \
      org.opencontainers.image.source="https://github.com/sempervent/anthropos" \
      org.opencontainers.image.licenses="AGPL-3.0-only" \
      org.opencontainers.image.version="0.1.0"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    ANTHROPOS_ENV=production \
    ANTHROPOS_SOURCE_REVISION=${SOURCE_REVISION} \
    PATH="/app/.venv/bin:$PATH"

RUN groupadd --gid 10001 anthropos \
 && useradd --uid 10001 --gid 10001 --home-dir /app --no-create-home anthropos

WORKDIR /app
COPY --from=python-deps --chown=10001:10001 /app /app
COPY --from=frontend-build --chown=10001:10001 /build/frontend/dist ./frontend/dist

USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=20s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)"

ENTRYPOINT ["uvicorn", "anthropos.api.app:app", "--host", "0.0.0.0", "--port", "8000"]