"""
Anthropic Claude adapter.

Deliberately not folded into OpenAICompatibleAdapter: Claude's API takes
`system` as a top-level parameter rather than a message with role="system",
requires `max_tokens` on every call (OpenAI-style APIs make it optional),
and has no embeddings endpoint at all — so `embed()` always raises rather
than silently degrading.
"""

import time
from collections.abc import AsyncIterator
from typing import cast

import anthropic
from anthropic.types import MessageParam

from app.core.exceptions import (
    ProviderAuthenticationError,
    ProviderError,
    ProviderInvalidRequestError,
    ProviderRateLimitedError,
    ProviderTimeoutError,
    ProviderUnavailableError,
)
from app.providers.base import ProviderPort
from app.schemas.chat import (
    ChatRequest,
    ChatResponse,
    EmbeddingRequest,
    EmbeddingResponse,
    StreamChunk,
    Usage,
)
from app.schemas.provider import ProviderCapability, ProviderHealth

DEFAULT_MAX_TOKENS = 1024


def _wrap(name: str, exc: Exception) -> ProviderError:
    if isinstance(exc, anthropic.APITimeoutError):
        return ProviderTimeoutError(name, str(exc))
    if isinstance(exc, anthropic.APIConnectionError):
        return ProviderUnavailableError(name, str(exc))
    if isinstance(exc, anthropic.RateLimitError):
        return ProviderRateLimitedError(name, str(exc))
    if isinstance(exc, anthropic.AuthenticationError):
        return ProviderAuthenticationError(name, str(exc))
    if isinstance(exc, anthropic.BadRequestError):
        return ProviderInvalidRequestError(name, str(exc))
    if isinstance(exc, anthropic.APIStatusError):
        if exc.status_code >= 500:
            return ProviderUnavailableError(name, str(exc))
        return ProviderInvalidRequestError(name, str(exc))
    return ProviderUnavailableError(name, str(exc))


def _split_system(request: ChatRequest) -> tuple[str | None, list[MessageParam]]:
    system = next((m.content for m in request.messages if m.role == "system"), None)
    messages = cast(
        list[MessageParam],
        [
            {"role": m.role, "content": m.content}
            for m in request.messages
            if m.role != "system"
        ],
    )
    return system, messages


class ClaudeAdapter(ProviderPort):
    def __init__(self, api_key: str) -> None:
        self._client = anthropic.AsyncAnthropic(api_key=api_key)

    @property
    def name(self) -> str:
        return "claude"

    @property
    def capabilities(self) -> set[ProviderCapability]:
        return {
            ProviderCapability.CHAT,
            ProviderCapability.STREAMING,
            ProviderCapability.VISION,
            ProviderCapability.FUNCTION_CALLING,
        }

    async def chat(self, request: ChatRequest) -> ChatResponse:
        system, messages = _split_system(request)
        started = time.perf_counter()
        try:
            response = await self._client.messages.create(
                model=request.model,
                system=system or anthropic.Omit(),
                messages=messages,
                max_tokens=request.max_tokens or DEFAULT_MAX_TOKENS,
                temperature=request.temperature,
            )
        except Exception as exc:
            raise _wrap(self.name, exc) from exc

        latency_ms = (time.perf_counter() - started) * 1000
        content = "".join(block.text for block in response.content if block.type == "text")

        return ChatResponse(
            id=response.id,
            provider=self.name,
            model=response.model,
            content=content,
            usage=Usage(
                prompt_tokens=response.usage.input_tokens,
                completion_tokens=response.usage.output_tokens,
                total_tokens=response.usage.input_tokens + response.usage.output_tokens,
            ),
            latency_ms=latency_ms,
            finish_reason=response.stop_reason or "stop",
        )

    async def stream(self, request: ChatRequest) -> AsyncIterator[StreamChunk]:
        system, messages = _split_system(request)
        try:
            async with self._client.messages.stream(
                model=request.model,
                system=system or anthropic.Omit(),
                messages=messages,
                max_tokens=request.max_tokens or DEFAULT_MAX_TOKENS,
                temperature=request.temperature,
            ) as stream:
                async for text in stream.text_stream:
                    yield StreamChunk(delta=text)
                final = await stream.get_final_message()
                yield StreamChunk(delta="", finish_reason=final.stop_reason or "stop")
        except Exception as exc:
            raise _wrap(self.name, exc) from exc

    async def embed(self, request: EmbeddingRequest) -> EmbeddingResponse:
        raise ProviderInvalidRequestError(self.name, "Anthropic does not provide an embeddings API")

    async def health_check(self) -> ProviderHealth:
        started = time.perf_counter()
        try:
            await self._client.messages.create(
                model="claude-3-5-haiku-latest",
                messages=[{"role": "user", "content": "ping"}],
                max_tokens=1,
            )
        except Exception as exc:
            return ProviderHealth(
                healthy=False,
                latency_ms=(time.perf_counter() - started) * 1000,
                error=str(_wrap(self.name, exc)),
            )
        return ProviderHealth(healthy=True, latency_ms=(time.perf_counter() - started) * 1000)
