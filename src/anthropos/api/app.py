"""FastAPI HTTP surface."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError

from anthropos import __version__
from anthropos.experiments.runner import run_experiment
from anthropos.experiments.scenarios import get_scenario, list_scenarios, resolve_config
from anthropos.models.config import APIConstraints, ExperimentRunRequest, SimulationConfig

_limits = APIConstraints()
_semaphore = asyncio.Semaphore(_limits.max_concurrent_runs)


def create_app() -> FastAPI:
    app = FastAPI(title="ANTHROPOS", version=__version__)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    @app.get("/api/v1/scenarios")
    def scenarios() -> list[dict[str, str]]:
        return [s.model_dump() for s in list_scenarios()]

    @app.get("/api/v1/scenarios/{scenario_id}/config")
    def scenario_config(scenario_id: str) -> dict[str, Any]:
        try:
            return get_scenario(scenario_id).model_dump(mode="json")
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.get("/api/v1/config/default")
    def default_config() -> dict[str, Any]:
        return SimulationConfig().model_dump(mode="json")

    @app.post("/api/v1/experiments/run")
    async def experiments_run(body: ExperimentRunRequest) -> dict[str, Any]:
        try:
            cfg = resolve_config(
                body.scenario,
                body.seed,
                body.ticks,
                body.config,
            )
            cfg = cfg.clamp_for_api(_limits)
        except (ValidationError, KeyError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

        if body.ticks is not None and body.ticks > _limits.max_ticks:
            raise HTTPException(status_code=422, detail="ticks exceeds API limit")

        async with _semaphore:
            payload = await asyncio.to_thread(
                run_experiment,
                cfg,
                body.include_events,
            )

        det = payload["deterministic"]
        if not body.include_snapshots:
            det = {**det, "snapshots": []}
        if not body.include_events:
            det = {**det, "events": []}
        payload = {**payload, "deterministic": det}
        return payload

    dist = Path(__file__).resolve().parents[3] / "frontend" / "dist"
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")

    return app


app = create_app()