"""
Redis client factory.

A single module-level function rather than a class: redis.asyncio.Redis is
already a thin, reusable, connection-pooled client — wrapping it in our own
class here would just be indirection with no behavior added. CacheService
(app/services/cache_service.py) is where actual caching behavior lives.
"""

from redis.asyncio import Redis

from app.config.settings import Settings


def create_redis_client(settings: Settings) -> Redis:
    return Redis.from_url(settings.redis_url, decode_responses=True)
