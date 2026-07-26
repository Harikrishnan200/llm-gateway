from unittest.mock import AsyncMock

import anthropic
import httpx
import pytest

from app.core.exceptions import (
    ProviderAuthenticationError,
    ProviderInvalidRequestError,
    ProviderUnavailableError,
)
from app.providers.claude_adapter import ClaudeAdapter
from app.schemas.chat import ChatMessage, ChatRequest, EmbeddingRequest
from app.schemas.provider import ProviderCapability

REQUEST = ChatRequest(
    messages=[
        ChatMessage(role="system", content="be terse"),
        ChatMessage(role="user", content="hi"),
    ],
    model="claude-3-5-haiku-latest",
)


def make_adapter() -> ClaudeAdapter:
    adapter = ClaudeAdapter(api_key="test-key")
    adapter._client = AsyncMock()
    return adapter


def fake_message() -> object:
    class TextBlock:
        type = "text"
        text = "hi there"

    class Usage:
        input_tokens = 4
        output_tokens = 3

    class Message:
        id = "msg-1"
        model = "claude-3-5-haiku-latest"
        content = [TextBlock()]
        usage = Usage()
        stop_reason = "end_turn"

    return Message()


async def test_chat_splits_system_message_and_maps_response() -> None:
    adapter = make_adapter()
    adapter._client.messages.create = AsyncMock(return_value=fake_message())

    response = await adapter.chat(REQUEST)

    assert response.provider == "claude"
    assert response.content == "hi there"
    assert response.usage.total_tokens == 7

    call_kwargs = adapter._client.messages.create.call_args.kwargs
    assert call_kwargs["system"] == "be terse"
    assert all(m["role"] != "system" for m in call_kwargs["messages"])


async def test_capabilities_exclude_embeddings() -> None:
    adapter = make_adapter()
    assert ProviderCapability.EMBEDDINGS not in adapter.capabilities


async def test_embed_always_raises() -> None:
    adapter = make_adapter()

    with pytest.raises(ProviderInvalidRequestError):
        await adapter.embed(EmbeddingRequest(input=["x"], model="n/a"))


async def test_authentication_error_maps_to_domain_exception() -> None:
    adapter = make_adapter()
    adapter._client.messages.create = AsyncMock(
        side_effect=anthropic.AuthenticationError(
            "invalid x-api-key",
            response=httpx.Response(401, request=httpx.Request("POST", "http://x")),
            body=None,
        )
    )

    with pytest.raises(ProviderAuthenticationError):
        await adapter.chat(REQUEST)


async def test_health_check_reports_unhealthy_on_missing_key() -> None:
    adapter = make_adapter()
    adapter._client.messages.create = AsyncMock(
        side_effect=anthropic.APIConnectionError(request=httpx.Request("POST", "http://x"))
    )

    health = await adapter.health_check()

    assert health.healthy is False


def test_unavailable_error_is_mapped_for_connection_failures() -> None:
    from app.providers.claude_adapter import _wrap

    exc = anthropic.APIConnectionError(request=httpx.Request("POST", "http://x"))
    assert isinstance(_wrap("claude", exc), ProviderUnavailableError)
