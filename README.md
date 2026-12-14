# ANTHROPOS

Open-source, reproducible agent-based laboratory for studying emergent social behavior from comparatively simple individual rules.

Phase I delivers a deterministic simulation, experiment CLI, HTTP API, browser observatory, tests, and containers.

## Install

```bash
uv sync --extra dev
cd frontend && npm install
```

## Local development

Terminal A — API:

```bash
uv run uvicorn anthropos.api.app:app --reload --port 8000
```

Terminal B — frontend (proxies `/api` to port 8000):

```bash
cd frontend && npm run dev
```

Open http://127.0.0.1:5173

## Container

```bash
docker compose up --build
```

Application: http://127.0.0.1:8080

## Experiments

```bash
uv run anthropos run --scenario baseline --seed 42 --ticks 500 --output experiments/baseline-42
uv run anthropos batch --scenario scarcity --seeds 1:10 --ticks 500 --output experiments/scarcity
```

## Architecture

- **Simulation engine** (`src/anthropos/simulation/`): seeded RNG, grid world, utility-based agents, sharing/exchange/reproduction, events, metrics. Independent of HTTP and UI.
- **Experiments** (`src/anthropos/experiments/`): scenarios and JSON export.
- **API** (`src/anthropos/api/`): synchronous bounded runs.
- **Frontend** (`frontend/`): canvas world, replay, analytics.

## Reproducibility

Identical `SimulationConfig` and seed produce identical outputs within the same Python/NumPy environment. Scheduling uses seeded activation order. Playback and browser timing do not affect simulation state.

## Limitations (Phase I)

No LLM cognition, currency, governments, or institutional markets. Population cap is a computational limit. See `docs/limitations.md`.

## License

AGPL-3.0-or-later (see `LICENSE`).