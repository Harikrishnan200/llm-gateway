"""OpenRouter: OpenAI-compatible aggregator across many upstream models."""

import openai

from app.providers.openai_compatible import OpenAICompatibleAdapter
from app.schemas.provider import ProviderCapability

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"


class OpenRouterAdapter(OpenAICompatibleAdapter):
    def __init__(self, api_key: str) -> None:
        super().__init__(
            name="openrouter",
            client=openai.AsyncOpenAI(api_key=api_key, base_url=OPENROUTER_BASE_URL),
            capabilities={ProviderCapability.CHAT, ProviderCapability.STREAMING},
            health_check_model="openrouter/auto",
        )
