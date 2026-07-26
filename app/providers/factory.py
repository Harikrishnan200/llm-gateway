"""
ProviderFactory: builds and caches ProviderPort instances by name.

Why a factory instead of routing/services constructing adapters directly:
constructing a real adapter needs provider-specific wiring (API key, base
URL, SDK client, timeouts) that has nothing to do with routing decisions.
Centralizing it here means:
  - routing code depends only on `ProviderPort`, never on `GeminiAdapter` etc.
  - adding a provider is "write an adapter + register it here", not a change
    scattered across services
  - each adapter is constructed once and reused (SDK clients are expensive
    to create and are safe to share across requests)

Real provider adapters (Gemini/Claude/Groq/OpenRouter/Ollama) are registered
in a later milestone. For now the factory supports the mock adapter so
routing/caching/retry logic can be built and tested against the interface.
"""

from collections.abc import Callable

from app.config.settings import Settings
from app.providers.base import ProviderPort

AdapterBuilder = Callable[[Settings], ProviderPort]


class ProviderFactory:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._builders: dict[str, AdapterBuilder] = {}
        self._instances: dict[str, ProviderPort] = {}

    def register(self, name: str, builder: AdapterBuilder) -> None:
        """Register a builder for a provider name. Called at app startup
        (composition root), not by routing/services at request time."""
        self._builders[name] = builder

    def get(self, name: str) -> ProviderPort:
        """Return the cached adapter instance for `name`, constructing it
        via the registered builder on first use."""
        if name not in self._builders:
            raise KeyError(f"No provider adapter registered for '{name}'")

        if name not in self._instances:
            self._instances[name] = self._builders[name](self._settings)

        return self._instances[name]

    def registered_names(self) -> list[str]:
        return list(self._builders.keys())
