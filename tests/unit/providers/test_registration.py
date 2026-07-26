from app.config.settings import Settings
from app.providers.factory import ProviderFactory
from app.providers.registration import register_default_providers


def test_only_registers_providers_with_a_configured_key() -> None:
    settings = Settings(
        gemini_api_key="g-key",
        anthropic_api_key="",
        groq_api_key="q-key",
        openrouter_api_key="",
    )
    factory = ProviderFactory(settings=settings)

    register_default_providers(factory, settings)

    registered = set(factory.registered_names())
    assert "gemini" in registered
    assert "groq" in registered
    assert "claude" not in registered
    assert "openrouter" not in registered
    # Ollama has no key requirement, always registered.
    assert "ollama" in registered


def test_registers_nothing_but_ollama_when_no_keys_set() -> None:
    settings = Settings(
        gemini_api_key=None,
        anthropic_api_key=None,
        groq_api_key=None,
        openrouter_api_key=None,
    )
    factory = ProviderFactory(settings=settings)

    register_default_providers(factory, settings)

    assert set(factory.registered_names()) == {"ollama"}
