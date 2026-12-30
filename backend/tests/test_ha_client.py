import pytest
import respx
from httpx import Response

from app.ha_client import HAClient, HAClientError


@pytest.mark.asyncio
@respx.mock
async def test_call_service_without_response():
    route = respx.post("http://ha.test/api/services/light/turn_on").mock(
        return_value=Response(200, json=[])
    )
    client = HAClient(base_url="http://ha.test", token="tok")
    result = await client.call_service("light", "turn_on", {"entity_id": "light.x"})
    assert result is None
    assert route.called
    await client.aclose()


@pytest.mark.asyncio
@respx.mock
async def test_call_service_with_return_response_wrapped():
    respx.post("http://ha.test/api/services/ai_task/generate_data?return_response").mock(
        return_value=Response(
            200,
            json={
                "changed_states": [],
                "service_response": {"data": {"category": "számla"}, "conversation_id": "abc"},
            },
        )
    )
    client = HAClient(base_url="http://ha.test", token="tok")
    result = await client.call_service(
        "ai_task", "generate_data", {"task_name": "x"}, return_response=True
    )
    assert result == {"data": {"category": "számla"}, "conversation_id": "abc"}
    await client.aclose()


@pytest.mark.asyncio
@respx.mock
async def test_call_service_with_return_response_unwrapped_fallback():
    respx.post("http://ha.test/api/services/ai_task/generate_data?return_response").mock(
        return_value=Response(200, json={"data": {"value": 123}})
    )
    client = HAClient(base_url="http://ha.test", token="tok")
    result = await client.call_service(
        "ai_task", "generate_data", {"task_name": "x"}, return_response=True
    )
    assert result == {"data": {"value": 123}}
    await client.aclose()


@pytest.mark.asyncio
@respx.mock
async def test_call_service_raises_on_error():
    respx.post("http://ha.test/api/services/bad/service").mock(
        return_value=Response(400, text="nope")
    )
    client = HAClient(base_url="http://ha.test", token="tok")
    with pytest.raises(HAClientError):
        await client.call_service("bad", "service")
    await client.aclose()


@pytest.mark.asyncio
@respx.mock
async def test_set_state():
    respx.post("http://ha.test/api/states/sensor.x").mock(
        return_value=Response(200, json={"entity_id": "sensor.x", "state": "42"})
    )
    client = HAClient(base_url="http://ha.test", token="tok")
    result = await client.set_state("sensor.x", "42", {"unit_of_measurement": "kWh"})
    assert result["state"] == "42"
    await client.aclose()
