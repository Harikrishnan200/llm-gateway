"""
Composition root for provider registration.

This is the only place that imports concrete adapter classes and knows
about their construction requirements (which Settings field holds which
key). Called once at app startup; a provider whose API key is unset is
skipped rather than registered, so RoutingService naturally excludes it
instead of registering an adapter doomed to fail authentication on first
call — the exact scenario we're using the blank ANTHROPIC_API_KEY to test.
"""

from app.config.settings import Settings
from app.providers.claude_adapter import ClaudeAdapter
from app.providers.factory import ProviderFactory
from app.providers.gemini_adapter import GeminiAdapter
from app.providers.groq_adapter import GroqAdapter
from app.providers.ollama_adapter import OllamaAdapter
from app.providers.openrouter_adapter import OpenRouterAdapter


def register_default_providers(factory: ProviderFactory, settings: Settings) -> None:
    # Capture each key into the closure once it's confirmed non-None, rather
    # than re-reading settings.*_api_key inside the builder — that keeps the
    # None-check and the value used in sync even though the builder runs
    # later, against whatever Settings instance the factory was built with.
    if gemini_key := settings.gemini_api_key:
        factory.register("gemini", lambda s: GeminiAdapter(api_key=gemini_key))

    if anthropic_key := settings.anthropic_api_key:
        factory.register("claude", lambda s: ClaudeAdapter(api_key=anthropic_key))

    if groq_key := settings.groq_api_key:
        factory.register("groq", lambda s: GroqAdapter(api_key=groq_key))

    if openrouter_key := settings.openrouter_api_key:
        factory.register("openrouter", lambda s: OpenRouterAdapter(api_key=openrouter_key))

    # Ollama has no key requirement — always registered, since it's a local
    # dependency the admin either has running or doesn't (health check
    # reflects that, not registration).
    factory.register("ollama", lambda s: OllamaAdapter(base_url=s.ollama_base_url))
