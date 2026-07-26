import fakeredis
import pytest

from app.schemas.chat import ChatMessage, ChatRequest, ChatResponse, Usage
from app.services.cache_service import CacheService, build_cache_key


@pytest.fixture
async def redis():
    client = fakeredis.FakeAsyncRedis(decode_responses=True)
    yield client
    await client.aclose()


@pytest.fixture
def cache(redis) -> CacheService:
    return CacheService(redis=redis, ttl_seconds=3600)


def make_request(content: str = "hello", **overrides) -> ChatRequest:
    defaults: dict = dict(
        messages=[ChatMessage(role="user", content=content)], model="test-model"
    )
    defaults.update(overrides)
    return ChatRequest(**defaults)


def make_response(provider: str = "mock") -> ChatResponse:
    return ChatResponse(
        id="1",
        provider=provider,
        model="test-model",
        content="hi",
        usage=Usage(prompt_tokens=1, completion_tokens=1, total_tokens=2),
        latency_ms=10.0,
        finish_reason="stop",
    )


async def test_miss_on_empty_cache_returns_none_and_counts_a_miss(cache: CacheService) -> None:
    result = await cache.get(make_request())

    assert result is None
    stats = await cache.get_stats()
    assert stats.misses == 1
    assert stats.hits == 0


async def test_hit_returns_cached_response_with_cached_flag_set(cache: CacheService) -> None:
    request = make_request()
    await cache.set(request, make_response())

    result = await cache.get(request)

    assert result is not None
    assert result.cached is True
    assert result.content == "hi"
    stats = await cache.get_stats()
    assert stats.hits == 1


async def test_different_prompts_produce_different_cache_keys(cache: CacheService) -> None:
    await cache.set(make_request("hello"), make_response())

    result = await cache.get(make_request("goodbye"))

    assert result is None


async def test_different_temperature_produces_different_cache_key() -> None:
    a = make_request(temperature=0.2)
    b = make_request(temperature=0.9)

    assert build_cache_key(a) != build_cache_key(b)


async def test_metadata_does_not_affect_cache_key() -> None:
    a = make_request(metadata={"required_capability": "chat"})
    b = make_request(metadata={"trace_id": "abc"})

    assert build_cache_key(a) == build_cache_key(b)


async def test_stream_flag_does_not_affect_cache_key() -> None:
    a = make_request(stream=True)
    b = make_request(stream=False)

    assert build_cache_key(a) == build_cache_key(b)
