# Production deployment

ANTHROPOS ships as a single hardened container serving the FastAPI API and built observatory frontend.

## Build

```bash
export SOURCE_REVISION="$(git rev-parse HEAD)"
docker buildx bake --print
docker buildx bake --load
```

Multi-platform build targets are defined in `docker-bake.hcl` (`linux-amd64`, `linux-arm64`, `release`).

Base images: `python:3.13-slim-bookworm`, `node:22-alpine3.20`, `ghcr.io/astral-sh/uv:0.6.14`. Update intentionally and re-run `./scripts/verify-container.sh`.

## Run

```bash
export SOURCE_REVISION="$(git rev-parse HEAD)"
docker compose up -d --wait
docker compose ps
docker compose logs -f anthropos
docker compose down
```

Default bind: `127.0.0.1:8080`. Override with `ANTHROPOS_BIND` and `ANTHROPOS_HOST_PORT`.

### Response budget

The server enforces a maximum serialized experiment response size. Compose sets:

`ANTHROPOS_MAX_RESPONSE_BYTES` (default `10000000`). Clients may request a smaller `run.export.max_response_bytes` but cannot exceed this ceiling. `GET /api/v1/limits` reports the active `max_response_bytes`.

## Resource limits

Compose defaults include `mem_limit: 2g`, `cpus: 2.0`, `pids_limit: 128`, read-only root filesystem, dropped capabilities, and a bounded `/tmp` tmpfs.

## Health

`GET /health` returns `status`, `version`, and `source_revision` (build metadata, not simulation content).

## CLI inside the image

```bash
docker compose exec anthropos anthropos run --scenario baseline --seed 42 --ticks 100 --output /tmp/out
```

Persistent experiment output requires an explicit writable mount.

## Threat model

See [security.md](security.md). Do not expose the unauthenticated API to the public Internet.