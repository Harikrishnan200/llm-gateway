"""Groq/OpenRouter/Ollama only configure OpenAICompatibleAdapter differently —
these tests check wiring (base_url, name, capabilities), not translation
logic, which is already covered by test_openai_compatible.py."""

from app.providers.groq_adapter import GROQ_BASE_URL, GroqAdapter
from app.providers.ollama_adapter import OllamaAdapter
from app.providers.openrouter_adapter import OPENROUTER_BASE_URL, OpenRouterAdapter
from app.schemas.provider import ProviderCapability


def test_groq_adapter_points_at_groq_base_url() -> None:
    adapter = GroqAdapter(api_key="test-key")

    assert adapter.name == "groq"
    assert str(adapter._client.base_url).rstrip("/") == GROQ_BASE_URL
    assert ProviderCapability.EMBEDDINGS not in adapter.capabilities


def test_openrouter_adapter_points_at_openrouter_base_url() -> None:
    adapter = OpenRouterAdapter(api_key="test-key")

    assert adapter.name == "openrouter"
    assert str(adapter._client.base_url).rstrip("/") == OPENROUTER_BASE_URL


def test_ollama_adapter_points_at_local_base_url_and_supports_embeddings() -> None:
    adapter = OllamaAdapter(base_url="http://localhost:11434")

    assert adapter.name == "ollama"
    assert str(adapter._client.base_url).rstrip("/") == "http://localhost:11434/v1"
    assert ProviderCapability.EMBEDDINGS in adapter.capabilities
