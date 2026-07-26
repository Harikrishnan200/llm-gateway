"""
Shared FastAPI dependency wiring that doesn't belong to any single router.

The Redis client and RoutingService are process-wide singletons (cached via
lru_cache), not per-request objects like get_db's session: the Redis client
is a connection pool meant to be shared, and RoutingService holds live
per-provider health/latency state that must persist *across* requests to
mean anything — a fresh instance per request would reset every provider to
"healthy, default latency" on every single call.
"""

from functools import lru_cache

from fastapi import Depends
from redis.asyncio import Redis

from app.cache.redis_client import create_redis_client
from app.config.settings import Settings, get_settings
from app.core.circuit_breaker import CircuitBreakerRegistry
from app.policies.engine import PolicyEngine
from app.policies.least_latency import LeastLatencyPolicy
from app.providers.factory import ProviderFactory
from app.providers.registration import register_default_providers
from app.services.cache_service import CacheService
from app.services.routing_service import RoutingService


@lru_cache
def get_redis_client() -> Redis:
    return create_redis_client(get_settings())


def get_cache_service(
    redis: Redis = Depends(get_redis_client),
    settings: Settings = Depends(get_settings),
) -> CacheService:
    return CacheService(redis=redis, ttl_seconds=settings.cache_ttl_seconds)


@lru_cache
def get_routing_service() -> RoutingService:
    settings = get_settings()

    factory = ProviderFactory(settings=settings)
    register_default_providers(factory, settings)

    # Least-latency is the default policy; swapping it at runtime (admin
    # config, a later milestone) is a single PolicyEngine.set_policy() call.
    engine = PolicyEngine(LeastLatencyPolicy())

    breakers = CircuitBreakerRegistry(
        failure_threshold=settings.circuit_breaker_failure_threshold,
        reset_timeout_seconds=settings.circuit_breaker_reset_timeout_seconds,
    )
    cache = CacheService(redis=get_redis_client(), ttl_seconds=settings.cache_ttl_seconds)

    service = RoutingService(
        factory=factory,
        engine=engine,
        cache=cache,
        circuit_breakers=breakers,
        retry_max_attempts=settings.retry_max_attempts,
        retry_base_delay_seconds=settings.retry_base_delay_seconds,
        retry_max_delay_seconds=settings.retry_max_delay_seconds,
    )

    for name in factory.registered_names():
        adapter = factory.get(name)
        service.register_provider(name, adapter.capabilities)

    return service
