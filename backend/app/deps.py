"""FastAPI dependency providers. Centralized so tests can override them
(e.g. swap the real HAClient for a fake one) without touching endpoint code.
"""
from .config import get_settings
from .ha_client import HAClient

_client: HAClient | None = None


def get_ha_client() -> HAClient:
    global _client
    if _client is None:
        settings = get_settings()
        _client = HAClient(base_url=settings.ha_url, token=settings.ha_token)
    return _client
