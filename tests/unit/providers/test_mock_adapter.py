import pytest

from app.core.exceptions import ProviderTimeoutError, ProviderUnavailableError
from app.providers.mock_adapter import MockProviderAdapter, slow_failing_mock, unavailable_mock
from app.schemas.chat import ChatMessage, ChatRequest, EmbeddingRequest
from app.schemas.provider import ProviderCapability


@pytest.fixture
def adapter() -> MockProviderAdapter:
    return MockProviderAdapter(name="mock-test")


@pytest.fixture
def chat_request() -> ChatRequest:
    return ChatRequest(
        messages=[ChatMessage(role="user", content="hello there")],
        model="mock-model",
    )


async def test_chat_returns_provider_tagged_response(adapter, chat_request) -> None:
    response = await adapter.chat(chat_request)

    assert response.provider == "mock-test"
    assert response.model == "mock-model"
    assert "hello there" in response.content
    assert response.usage.total_tokens == (
        response.usage.prompt_tokens + response.usage.completion_tokens
    )


async def test_stream_yields_chunks_ending_in_stop(adapter, chat_request) -> None:
    chunks = [chunk async for chunk in adapter.stream(chat_request)]

    assert len(chunks) > 1
    assert chunks[-1].finish_reason == "stop"
    assert all(isinstance(c.delta, str) for c in chunks)


async def test_embed_returns_one_vector_per_input(adapter) -> None:
    request = EmbeddingRequest(input=["a", "bb", "ccc"], model="mock-embed")
    response = await adapter.embed(request)

    assert len(response.embeddings) == 3
    assert response.provider == "mock-test"


async def test_health_check_reports_healthy_by_default(adapter) -> None:
    health = await adapter.health_check()

    assert health.healthy is True
    assert health.error is None


async def test_capabilities_include_chat_streaming_embeddings(adapter) -> None:
    assert adapter.capabilities == {
        ProviderCapability.CHAT,
        ProviderCapability.STREAMING,
        ProviderCapability.EMBEDDINGS,
    }


async def test_slow_failing_mock_raises_timeout_on_chat(chat_request) -> None:
    broken = slow_failing_mock()

    with pytest.raises(ProviderTimeoutError):
        await broken.chat(chat_request)


async def test_unavailable_mock_health_check_reports_unhealthy() -> None:
    broken = unavailable_mock()

    health = await broken.health_check()

    assert health.healthy is False
    assert health.error is not None


async def test_unavailable_mock_raises_on_embed() -> None:
    broken = unavailable_mock()

    with pytest.raises(ProviderUnavailableError):
        await broken.embed(EmbeddingRequest(input=["x"], model="mock-embed"))
