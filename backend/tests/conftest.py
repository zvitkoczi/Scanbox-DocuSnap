from typing import Any, Optional

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, SQLModel, create_engine

from app.config import get_settings
from app.db import get_session
from app.deps import get_ha_client
from app.main import app


@pytest.fixture(autouse=True)
def _reset_settings_cache(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("MEDIA_DIR", str(tmp_path / "media"))
    monkeypatch.setenv("AI_TASK_ENTITY_DOCUMENT", "ai_task.test_document")
    monkeypatch.setenv("AI_TASK_ENTITY_METER", "ai_task.test_meter")
    monkeypatch.setenv("APP_BASE_URL", "https://example.test")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


class FakeHAClient:
    """Stands in for HAClient in tests: records calls, returns canned data."""

    def __init__(self) -> None:
        self.service_calls: list[tuple[str, str, dict]] = []
        self.states: dict[str, Any] = {}
        self.next_responses: dict[str, Any] = {}

    def queue_response(self, key: str, response: Any) -> None:
        self.next_responses[key] = response

    async def call_service(
        self,
        domain: str,
        service: str,
        data: Optional[dict] = None,
        return_response: bool = False,
    ):
        self.service_calls.append((domain, service, data or {}))
        key = f"{domain}.{service}"
        if key in self.next_responses:
            return self.next_responses[key]
        if return_response:
            return {"data": {}}
        return None

    async def get_states(self, entity_id: Optional[str] = None):
        if entity_id:
            return self.states.get(entity_id)
        return list(self.states.values())

    async def set_state(self, entity_id: str, state: str, attributes: Optional[dict] = None):
        self.states[entity_id] = {"entity_id": entity_id, "state": state, "attributes": attributes or {}}
        return self.states[entity_id]


@pytest.fixture
def fake_ha_client() -> FakeHAClient:
    return FakeHAClient()


@pytest.fixture
def client(tmp_path, fake_ha_client):
    test_engine = create_engine(
        f"sqlite:///{tmp_path}/test.db", connect_args={"check_same_thread": False}
    )
    SQLModel.metadata.create_all(test_engine)

    def _get_test_session():
        with Session(test_engine) as session:
            yield session

    app.dependency_overrides[get_session] = _get_test_session
    app.dependency_overrides[get_ha_client] = lambda: fake_ha_client

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
