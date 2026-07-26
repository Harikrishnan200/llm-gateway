from fastapi import FastAPI
from httpx import AsyncClient

from app.api.deps import get_routing_service
from tests.integration.test_chat_endpoint import make_test_routing_service, register_and_login


async def test_metrics_endpoint_returns_prometheus_text_format(client: AsyncClient) -> None:
    response = await client.get("/metrics")

    assert response.status_code == 200
    assert "text/plain" in response.headers["content-type"]


async def test_metrics_endpoint_is_not_authenticated(client: AsyncClient) -> None:
    # No Authorization header at all — should still succeed, unlike /chat.
    response = await client.get("/metrics")
    assert response.status_code == 200


async def test_chat_request_is_reflected_in_metrics(
    client: AsyncClient, app_instance: FastAPI
) -> None:
    app_instance.dependency_overrides[get_routing_service] = make_test_routing_service
    token = await register_and_login(client)

    await client.post(
        "/api/v1/chat",
        json={"messages": [{"role": "user", "content": "hi"}], "model": "m"},
        headers={"Authorization": f"Bearer {token}"},
    )

    metrics_response = await client.get("/metrics")
    body = metrics_response.text

    assert "http_requests_total" in body
    assert 'provider="mock-provider"' in body
    assert "provider_tokens_total" in body
