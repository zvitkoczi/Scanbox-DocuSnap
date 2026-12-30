"""Thin async client for the Home Assistant REST API.

Covers exactly what this app needs: calling services (optionally reading
back response data, which newer actions like ai_task.generate_data return),
and setting/reading entity states.

NOTE: the exact JSON envelope HA wraps "return_response" service calls in
has not been verified against a live instance from this environment (no
network access to the user's Home Assistant from here). `call_service` is
defensive about this (see docstring) - verify against a real instance before
relying on it in production, and adjust `_extract_service_response` if needed.
"""
from typing import Any, Optional

import httpx


class HAClientError(RuntimeError):
    pass


class HAClient:
    def __init__(self, base_url: str, token: str, client: Optional[httpx.AsyncClient] = None):
        self._base_url = base_url.rstrip("/")
        self._headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }
        self._client = client or httpx.AsyncClient(timeout=60.0)

    async def aclose(self) -> None:
        await self._client.aclose()

    async def call_service(
        self,
        domain: str,
        service: str,
        data: Optional[dict[str, Any]] = None,
        return_response: bool = False,
    ) -> Optional[dict[str, Any]]:
        """Call domain.service with the given data.

        If return_response is True, appends ?return_response (required by HA
        for actions that produce response data, e.g. ai_task.generate_data)
        and extracts the service_response payload.
        """
        url = f"{self._base_url}/api/services/{domain}/{service}"
        if return_response:
            url += "?return_response"
        resp = await self._client.post(url, headers=self._headers, json=data or {})
        if resp.status_code >= 400:
            raise HAClientError(f"{domain}.{service} failed: {resp.status_code} {resp.text}")
        if not return_response:
            return None
        payload = resp.json()
        return self._extract_service_response(payload)

    @staticmethod
    def _extract_service_response(payload: Any) -> dict[str, Any]:
        # Observed/expected shape: {"changed_states": [...], "service_response": {...}}
        # Fall back to the raw payload if the wrapper key is absent, so callers
        # still get *something* usable instead of a hard KeyError.
        if isinstance(payload, dict) and "service_response" in payload:
            return payload["service_response"]
        return payload

    async def get_states(self, entity_id: Optional[str] = None) -> Any:
        url = f"{self._base_url}/api/states"
        if entity_id:
            url += f"/{entity_id}"
        resp = await self._client.get(url, headers=self._headers)
        if resp.status_code >= 400:
            raise HAClientError(f"get_states failed: {resp.status_code} {resp.text}")
        return resp.json()

    async def set_state(self, entity_id: str, state: str, attributes: Optional[dict[str, Any]] = None) -> Any:
        url = f"{self._base_url}/api/states/{entity_id}"
        body = {"state": state, "attributes": attributes or {}}
        resp = await self._client.post(url, headers=self._headers, json=body)
        if resp.status_code >= 400:
            raise HAClientError(f"set_state failed: {resp.status_code} {resp.text}")
        return resp.json()
