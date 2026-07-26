"""
CacheService: caches chat responses for identical prompts.

The cache key is derived only from the fields that determine the output
(model, messages, temperature, max_tokens) — not `stream` or `metadata`,
since routing hints in metadata don't change what a correct cached answer
looks like. Streaming requests never consult the cache at all (there's no
meaningful way to "replay" a cached response as a stream here), so this
only sits in front of RoutingService.route(), not .stream().

Hit/miss counters live in Redis (INCR on two dedicated keys) rather than
in-process, so they reflect real totals across however many gateway
instances are running, and survive a process restart.
"""

import hashlib
import json

from redis.asyncio import Redis

from app.schemas.cache import CacheStats
from app.schemas.chat import ChatRequest, ChatResponse

_KEY_PREFIX = "chat_cache:"
_HITS_KEY = "chat_cache:stats:hits"
_MISSES_KEY = "chat_cache:stats:misses"


def build_cache_key(request: ChatRequest) -> str:
    payload = {
        "model": request.model,
        "messages": [{"role": m.role, "content": m.content} for m in request.messages],
        "temperature": request.temperature,
        "max_tokens": request.max_tokens,
    }
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()
    return f"{_KEY_PREFIX}{digest}"


class CacheService:
    def __init__(self, redis: Redis, ttl_seconds: int) -> None:
        self._redis = redis
        self._ttl_seconds = ttl_seconds

    async def get(self, request: ChatRequest) -> ChatResponse | None:
        raw = await self._redis.get(build_cache_key(request))
        if raw is None:
            await self._redis.incr(_MISSES_KEY)
            return None

        await self._redis.incr(_HITS_KEY)
        response = ChatResponse.model_validate_json(raw)
        return response.model_copy(update={"cached": True})

    async def set(self, request: ChatRequest, response: ChatResponse) -> None:
        await self._redis.set(
            build_cache_key(request), response.model_dump_json(), ex=self._ttl_seconds
        )

    async def get_stats(self) -> CacheStats:
        hits, misses = await self._redis.mget(_HITS_KEY, _MISSES_KEY)
        return CacheStats(hits=int(hits or 0), misses=int(misses or 0))
