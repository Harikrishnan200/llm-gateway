import pytest

from app.config.settings import Settings
from app.core.exceptions import NoProviderAvailableError
from app.policies.engine import PolicyEngine
from app.policies.least_latency import LeastLatencyPolicy
from app.providers.factory import ProviderFactory
from app.providers.mock_adapter import MockProviderAdapter, unavailable_mock
from app.schemas.chat import ChatMessage, ChatRequest
from app.schemas.provider import ProviderCapability

REQUEST = ChatRequest(messages=[ChatMessage(role="user", content="hi")], model="m")


def make_routing_service() -> tuple:
    from app.services.routing_service import RoutingService

    factory = ProviderFactory(settings=Settings())
    engine = PolicyEngine(LeastLatencyPolicy())
    service = RoutingService(factory=factory, engine=engine)
    return service, factory


async def test_routes_to_the_only_healthy_registered_provider() -> None:
    service, factory = make_routing_service()
    factory.register("good", lambda s: MockProviderAdapter(name="good", latency_ms=20.0))
    service.register_provider("good", {ProviderCapability.CHAT}, initial_latency_ms=20.0)

    response = await service.route(REQUEST)

    assert response.provider == "good"


async def test_falls_back_to_next_provider_on_retryable_failure() -> None:
    service, factory = make_routing_service()

    factory.register("broken", lambda s: unavailable_mock("broken"))
    service.register_provider("broken", {ProviderCapability.CHAT}, initial_latency_ms=1.0)

    factory.register("healthy", lambda s: MockProviderAdapter(name="healthy", latency_ms=50.0))
    service.register_provider("healthy", {ProviderCapability.CHAT}, initial_latency_ms=50.0)

    # "broken" has lower initial latency so LeastLatencyPolicy tries it first;
    # it should fail over to "healthy" rather than raising.
    response = await service.route(REQUEST)

    assert response.provider == "healthy"


async def test_raises_when_every_provider_fails() -> None:
    service, factory = make_routing_service()

    factory.register("broken-a", lambda s: unavailable_mock("broken-a"))
    service.register_provider("broken-a", {ProviderCapability.CHAT})

    factory.register("broken-b", lambda s: unavailable_mock("broken-b"))
    service.register_provider("broken-b", {ProviderCapability.CHAT})

    with pytest.raises(NoProviderAvailableError):
        await service.route(REQUEST)


async def test_updates_latency_stats_after_successful_call() -> None:
    service, factory = make_routing_service()
    factory.register("good", lambda s: MockProviderAdapter(name="good", latency_ms=77.0))
    service.register_provider("good", {ProviderCapability.CHAT}, initial_latency_ms=999.0)

    await service.route(REQUEST)

    assert service._candidates["good"].avg_latency_ms == 77.0


async def test_second_identical_request_is_served_from_cache_without_calling_provider() -> None:
    import fakeredis

    from app.services.cache_service import CacheService

    factory = ProviderFactory(settings=Settings())
    engine = PolicyEngine(LeastLatencyPolicy())
    redis = fakeredis.FakeAsyncRedis(decode_responses=True)
    cache = CacheService(redis=redis, ttl_seconds=3600)

    from app.services.routing_service import RoutingService

    service = RoutingService(factory=factory, engine=engine, cache=cache)

    call_count = 0

    def counting_builder(s):
        nonlocal call_count

        class CountingMock(MockProviderAdapter):
            async def chat(self, request):
                nonlocal call_count
                call_count += 1
                return await super().chat(request)

        return CountingMock(name="good", latency_ms=20.0)

    factory.register("good", counting_builder)
    service.register_provider("good", {ProviderCapability.CHAT}, initial_latency_ms=20.0)

    first = await service.route(REQUEST)
    second = await service.route(REQUEST)

    assert call_count == 1
    assert first.cached is False
    assert second.cached is True
    await redis.aclose()
