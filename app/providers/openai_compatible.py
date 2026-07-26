"""
Shared adapter for any provider that speaks the OpenAI Chat Completions
wire format: Groq, OpenRouter, and Ollama (all official OpenAI-compatible
endpoints, just with a different `base_url` and auth requirement). Writing
the translation logic once here — rather than three near-identical adapter
files — is a case where sharing is correct, not premature: the three
providers are genuinely the same protocol, not just superficially similar.

Anthropic and Gemini do NOT fit this shape (different message format,
different response envelope, different SDK) and get their own adapters.
"""

import time
from collections.abc import AsyncIterator
from typing import cast

import openai
from openai.types.chat import ChatCompletionChunk, ChatCompletionMessageParam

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


def _wrap(name: str, exc: Exception) -> ProviderError:
    if isinstance(exc, openai.APITimeoutError):
        return ProviderTimeoutError(name, str(exc))
    if isinstance(exc, openai.APIConnectionError):
        return ProviderUnavailableError(name, str(exc))
    if isinstance(exc, openai.RateLimitError):
        return ProviderRateLimitedError(name, str(exc))
    if isinstance(exc, openai.AuthenticationError):
        return ProviderAuthenticationError(name, str(exc))
    if isinstance(exc, openai.BadRequestError):
        return ProviderInvalidRequestError(name, str(exc))
    if isinstance(exc, openai.APIStatusError):
        if exc.status_code >= 500:
            return ProviderUnavailableError(name, str(exc))
        return ProviderInvalidRequestError(name, str(exc))
    return ProviderUnavailableError(name, str(exc))


class OpenAICompatibleAdapter(ProviderPort):
    def __init__(
        self,
        name: str,
        client: openai.AsyncOpenAI,
        capabilities: set[ProviderCapability],
        health_check_model: str,
    ) -> None:
        self._name = name
        self._client = client
        self._capabilities = capabilities
        # A cheap, known-good model used only for the health probe, since a
        # generic health check has no ChatRequest/model to test against.
        self._health_check_model = health_check_model

    @property
    def name(self) -> str:
        return self._name

    @property
    def capabilities(self) -> set[ProviderCapability]:
        return self._capabilities

    async def chat(self, request: ChatRequest) -> ChatResponse:
        started = time.perf_counter()
        try:
            completion = await self._client.chat.completions.create(
                model=request.model,
                messages=cast(
                    list[ChatCompletionMessageParam],
                    [{"role": m.role, "content": m.content} for m in request.messages],
                ),
                temperature=request.temperature,
                max_tokens=request.max_tokens,
            )
        except Exception as exc:
            raise _wrap(self._name, exc) from exc

        latency_ms = (time.perf_counter() - started) * 1000
        choice = completion.choices[0]
        usage = completion.usage

        return ChatResponse(
            id=completion.id,
            provider=self._name,
            model=completion.model,
            content=choice.message.content or "",
            usage=Usage(
                prompt_tokens=usage.prompt_tokens if usage else 0,
                completion_tokens=usage.completion_tokens if usage else 0,
                total_tokens=usage.total_tokens if usage else 0,
            ),
            latency_ms=latency_ms,
            finish_reason=choice.finish_reason or "stop",
        )

    async def stream(self, request: ChatRequest) -> AsyncIterator[StreamChunk]:
        try:
            response = await self._client.chat.completions.create(
                model=request.model,
                messages=cast(
                    list[ChatCompletionMessageParam],
                    [{"role": m.role, "content": m.content} for m in request.messages],
                ),
                temperature=request.temperature,
                max_tokens=request.max_tokens,
                stream=True,
            )
            async for chunk in cast(AsyncIterator[ChatCompletionChunk], response):
                choice = chunk.choices[0]
                yield StreamChunk(
                    delta=choice.delta.content or "",
                    finish_reason=choice.finish_reason,
                )
        except Exception as exc:
            raise _wrap(self._name, exc) from exc

    async def embed(self, request: EmbeddingRequest) -> EmbeddingResponse:
        if ProviderCapability.EMBEDDINGS not in self._capabilities:
            raise ProviderInvalidRequestError(
                self._name, "This provider does not support embeddings"
            )
        try:
            result = await self._client.embeddings.create(
                model=request.model, input=request.input
            )
        except Exception as exc:
            raise _wrap(self._name, exc) from exc

        return EmbeddingResponse(
            provider=self._name,
            model=request.model,
            embeddings=[item.embedding for item in result.data],
            usage=Usage(
                prompt_tokens=result.usage.prompt_tokens,
                completion_tokens=0,
                total_tokens=result.usage.total_tokens,
            ),
        )

    async def health_check(self) -> ProviderHealth:
        started = time.perf_counter()
        try:
            await self._client.chat.completions.create(
                model=self._health_check_model,
                messages=[{"role": "user", "content": "ping"}],
                max_tokens=1,
            )
        except Exception as exc:
            return ProviderHealth(
                healthy=False,
                latency_ms=(time.perf_counter() - started) * 1000,
                error=str(_wrap(self._name, exc)),
            )
        return ProviderHealth(healthy=True, latency_ms=(time.perf_counter() - started) * 1000)
