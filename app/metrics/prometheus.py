"""
Prometheus metric definitions.

Defined once here as module-level singletons (the pattern prometheus_client
itself expects — Counter/Histogram register themselves with the global
default registry on creation) and imported wherever something needs to
record a measurement. HTTP-level metrics are recorded by
RequestMetricsMiddleware; provider/token/cache metrics are recorded in the
API layer (app/api/v1/chat.py) rather than inside RoutingService/
CacheService, keeping Prometheus — an Infrastructure/observability concern —
out of the Application/Domain layers.
"""

from prometheus_client import Counter, Histogram

http_requests_total = Counter(
    "http_requests_total",
    "Total HTTP requests handled",
    ["method", "path", "status_code"],
)

http_request_duration_seconds = Histogram(
    "http_request_duration_seconds",
    "HTTP request duration in seconds",
    ["method", "path"],
)

provider_requests_total = Counter(
    "provider_requests_total",
    "Total requests routed to a provider",
    ["provider", "outcome"],  # outcome: success | error
)

provider_tokens_total = Counter(
    "provider_tokens_total",
    "Total tokens consumed per provider",
    ["provider", "token_type"],  # token_type: prompt | completion
)

cache_requests_total = Counter(
    "cache_requests_total",
    "Total cache lookups for chat responses",
    ["result"],  # result: hit | miss
)
