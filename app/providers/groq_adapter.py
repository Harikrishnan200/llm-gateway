"""Groq: OpenAI-compatible endpoint, no native embeddings support."""

import openai

from app.providers.openai_compatible import OpenAICompatibleAdapter
from app.schemas.provider import ProviderCapability

GROQ_BASE_URL = "https://api.groq.com/openai/v1"


class GroqAdapter(OpenAICompatibleAdapter):
    def __init__(self, api_key: str) -> None:
        super().__init__(
            name="groq",
            client=openai.AsyncOpenAI(api_key=api_key, base_url=GROQ_BASE_URL),
            capabilities={ProviderCapability.CHAT, ProviderCapability.STREAMING},
            health_check_model="llama-3.1-8b-instant",
        )
