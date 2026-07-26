from unittest.mock import AsyncMock, MagicMock

import pytest
from google.genai import errors as genai_errors

from app.core.exceptions import ProviderInvalidRequestError, ProviderUnavailableError
from app.providers.gemini_adapter import GeminiAdapter
from app.schemas.chat import ChatMessage, ChatRequest, EmbeddingRequest

REQUEST = ChatRequest(
    messages=[
        ChatMessage(role="system", content="be terse"),
        ChatMessage(role="user", content="hi"),
    ],
    model="gemini-2.0-flash",
)


def make_adapter() -> GeminiAdapter:
    adapter = GeminiAdapter(api_key="test-key")
    adapter._client = MagicMock()
    adapter._client.aio = MagicMock()
    return adapter


def fake_response(text: str = "hi there") -> object:
    class Usage:
        prompt_token_count = 3
        candidates_token_count = 2
        total_token_count = 5

    class FinishReason:
        name = "STOP"

    class Candidate:
        finish_reason = FinishReason()

    class Response:
        pass

    response = Response()
    response.text = text
    response.usage_metadata = Usage()
    response.candidates = [Candidate()]
    return response


async def test_chat_maps_response_to_chat_response() -> None:
    adapter = make_adapter()
    adapter._client.aio.models.generate_content = AsyncMock(return_value=fake_response())

    response = await adapter.chat(REQUEST)

    assert response.provider == "gemini"
    assert response.content == "hi there"
    assert response.usage.total_tokens == 5
    assert response.finish_reason == "STOP"


async def test_chat_passes_system_instruction_separately() -> None:
    adapter = make_adapter()
    adapter._client.aio.models.generate_content = AsyncMock(return_value=fake_response())

    await adapter.chat(REQUEST)

    call_kwargs = adapter._client.aio.models.generate_content.call_args.kwargs
    assert call_kwargs["config"].system_instruction == "be terse"
    assert len(call_kwargs["contents"]) == 1  # system message excluded


async def test_client_error_maps_to_invalid_request() -> None:
    adapter = make_adapter()
    error = genai_errors.ClientError(code=400, response_json={"error": {"message": "bad"}})
    adapter._client.aio.models.generate_content = AsyncMock(side_effect=error)

    with pytest.raises(ProviderInvalidRequestError):
        await adapter.chat(REQUEST)


async def test_server_error_maps_to_unavailable() -> None:
    adapter = make_adapter()
    error = genai_errors.ServerError(code=503, response_json={"error": {"message": "down"}})
    adapter._client.aio.models.generate_content = AsyncMock(side_effect=error)

    with pytest.raises(ProviderUnavailableError):
        await adapter.chat(REQUEST)


async def test_embed_returns_one_vector_per_input() -> None:
    adapter = make_adapter()

    class Embedding:
        def __init__(self, values: list[float]) -> None:
            self.values = values

    class EmbedResult:
        embeddings = [Embedding([0.1, 0.2]), Embedding([0.3, 0.4])]

    adapter._client.aio.models.embed_content = AsyncMock(return_value=EmbedResult())

    response = await adapter.embed(EmbeddingRequest(input=["a", "b"], model="text-embedding-004"))

    assert len(response.embeddings) == 2


async def test_health_check_reports_unhealthy_on_error() -> None:
    adapter = make_adapter()
    error = genai_errors.ClientError(code=401, response_json={"error": {"message": "bad key"}})
    adapter._client.aio.models.generate_content = AsyncMock(side_effect=error)

    health = await adapter.health_check()

    assert health.healthy is False
