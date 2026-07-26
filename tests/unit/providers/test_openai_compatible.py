from unittest.mock import AsyncMock

import httpx
import openai
import pytest

from app.core.exceptions import (
    ProviderAuthenticationError,
    ProviderInvalidRequestError,
    ProviderRateLimitedError,
    ProviderTimeoutError,
    ProviderUnavailableError,
)
from app.providers.openai_compatible import OpenAICompatibleAdapter
from app.schemas.chat import ChatMessage, ChatRequest, EmbeddingRequest
from app.schemas.provider import ProviderCapability

REQUEST = ChatRequest(messages=[ChatMessage(role="user", content="hi")], model="test-model")


def make_adapter(capabilities: set[ProviderCapability] | None = None) -> OpenAICompatibleAdapter:
    client = AsyncMock()
    return OpenAICompatibleAdapter(
        name="test-provider",
        client=client,
        capabilities=capabilities or {ProviderCapability.CHAT, ProviderCapability.STREAMING},
        health_check_model="test-model",
    )


def fake_completion(content: str = "hello") -> object:
    class Usage:
        prompt_tokens = 3
        completion_tokens = 2
        total_tokens = 5

    class Message:
        pass

    class Choice:
        pass

    message = Message()
    message.content = content
    choice = Choice()
    choice.message = message
    choice.finish_reason = "stop"

    class Completion:
        id = "cmpl-1"
        model = "test-model"
        choices = [choice]
        usage = Usage()

    return Completion()


async def test_chat_translates_completion_to_chat_response() -> None:
    adapter = make_adapter()
    adapter._client.chat.completions.create = AsyncMock(return_value=fake_completion("hi there"))

    response = await adapter.chat(REQUEST)

    assert response.provider == "test-provider"
    assert response.content == "hi there"
    assert response.usage.total_tokens == 5
    assert response.finish_reason == "stop"


@pytest.mark.parametrize(
    ("raised", "expected"),
    [
        (openai.APITimeoutError(request=httpx.Request("POST", "http://x")), ProviderTimeoutError),
        (
            openai.APIConnectionError(request=httpx.Request("POST", "http://x")),
            ProviderUnavailableError,
        ),
        (
            openai.RateLimitError(
                "rate limited",
                response=httpx.Response(429, request=httpx.Request("POST", "http://x")),
                body=None,
            ),
            ProviderRateLimitedError,
        ),
        (
            openai.AuthenticationError(
                "bad key",
                response=httpx.Response(401, request=httpx.Request("POST", "http://x")),
                body=None,
            ),
            ProviderAuthenticationError,
        ),
        (
            openai.BadRequestError(
                "bad request",
                response=httpx.Response(400, request=httpx.Request("POST", "http://x")),
                body=None,
            ),
            ProviderInvalidRequestError,
        ),
    ],
)
async def test_chat_maps_sdk_errors_to_domain_exceptions(raised, expected) -> None:
    adapter = make_adapter()
    adapter._client.chat.completions.create = AsyncMock(side_effect=raised)

    with pytest.raises(expected):
        await adapter.chat(REQUEST)


async def test_embed_raises_invalid_request_when_capability_missing() -> None:
    adapter = make_adapter(capabilities={ProviderCapability.CHAT})

    with pytest.raises(ProviderInvalidRequestError):
        await adapter.embed(EmbeddingRequest(input=["x"], model="embed-model"))


async def test_health_check_reports_unhealthy_on_error() -> None:
    adapter = make_adapter()
    adapter._client.chat.completions.create = AsyncMock(
        side_effect=openai.APIConnectionError(request=httpx.Request("POST", "http://x"))
    )

    health = await adapter.health_check()

    assert health.healthy is False
    assert health.error is not None


async def test_health_check_reports_healthy_on_success() -> None:
    adapter = make_adapter()
    adapter._client.chat.completions.create = AsyncMock(return_value=fake_completion())

    health = await adapter.health_check()

    assert health.healthy is True


async def test_stream_yields_chunks_and_final_finish_reason() -> None:
    adapter = make_adapter()

    class Delta:
        def __init__(self, content: str | None) -> None:
            self.content = content

    class StreamChoice:
        def __init__(self, content: str | None, finish_reason: str | None) -> None:
            self.delta = Delta(content)
            self.finish_reason = finish_reason

    class StreamChunkObj:
        def __init__(self, content: str | None, finish_reason: str | None) -> None:
            self.choices = [StreamChoice(content, finish_reason)]

    async def fake_stream():
        yield StreamChunkObj("hel", None)
        yield StreamChunkObj("lo", None)
        yield StreamChunkObj(None, "stop")

    adapter._client.chat.completions.create = AsyncMock(return_value=fake_stream())

    chunks = [c async for c in adapter.stream(REQUEST)]

    assert [c.delta for c in chunks] == ["hel", "lo", ""]
    assert chunks[-1].finish_reason == "stop"
