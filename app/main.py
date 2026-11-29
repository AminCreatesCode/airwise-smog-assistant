"""FastAPI application factory and routes."""

import logging
from pathlib import Path
from time import perf_counter
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import RequestResponseEndpoint
from starlette.responses import Response

from app.aqi_client import fetch_hourly
from app.config import get_settings
from app.errors import CityNotFound, UpstreamError
from app.geocoding import find_place
from app.llm import make_gemini_client
from app.planner import PlannerDependencies, build_plan
from app.schemas import PlanRequest, PlanResponse
from app.security import SECURITY_HEADERS, SlidingWindowRateLimiter

PROJECT_ROOT = Path(__file__).resolve().parent.parent
STATIC_DIR = PROJECT_ROOT / "static"
logger = logging.getLogger(__name__)


class RateLimitExceeded(Exception):
    """Raised when a client exceeds the plan endpoint limit."""


def _error(code: str, message: str) -> dict[str, dict[str, str]]:
    """Build the public API error shape."""
    return {"error": {"code": code, "message": message}}


async def get_planner_dependencies(request: Request) -> PlannerDependencies:
    """Return the external dependencies configured for this application."""
    return request.app.state.planner_dependencies


async def enforce_plan_rate_limit(request: Request) -> None:
    """Apply the per-IP limiter before processing a plan request."""
    client_key = request.client.host if request.client is not None else "unknown"
    if not request.app.state.rate_limiter.allow(client_key):
        raise RateLimitExceeded


def _configure_app_state(app: FastAPI) -> None:
    settings = get_settings()
    app.state.rate_limiter = SlidingWindowRateLimiter(settings.rate_limit_per_minute)
    app.state.planner_dependencies = PlannerDependencies(
        place_finder=find_place,
        air_data_source=fetch_hourly,
        llm_client=make_gemini_client(settings),
        settings=settings,
    )


def _mount_static_files(app: FastAPI) -> None:
    STATIC_DIR.mkdir(parents=True, exist_ok=True)
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


def _register_security_middleware(app: FastAPI) -> None:
    @app.middleware("http")
    async def add_security_headers(
        request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        started = perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            logger.info(
                "request status=%d duration_ms=%.2f", 500, (perf_counter() - started) * 1000
            )
            raise
        response.headers.update(SECURITY_HEADERS)
        logger.info(
            "request status=%d duration_ms=%.2f",
            response.status_code,
            (perf_counter() - started) * 1000,
        )
        return response


def _register_domain_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, __: RequestValidationError) -> JSONResponse:
        return _error_response(422, "validation_error", "Request validation failed")

    @app.exception_handler(CityNotFound)
    async def city_not_found(_: Request, __: CityNotFound) -> JSONResponse:
        return _error_response(404, "city_not_found", "No matching city was found")

    @app.exception_handler(UpstreamError)
    async def upstream_error(_: Request, __: UpstreamError) -> JSONResponse:
        return _error_response(502, "air_data_unavailable", "Air-quality data is unavailable")

    @app.exception_handler(RateLimitExceeded)
    async def rate_limited(_: Request, __: RateLimitExceeded) -> JSONResponse:
        return _error_response(429, "rate_limited", "Too many plan requests; try again shortly")


def _register_unexpected_error_handler(app: FastAPI) -> None:
    @app.exception_handler(Exception)
    async def unexpected_error(_: Request, __: Exception) -> JSONResponse:
        logger.error("internal_error")
        return _error_response(500, "internal_error", "An unexpected error occurred")


def _register_routes(app: FastAPI) -> None:
    @app.get("/api/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/api/plan", response_model=PlanResponse)
    async def plan(
        body: PlanRequest,
        _: Annotated[None, Depends(enforce_plan_rate_limit)],
        deps: Annotated[PlannerDependencies, Depends(get_planner_dependencies)],
    ) -> PlanResponse:
        return await build_plan(body, deps)

    @app.get("/", include_in_schema=False)
    async def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")


def create_app() -> FastAPI:
    """Create and configure the AirWise application."""
    app = FastAPI(title="AirWise")
    _configure_app_state(app)
    _mount_static_files(app)
    _register_security_middleware(app)
    _register_domain_error_handlers(app)
    _register_unexpected_error_handler(app)
    _register_routes(app)
    return app


def _error_response(status_code: int, code: str, message: str) -> JSONResponse:
    """Return a JSON API error response without internal details."""
    return JSONResponse(status_code=status_code, content=_error(code, message))


app = create_app()
