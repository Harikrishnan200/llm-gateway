"""
Application entrypoint: builds the FastAPI app via a factory function.

Using a factory (rather than a module-level `app = FastAPI()`) keeps app
construction testable — tests can build isolated instances with overridden
settings/dependencies instead of importing a singleton.
"""

from fastapi import FastAPI

from app.api.metrics import router as metrics_router
from app.api.v1.analytics import router as analytics_router
from app.api.v1.auth import router as auth_router
from app.api.v1.chat import router as chat_router
from app.api.v1.health import router as health_router
from app.config.settings import get_settings
from app.middleware.correlation_id import CorrelationIdMiddleware
from app.middleware.logging import RequestLoggingMiddleware
from app.middleware.metrics import RequestMetricsMiddleware
from app.telemetry.logging import configure_logging
from app.telemetry.tracing import configure_tracing


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings)

    app = FastAPI(
        title=settings.app_name,
        debug=settings.debug,
    )

    # Middleware order matters: the last one added is outermost (Starlette
    # wraps in reverse of add order), so CorrelationId must be added last —
    # it needs to set the request's ID before Metrics/Logging run, and only
    # clear it after their post-processing has read it.
    app.add_middleware(RequestLoggingMiddleware)
    app.add_middleware(RequestMetricsMiddleware)
    app.add_middleware(CorrelationIdMiddleware)

    configure_tracing(app, settings)

    app.include_router(health_router, prefix="/api/v1")
    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(analytics_router, prefix="/api/v1")
    app.include_router(chat_router, prefix="/api/v1")
    app.include_router(metrics_router)

    return app


app = create_app()
