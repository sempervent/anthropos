"""FastAPI HTTP surface."""

from __future__ import annotations

import asyncio
import logging
import os
import uuid
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from anthropos import __version__
from anthropos.api.admission import AdmissionController, AdmissionRejected
from anthropos.api.execution import (
    ExperimentExecutionError,
    ExperimentTimeoutError,
    run_experiment_isolated,
)
from anthropos.api.limits import APIValidationError, validate_for_api
from anthropos.api.worker_errors import WorkerErrorCode
from anthropos.experiments.export import enforce_http_experiment_envelope
from anthropos.experiments.runner import source_revision
from anthropos.experiments.scenarios import get_scenario, list_scenarios, resolve_config
from anthropos.models.config import APIConstraints, ExperimentRunRequest, SimulationConfig
from anthropos.runtime_settings import configured_max_response_bytes

_log = logging.getLogger("anthropos.api")

_limits = APIConstraints(max_response_bytes=configured_max_response_bytes())
_admission = AdmissionController(_limits.max_concurrent_runs, _limits.max_queued_runs)
_IS_PRODUCTION = os.environ.get("ANTHROPOS_ENV", "").lower() == "production"


class BodySizeLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        if request.method == "POST" and request.url.path.endswith("/experiments/run"):
            cl = request.headers.get("content-length")
            if cl is not None:
                try:
                    if int(cl) > _limits.max_request_body_bytes:
                        return JSONResponse(
                            status_code=413,
                            content={"detail": "request body too large"},
                        )
                except ValueError:
                    return JSONResponse(
                        status_code=400,
                        content={"detail": "invalid Content-Length"},
                    )
        return await call_next(request)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'"
        )
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        if request.url.path.startswith("/assets/"):
            response.headers["Cache-Control"] = "public, max-age=86400"
        return response


def create_app() -> FastAPI:
    app = FastAPI(
        title="ANTHROPOS",
        version=__version__,
        docs_url=None if _IS_PRODUCTION else "/docs",
        redoc_url=None if _IS_PRODUCTION else "/redoc",
        openapi_url=None if _IS_PRODUCTION else "/openapi.json",
    )
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(BodySizeLimitMiddleware)
    if not _IS_PRODUCTION and os.environ.get("ANTHROPOS_DEV_CORS", "1") == "1":
        app.add_middleware(
            CORSMiddleware,
            allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
            allow_methods=["*"],
            allow_headers=["*"],
        )

    @app.exception_handler(ValidationError)
    async def validation_handler(_request: Request, exc: ValidationError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": exc.errors()})

    @app.get("/health")
    def health() -> dict[str, str]:
        rev = source_revision()
        return {
            "status": "ok",
            "version": __version__,
            "source_revision": rev or "unknown",
        }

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

    @app.get("/api/v1/limits")
    def api_limits() -> dict[str, Any]:
        return _limits.model_dump()

    @app.post("/api/v1/experiments/run")
    async def experiments_run(body: ExperimentRunRequest) -> dict[str, Any]:
        request_id = uuid.uuid4().hex[:12]
        try:
            cfg = resolve_config(
                body.scenario,
                body.seed,
                body.ticks,
                body.config,
            )
            validate_for_api(cfg, _limits)
        except APIValidationError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except (ValidationError, KeyError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

        try:
            await _admission.acquire()
        except AdmissionRejected as exc:
            raise HTTPException(
                status_code=503,
                detail=str(exc),
                headers={"Retry-After": "30"},
            ) from exc

        try:
            payload = await asyncio.to_thread(
                run_experiment_isolated,
                cfg,
                timeout_seconds=_limits.execution_timeout_seconds,
                include_events=body.include_events,
                include_snapshots=body.include_snapshots,
            )
        except ExperimentTimeoutError as exc:
            _log.warning(
                "experiment_timeout request_id=%s scenario=%s seed=%s",
                request_id,
                body.scenario,
                body.seed,
            )
            raise HTTPException(
                status_code=504,
                detail={
                    "error_code": "execution_timeout",
                    "message": str(exc),
                    "request_id": request_id,
                },
            ) from exc
        except ExperimentExecutionError as exc:
            failure = exc.failure
            code = failure.code.value if failure else "worker_crash"
            status = 500
            if failure and failure.code == WorkerErrorCode.EXPORT_BUDGET:
                status = 422
            elif failure and failure.code == WorkerErrorCode.CONFIG_INVALID:
                status = 422
            _log.error(
                "experiment_failed request_id=%s scenario=%s seed=%s code=%s stderr=%s",
                request_id,
                body.scenario,
                body.seed,
                code,
                (failure.stderr_tail if failure else str(exc))[:800],
            )
            raise HTTPException(
                status_code=status,
                detail={
                    "error_code": code,
                    "message": str(exc),
                    "request_id": request_id,
                },
            ) from exc
        finally:
            _admission.release()

        det = payload["deterministic"]
        det = {
            **det,
            "executed_config": cfg.model_dump(mode="json"),
        }
        if not body.include_snapshots:
            det = {**det, "snapshots": []}
        if not body.include_events:
            det = {**det, "events": []}
        envelope = {**payload, "deterministic": det}
        try:
            return enforce_http_experiment_envelope(
                envelope,
                _limits.max_response_bytes,
                snapshot_interval=cfg.run.snapshot_interval,
            )
        except ValueError as exc:
            _log.error(
                "export_budget request_id=%s scenario=%s seed=%s detail=%s",
                request_id,
                body.scenario,
                body.seed,
                exc,
            )
            raise HTTPException(
                status_code=422,
                detail={
                    "error_code": WorkerErrorCode.EXPORT_BUDGET.value,
                    "message": str(exc),
                    "request_id": request_id,
                },
            ) from exc

    dist = Path(__file__).resolve().parents[3] / "frontend" / "dist"
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")

    return app


app = create_app()