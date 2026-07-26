"""Metadata describing what a provider adapter can do — used by capability-based
routing and by the /providers admin endpoint, not by the adapters themselves."""

from enum import StrEnum

from pydantic import BaseModel


class ProviderCapability(StrEnum):
    CHAT = "chat"
    STREAMING = "streaming"
    EMBEDDINGS = "embeddings"
    VISION = "vision"
    FUNCTION_CALLING = "function_calling"


class ProviderHealth(BaseModel):
    healthy: bool
    latency_ms: float
    error: str | None = None


class ProviderInfo(BaseModel):
    name: str
    capabilities: set[ProviderCapability]
    models: list[str]
