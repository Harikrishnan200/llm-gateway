"""
In-memory fake ProviderPort implementation.

Purpose: let routing/caching/retry/circuit-breaker logic be built and unit
tested before real provider SDKs are wired in, and give integration tests a
provider with deterministic, injectable failure behavior (timeouts, rate
limits) that real SDKs can't reliably reproduce on demand.

Not registered by ProviderFactory in production config — only used in tests
and local dev via explicit opt-in.
"""

import uuid
from collections.abc import AsyncIterator

from app.core.exceptions import ProviderTimeoutError, ProviderUnavailableError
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


class MockProviderAdapter(ProviderPort):
    def __init__(
        self,
        name: str = "mock",
        latency_ms: float = 10.0,
        fail_with: Exception | None = None,
    ) -> None:
        self._name = name
        self._latency_ms = latency_ms
        # Injected by tests to simulate a specific failure mode on every call.
        self._fail_with = fail_with

    @property
    def name(self) -> str:
        return self._name

    @property
    def capabilities(self) -> set[ProviderCapability]:
        return {
            ProviderCapability.CHAT,
            ProviderCapability.STREAMING,
            ProviderCapability.EMBEDDINGS,
        }

    async def chat(self, request: ChatRequest) -> ChatResponse:
        if self._fail_with is not None:
            raise self._fail_with

        prompt_tokens = sum(len(m.content.split()) for m in request.messages)
        content = f"[mock:{self._name}] echo: {request.messages[-1].content}"
        completion_tokens = len(content.split())

        return ChatResponse(
            id=str(uuid.uuid4()),
            provider=self._name,
            model=request.model,
            content=content,
            usage=Usage(
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=prompt_tokens + completion_tokens,
            ),
            latency_ms=self._latency_ms,
            finish_reason="stop",
        )

    async def stream(self, request: ChatRequest) -> AsyncIterator[StreamChunk]:
        if self._fail_with is not None:
            raise self._fail_with

        words = f"[mock:{self._name}] streaming response".split()
        for word in words:
            yield StreamChunk(delta=word + " ")
        yield StreamChunk(delta="", finish_reason="stop")

    async def embed(self, request: EmbeddingRequest) -> EmbeddingResponse:
        if self._fail_with is not None:
            raise self._fail_with

        embeddings = [[float(len(text))] * 4 for text in request.input]
        tokens = sum(len(text.split()) for text in request.input)

        return EmbeddingResponse(
            provider=self._name,
            model=request.model,
            embeddings=embeddings,
            usage=Usage(prompt_tokens=tokens, completion_tokens=0, total_tokens=tokens),
        )

    async def health_check(self) -> ProviderHealth:
        if self._fail_with is not None:
            return ProviderHealth(
                healthy=False, latency_ms=self._latency_ms, error=str(self._fail_with)
            )
        return ProviderHealth(healthy=True, latency_ms=self._latency_ms)


def slow_failing_mock(name: str = "mock-down") -> MockProviderAdapter:
    """Convenience factory for tests exercising retry/circuit-breaker paths."""
    return MockProviderAdapter(
        name=name,
        latency_ms=5000.0,
        fail_with=ProviderTimeoutError(name, "simulated timeout"),
    )


def unavailable_mock(name: str = "mock-unavailable") -> MockProviderAdapter:
    return MockProviderAdapter(
        name=name,
        fail_with=ProviderUnavailableError(name, "simulated connection error"),
    )
