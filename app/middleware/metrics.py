"""Generic HTTP-level Prometheus instrumentation, applied to every request
regardless of endpoint. Provider/token/cache metrics are recorded
separately at the point they're known (see app/api/v1/chat.py)."""

import time
from collections.abc import Awaitable, Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.metrics.prometheus import http_request_duration_seconds, http_requests_total


class RequestMetricsMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        started = time.perf_counter()
        response = await call_next(request)
        duration_seconds = time.perf_counter() - started

        path = request.url.path
        http_requests_total.labels(
            method=request.method, path=path, status_code=str(response.status_code)
        ).inc()
        http_request_duration_seconds.labels(method=request.method, path=path).observe(
            duration_seconds
        )
        return response
