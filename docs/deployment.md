# Deployment

## Local development

```bash
uv sync --locked --extra dev
./scripts/verify.sh
uv run anthropos run --scenario baseline --seed 42 --ticks 100 --output /tmp/anthropos-smoke
```

Frontend observatory: see `frontend/README.md` and `AGENTS.md` in the repository root.

## Container smoke

Before claiming production readiness:

```bash
./scripts/verify-container.sh
```

## Documentation site

The public documentation URL is `https://sempervent.github.io/anthropos/`. That site is not currently available; a request to the public root returns HTTP 404.

Preview the documentation locally:

```bash
uv sync --locked --extra dev
uv run mkdocs build --strict
```

The build writes static files under `site/`, including `site/index.html`. To browse the same pages in a local server:

```bash
uv run mkdocs serve
```

Open the URL printed by `mkdocs serve` (default `http://127.0.0.1:8000`).

## Cross-links

- [Verification](verification.md)
- [Security](security.md)