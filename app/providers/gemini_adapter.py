"""
Google Gemini adapter.

Gemini's SDK uses "model" instead of "assistant" as the role for prior
assistant turns, takes system instructions via a separate config field
(not a message), and wraps errors in google.genai.errors rather than a
per-error-type hierarchy like OpenAI/Anthropic — so the mapping here reads
the HTTP status code off the error instead of doing isinstance checks.
"""

import time
from collections.abc import AsyncIterator

from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from app.core.exceptions import (
    ProviderAuthenticationError,
    ProviderError,
    ProviderInvalidRequestError,
    ProviderRateLimitedError,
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


def _gemini_role(role: str) -> str:
    return "model" if role == "assistant" else "user"


def _wrap(name: str, exc: Exception) -> ProviderError:
    code = getattr(exc, "code", None)
    if isinstance(exc, genai_errors.ServerError) or (isinstance(code, int) and code >= 500):
        return ProviderUnavailableError(name, str(exc))
    if code == 401 or code == 403:
        return ProviderAuthenticationError(name, str(exc))
    if code == 429:
        return ProviderRateLimitedError(name, str(exc))
    if isinstance(exc, genai_errors.ClientError):
        return ProviderInvalidRequestError(name, str(exc))
    return ProviderUnavailableError(name, str(exc))


def _split_system(request: ChatRequest) -> tuple[str | None, list[types.Content]]:
    system = next((m.content for m in request.messages if m.role == "system"), None)
    contents = [
        types.Content(role=_gemini_role(m.role), parts=[types.Part.from_text(text=m.content)])
        for m in request.messages
        if m.role != "system"
    ]
    return system, contents


class GeminiAdapter(ProviderPort):
    def __init__(self, api_key: str) -> None:
        self._client = genai.Client(api_key=api_key)

    @property
    def name(self) -> str:
        return "gemini"

    @property
    def capabilities(self) -> set[ProviderCapability]:
        return {
            ProviderCapability.CHAT,
            ProviderCapability.STREAMING,
            ProviderCapability.EMBEDDINGS,
            ProviderCapability.VISION,
        }

    async def chat(self, request: ChatRequest) -> ChatResponse:
        system, contents = _split_system(request)
        started = time.perf_counter()
        try:
            response = await self._client.aio.models.generate_content(
                model=request.model,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=system,
                    temperature=request.temperature,
                    max_output_tokens=request.max_tokens,
                ),
            )
        except Exception as exc:
            raise _wrap(self.name, exc) from exc

        latency_ms = (time.perf_counter() - started) * 1000
        usage = response.usage_metadata
        candidates = response.candidates
        finish_reason = candidates[0].finish_reason if candidates else None

        return ChatResponse(
            id="",  # Gemini responses carry no request/response id
            provider=self.name,
            model=request.model,
            content=response.text or "",
            usage=Usage(
                prompt_tokens=(usage.prompt_token_count or 0) if usage else 0,
                completion_tokens=(usage.candidates_token_count or 0) if usage else 0,
                total_tokens=(usage.total_token_count or 0) if usage else 0,
            ),
            latency_ms=latency_ms,
            finish_reason=finish_reason.name if finish_reason else "stop",
        )

    async def stream(self, request: ChatRequest) -> AsyncIterator[StreamChunk]:
        system, contents = _split_system(request)
        try:
            stream = await self._client.aio.models.generate_content_stream(
                model=request.model,
                contents=contents,
                config=types.GenerateContentConfig(
                    system_instruction=system,
                    temperature=request.temperature,
                    max_output_tokens=request.max_tokens,
                ),
            )
            async for chunk in stream:
                yield StreamChunk(delta=chunk.text or "")
            yield StreamChunk(delta="", finish_reason="stop")
        except Exception as exc:
            raise _wrap(self.name, exc) from exc

    async def embed(self, request: EmbeddingRequest) -> EmbeddingResponse:
        try:
            result = await self._client.aio.models.embed_content(
                model=request.model, contents=request.input
            )
        except Exception as exc:
            raise _wrap(self.name, exc) from exc

        embeddings = [list(e.values or []) for e in (result.embeddings or [])]
        return EmbeddingResponse(
            provider=self.name,
            model=request.model,
            embeddings=embeddings,
            # Gemini's embed endpoint doesn't report token usage.
            usage=Usage(prompt_tokens=0, completion_tokens=0, total_tokens=0),
        )

    async def health_check(self) -> ProviderHealth:
        started = time.perf_counter()
        try:
            await self._client.aio.models.generate_content(
                model="gemini-2.0-flash",
                contents=[types.Content(role="user", parts=[types.Part.from_text(text="ping")])],
                config=types.GenerateContentConfig(max_output_tokens=1),
            )
        except Exception as exc:
            return ProviderHealth(
                healthy=False,
                latency_ms=(time.perf_counter() - started) * 1000,
                error=str(_wrap(self.name, exc)),
            )
        return ProviderHealth(healthy=True, latency_ms=(time.perf_counter() - started) * 1000)
