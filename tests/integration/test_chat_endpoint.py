"""
/chat exercised through the full HTTP stack (auth -> routing -> provider),
with the provider layer swapped for MockProviderAdapter via dependency
override — this keeps the test fast/deterministic and independent of real
API keys, while everything above ProviderPort (auth, routing, caching,
retry/circuit-breaker composition) runs unmodified.
"""

from fastapi import FastAPI
from httpx import AsyncClient

from app.api.deps import get_routing_service
from app.config.settings import Settings
from app.core.circuit_breaker import CircuitBreakerRegistry
from app.policies.engine import PolicyEngine
from app.policies.least_latency import LeastLatencyPolicy
from app.providers.factory import ProviderFactory
from app.providers.mock_adapter import MockProviderAdapter, unavailable_mock
from app.schemas.provider import ProviderCapability
from app.services.routing_service import RoutingService


def make_test_routing_service(*, provider_name: str = "mock-provider") -> RoutingService:
    factory = ProviderFactory(settings=Settings())
    factory.register(provider_name, lambda s: MockProviderAdapter(name=provider_name))
    engine = PolicyEngine(LeastLatencyPolicy())
    service = RoutingService(
        factory=factory,
        engine=engine,
        retry_max_attempts=1,
        circuit_breakers=CircuitBreakerRegistry(),
    )
    service.register_provider(provider_name, {ProviderCapability.CHAT})
    return service


async def register_and_login(client: AsyncClient) -> str:
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "chatter@acme.com",
            "password": "hunter2-hunter2",
            "organization_name": "Chat Co",
        },
    )
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": "chatter@acme.com", "password": "hunter2-hunter2"},
    )
    return login.json()["access_token"]


async def test_chat_requires_authentication(client: AsyncClient, app_instance: FastAPI) -> None:
    app_instance.dependency_overrides[get_routing_service] = make_test_routing_service

    response = await client.post(
        "/api/v1/chat", json={"messages": [{"role": "user", "content": "hi"}], "model": "m"}
    )

    assert response.status_code == 401


async def test_chat_returns_provider_response_for_authenticated_user(
    client: AsyncClient, app_instance: FastAPI
) -> None:
    app_instance.dependency_overrides[get_routing_service] = make_test_routing_service
    token = await register_and_login(client)

    response = await client.post(
        "/api/v1/chat",
        json={"messages": [{"role": "user", "content": "hello there"}], "model": "m"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["provider"] == "mock-provider"
    assert "hello there" in body["content"]
    assert body["cached"] is False


async def test_chat_returns_503_when_no_provider_available(
    client: AsyncClient, app_instance: FastAPI
) -> None:
    def broken_routing_service() -> RoutingService:
        factory = ProviderFactory(settings=Settings())
        factory.register("broken", lambda s: unavailable_mock("broken"))
        engine = PolicyEngine(LeastLatencyPolicy())
        service = RoutingService(
            factory=factory, engine=engine, retry_max_attempts=1,
            circuit_breakers=CircuitBreakerRegistry(),
        )
        service.register_provider("broken", {ProviderCapability.CHAT})
        return service

    app_instance.dependency_overrides[get_routing_service] = broken_routing_service
    token = await register_and_login(client)

    response = await client.post(
        "/api/v1/chat",
        json={"messages": [{"role": "user", "content": "hi"}], "model": "m"},
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 503


async def test_chat_authenticates_via_api_key_too(
    client: AsyncClient, app_instance: FastAPI
) -> None:
    app_instance.dependency_overrides[get_routing_service] = make_test_routing_service
    token = await register_and_login(client)

    key_response = await client.post(
        "/api/v1/auth/api-keys",
        json={"name": "chat-key"},
        headers={"Authorization": f"Bearer {token}"},
    )
    api_key = key_response.json()["api_key"]

    response = await client.post(
        "/api/v1/chat",
        json={"messages": [{"role": "user", "content": "hi"}], "model": "m"},
        headers={"X-API-Key": api_key},
    )

    assert response.status_code == 200
