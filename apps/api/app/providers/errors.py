class MetadataProviderError(Exception):
    """Base exception for all metadata provider errors."""
    def __init__(self, message: str, provider: str = "unknown"):
        super().__init__(message)
        self.message = message
        self.provider = provider


class MetadataProviderTimeout(MetadataProviderError):
    """Raised when external metadata provider times out."""
    pass


class MetadataProviderRateLimited(MetadataProviderError):
    """Raised when provider returns HTTP 429 Too Many Requests."""
    def __init__(self, message: str = "Rate limit exceeded", provider: str = "unknown", retry_after: float = 1.0):
        super().__init__(message, provider)
        self.retry_after = retry_after


class MetadataProviderAuthenticationError(MetadataProviderError):
    """Raised when provider returns HTTP 401/403 or API key is invalid."""
    pass


class MetadataProviderUnavailable(MetadataProviderError):
    """Raised when provider returns HTTP 5xx or network is disconnected."""
    pass


class MetadataNotFound(MetadataProviderError):
    """Raised when requested entity is not found (HTTP 404)."""
    pass
