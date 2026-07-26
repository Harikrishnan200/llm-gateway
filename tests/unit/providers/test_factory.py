import pytest

from app.config.settings import Settings
from app.providers.factory import ProviderFactory
from app.providers.mock_adapter import MockProviderAdapter


@pytest.fixture
def factory() -> ProviderFactory:
    return ProviderFactory(settings=Settings())


def test_get_unregistered_provider_raises_key_error(factory) -> None:
    with pytest.raises(KeyError):
        factory.get("nonexistent")


def test_get_returns_same_cached_instance(factory) -> None:
    factory.register("mock", lambda settings: MockProviderAdapter(name="mock"))

    first = factory.get("mock")
    second = factory.get("mock")

    assert first is second


def test_registered_names_reflects_registrations(factory) -> None:
    factory.register("mock-a", lambda settings: MockProviderAdapter(name="mock-a"))
    factory.register("mock-b", lambda settings: MockProviderAdapter(name="mock-b"))

    assert set(factory.registered_names()) == {"mock-a", "mock-b"}


def test_builder_receives_settings(factory) -> None:
    received: list[Settings] = []

    def builder(settings: Settings) -> MockProviderAdapter:
        received.append(settings)
        return MockProviderAdapter(name="mock")

    factory.register("mock", builder)
    factory.get("mock")

    assert received == [factory._settings]
