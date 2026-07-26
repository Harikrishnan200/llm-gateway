"""Ollama: local inference server exposing an OpenAI-compatible API at
/v1. No real API key is required, but the OpenAI SDK requires a non-empty
string, hence the placeholder."""

import openai

from app.providers.openai_compatible import OpenAICompatibleAdapter
from app.schemas.provider import ProviderCapability


class OllamaAdapter(OpenAICompatibleAdapter):
    def __init__(self, base_url: str, health_check_model: str = "llama3.2") -> None:
        super().__init__(
            name="ollama",
            client=openai.AsyncOpenAI(api_key="ollama-local", base_url=f"{base_url}/v1"),
            capabilities={
                ProviderCapability.CHAT,
                ProviderCapability.STREAMING,
                ProviderCapability.EMBEDDINGS,
            },
            health_check_model=health_check_model,
        )
