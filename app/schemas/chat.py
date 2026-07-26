"""
Provider-agnostic DTOs for chat and embeddings.

This is the shape every part of the gateway (routing, cache, audit log,
API layer) speaks in. Provider adapters translate to/from these shapes at
the edge — no other component should ever see a Gemini/Claude/Groq-specific
payload. That boundary is what lets us add or remove a provider without
touching routing, caching, or the API contract.
"""

from typing import Literal

from pydantic import BaseModel, Field

Role = Literal["system", "user", "assistant"]


class ChatMessage(BaseModel):
    role: Role
    content: str


class ChatRequest(BaseModel):
    messages: list[ChatMessage]
    model: str
    temperature: float = 0.7
    max_tokens: int | None = None
    stream: bool = False
    # Free-form bag for routing hints (e.g. requested capability, region)
    # that don't belong on every provider call but matter to the policy engine.
    metadata: dict[str, str] = Field(default_factory=dict)


class Usage(BaseModel):
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int


class ChatResponse(BaseModel):
    id: str
    provider: str
    model: str
    content: str
    usage: Usage
    latency_ms: float
    finish_reason: str
    # True when served from CacheService without calling a provider — surfaced
    # in the response so callers/observability can distinguish cache hits from
    # real provider latency instead of it looking like a suspiciously fast call.
    cached: bool = False


class StreamChunk(BaseModel):
    delta: str
    finish_reason: str | None = None


class EmbeddingRequest(BaseModel):
    input: list[str]
    model: str


class EmbeddingResponse(BaseModel):
    provider: str
    model: str
    embeddings: list[list[float]]
    usage: Usage
