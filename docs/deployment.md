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

## GitHub Pages (project site)

The expected public URL is `https://sempervent.github.io/anthropos/` when Pages is enabled for this repository.

**Do not change Pages settings or deploy workflows without owner authorization.** To preview documentation locally:

```bash
uv run mkdocs build --strict
```

The build artifact is `site/index.html`. If the live root returns 404, inspect repository **Settings → Pages** (source branch, `/docs` vs Actions artifact) before publishing.

## Cross-links

- [Verification](verification.md)
- [Security](security.md)