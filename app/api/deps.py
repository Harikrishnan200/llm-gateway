"""Shared FastAPI dependency wiring that doesn't belong to any single router.
The Redis client is a connection pool — safe and intended to be shared
across requests, unlike the DB session — so it's cached as a singleton
rather than created per-request like get_db."""

from functools import lru_cache

from fastapi import Depends
from redis.asyncio import Redis

from app.cache.redis_client import create_redis_client
from app.config.settings import Settings, get_settings
from app.services.cache_service import CacheService


@lru_cache
def get_redis_client() -> Redis:
    return create_redis_client(get_settings())


def get_cache_service(
    redis: Redis = Depends(get_redis_client),
    settings: Settings = Depends(get_settings),
) -> CacheService:
    return CacheService(redis=redis, ttl_seconds=settings.cache_ttl_seconds)
