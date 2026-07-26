"""
Central application configuration.

Everything the app needs to know about its runtime environment lives here,
loaded from environment variables (12-factor style) with sane local defaults.
Provider/routing/security *policy* content lives in the YAML files under
app/config/ and is loaded separately by the components that own it — this
module only holds infrastructure-level settings (DB, Redis, JWT, etc).
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- App ---
    app_name: str = "llm-gateway"
    environment: str = "local"  # local | staging | production
    debug: bool = True

    # --- Database ---
    database_url: str = "postgresql+asyncpg://gateway:gateway@localhost:5432/gateway"

    # --- Redis ---
    redis_url: str = "redis://localhost:6379/0"
    cache_ttl_seconds: int = 3600

    # --- Retry / circuit breaker ---
    retry_max_attempts: int = 3
    retry_base_delay_seconds: float = 0.1
    retry_max_delay_seconds: float = 2.0
    circuit_breaker_failure_threshold: int = 5
    circuit_breaker_reset_timeout_seconds: float = 30.0

    # --- Security ---
    jwt_secret_key: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 30

    # --- Observability ---
    otel_exporter_otlp_endpoint: str = "http://localhost:4317"
    prometheus_metrics_path: str = "/metrics"

    # --- Provider API keys (adapters read these; never hardcoded) ---
    gemini_api_key: str | None = None
    anthropic_api_key: str | None = None
    groq_api_key: str | None = None
    openrouter_api_key: str | None = None
    ollama_base_url: str = "http://localhost:11434"


@lru_cache
def get_settings() -> Settings:
    """Cached accessor so Settings is parsed once per process."""
    return Settings()
