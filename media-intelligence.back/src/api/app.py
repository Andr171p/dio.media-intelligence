from ddf.api.logging import RequestLoggingMiddleware
from ddf.api.observability import ObservabilityConfig, configure_observability, instrument_fastapi
from fastapi import FastAPI
from starlette.types import Lifespan

from src.api import health
from src.api.exception_handlers import register_exception_handlers
from src.api.lifespan import lifespan as default_lifespan
from src.api.routers import router


def create_app(
    *,
    observability_config: ObservabilityConfig | None = None,
    lifespan: Lifespan[FastAPI] = default_lifespan,
) -> FastAPI:
    application = FastAPI(title="DIOS Media Intelligence", lifespan=lifespan)

    resolved_observability = observability_config or ObservabilityConfig()
    # noinspection PyUnresolvedReferences
    application.state.observability = configure_observability(resolved_observability)

    register_exception_handlers(application)
    application.add_middleware(RequestLoggingMiddleware)

    application.include_router(health.router)
    application.include_router(router)

    # noinspection PyUnresolvedReferences
    instrument_fastapi(application, runtime=application.state.observability)
    return application


app = create_app()

__all__ = ["app", "create_app"]
