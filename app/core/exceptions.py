"""
Domain exceptions for provider interactions.

Kept as a distinct hierarchy (not raw SDK exceptions leaking through) so that
retry policy, circuit breaker, and fallback routing can make decisions based
on *meaning* (timeout vs. auth failure vs. rate limit) rather than parsing
provider-specific error types. E.g. a retry policy should retry a timeout but
never retry an authentication failure.
"""


class GatewayError(Exception):
    """Base class for all gateway domain errors."""


class ProviderError(GatewayError):
    def __init__(self, provider: str, message: str) -> None:
        self.provider = provider
        self.message = message
        super().__init__(f"[{provider}] {message}")


class ProviderTimeoutError(ProviderError):
    """The provider did not respond within the configured timeout. Retryable."""


class ProviderUnavailableError(ProviderError):
    """The provider is down or returned a 5xx/connection error. Retryable."""


class ProviderRateLimitedError(ProviderError):
    """The provider rejected the request due to rate limiting. Retryable with backoff."""


class ProviderAuthenticationError(ProviderError):
    """Invalid/missing credentials for the provider. Not retryable."""


class ProviderInvalidRequestError(ProviderError):
    """The request itself was malformed (bad model name, bad params). Not retryable."""


class NoProviderAvailableError(GatewayError):
    """The routing engine could not find any healthy provider for the request."""
